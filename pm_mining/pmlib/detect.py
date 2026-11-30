"""Deciding which tables are worth extracting.

Most tables in a PM paper are not PM data -- they are strain lists, primer
sequences, assembly statistics. Scoring tables cheaply here is what keeps
the expensive extraction step affordable: we only pay for tables that look
like phenotype data.

The score is deliberately transparent (a handful of additive signals rather
than a learned model) so that a table showing up in or out of the candidate
set can always be explained.
"""

import re

from .plates import PlateReference, canon_well, find_plates

# Words that mark a table as a *legend* for a plate rather than results:
# "which compound is in which well". Useful to detect, but it carries no
# organism, so it must not be extracted as phenotype data.
LEGEND_HINTS = ("mode of action", "cas id", "cas number", "chemical", "location")

METRIC_WORDS = {
    "auc": "AUC",
    "area under": "AUC",
    "growth rate": "growth_rate",
    "od590": "OD590",
    "od 590": "OD590",
    "od600": "OD600",
    "od 600": "OD600",
    "optical density": "OD",
    "respiration": "respiration_units",
    "omnilog unit": "omnilog_units",
    "signal": "signal",
    "absorbance": "absorbance",
    "lag": "lag_phase",
    "slope": "slope",
    "%v": "percent_variation",
    "% v": "percent_variation",
}

BINARY_TOKENS = {"+", "-", "±", "+/-", "w", "yes", "no", "y", "n",
                 "positive", "negative", "0", "1", "++", "+++"}

# Other Biolog plate families. These share most of their carbon sources with
# PM1/PM2, so their substrate names resolve happily against the PM reference
# and a naive pipeline files Gen III results under PM1 wells. Measured on this
# corpus: 70/455 papers name one of these and no PM1-8 plate, and 12 of those
# have a table that would otherwise have been extracted as PM data.
NON_PM_FAMILIES = {
    "GEN III": r"\bGEN\s*(?:III|Ⅲ|Ш|3)\b",
    "GN2/GP2": r"\bG[NP]2\b",
    "EcoPlate": r"\bEco\s?-?\s?(?:plate|microplate|micro-plate)s?\b",
    "FF MicroPlate": r"\bFF\s*(?:Micro|plate)",
    "AN MicroPlate": r"\bAN\s*Micro",
    "SF-N/SF-P": r"\bSF-?[NP]2?\b",
    "YT MicroPlate": r"\bYT\s*Micro",
    "MT2": r"\bMT2\b",
    "PM-M (mammalian)": r"\bPM[- ]?M\s*\d",
}


def plate_evidence(text):
    """What Biolog plate family does this paper actually say it used?

    Returns {"pm1_8": [...], "pm_other": [...], "non_pm": [...]}.
    Extraction should refuse when non_pm is non-empty and pm1_8 is empty.
    """
    plates = find_plates(text or "")
    pm1_8 = [p for p in plates if 1 <= int(p[2:]) <= 8]
    pm_other = [p for p in plates if int(p[2:]) > 8]
    non_pm = [k for k, pat in NON_PM_FAMILIES.items()
              if re.search(pat, text or "", re.I)]
    return {"pm1_8": pm1_8, "pm_other": pm_other, "non_pm": non_pm}


def score_table(table, ref: PlateReference, plate_hint=None, evidence=None):
    """Score one parsed table for 'is this PM phenotype data?'.

    `evidence` is the plate_evidence() dict for the paper. When the paper
    names a non-PM Biolog plate family and no PM1-8 plate, the verdict is
    forced to "wrong_plate_family" no matter how well the substrate names
    resolve -- because resolving well is exactly the trap here.

    Returns a dict of signals plus `score` and `verdict`.
    """
    header = [str(c) for c in table.get("header", [])]
    rows = table.get("rows", [])
    ctx = " ".join([table.get("caption", ""), table.get("label", ""),
                    table.get("footnotes", ""), " ".join(header)]).lower()

    flat_cells = []
    for r in rows:
        flat_cells.extend([str(c) for c in r])

    # 1. compound hits -- check the first three columns and the header row,
    #    since PM tables put substrates down the side or across the top.
    col_names, row_names = [], []
    for r in rows:
        for c in r[:3]:
            if c:
                row_names.append(str(c))
    col_names = [h for h in header if h]

    def n_resolved(names):
        seen, hits = set(), 0
        for nm in names:
            if nm in seen:
                continue
            seen.add(nm)
            if ref.resolve(nm, plate_hint)["status"] != "unmatched":
                hits += 1
        return hits, len(seen)

    row_hits, row_n = n_resolved(row_names)
    col_hits, col_n = n_resolved(col_names)

    # 2. well IDs
    wells = {canon_well(c) for c in flat_cells[:2000] if canon_well(c)}
    wells.discard(None)

    # 3. plate references anywhere in the table or its caption
    plates = find_plates(ctx + " " + " ".join(flat_cells[:500]))

    # 4. metric vocabulary
    metrics = sorted({v for k, v in METRIC_WORDS.items() if k in ctx})

    # 5. does it look like a plate legend rather than results?
    legend = sum(1 for h in LEGEND_HINTS if h in ctx) >= 2

    # 6. binary-call table?
    lowered = [c.strip().lower() for c in flat_cells if c.strip()]
    binaryish = (sum(1 for c in lowered if c in BINARY_TOKENS) / max(1, len(lowered))) > 0.4

    # 7. does the table actually carry values in its *text*?
    #    Some PM tables encode the result as cell shading or colour, which JATS
    #    and docx-to-text conversion both discard -- the table then parses
    #    perfectly and contains nothing. Measured on this corpus: the
    #    highest-scoring candidate table (127 compound hits) turned out to be
    #    779 empty cells and 7 marks, with the real signal in the fill colour.
    data_cells = [c for r in rows for c in r[1:]]
    filled = sum(1 for c in data_cells if str(c).strip())
    density = filled / max(1, len(data_cells))

    score = 0.0
    if row_hits >= 3:
        score += min(row_hits / 10.0, 3.0)
    if col_hits >= 3:
        score += min(col_hits / 10.0, 3.0)
    if len(wells) >= 8:
        score += 1.5
    if plates:
        score += 1.0
    if metrics:
        score += 1.0
    if binaryish:
        score += 0.5
    if legend:
        score -= 2.0

    verdict = "legend" if legend and score < 2 else ("candidate" if score >= 1.5 else "skip")

    # A table whose data cells are mostly empty cannot be extracted from text
    # no matter how well its substrate names resolve.
    if verdict == "candidate" and density < 0.30:
        verdict = "candidate_no_values"

    wrong_family = ""
    # Per-TABLE check first. A paper that ran both an EcoPlate and PM1-8
    # passes a paper-level guard, but its EcoPlate table is still mis-
    # attributable, so the table's own caption and header get the same test.
    table_ctx = " ".join([table.get("caption", ""), table.get("label", ""),
                          table.get("footnotes", ""), " ".join(header)])
    table_fams = [k for k, pat in NON_PM_FAMILIES.items()
                  if re.search(pat, table_ctx, re.I)]
    table_pm = [p for p in find_plates(table_ctx) if 1 <= int(p[2:]) <= 8]
    if table_fams and not table_pm:
        wrong_family = ";".join(table_fams) + " (named in this table)"
        if verdict == "candidate":
            verdict = "wrong_plate_family"
    elif evidence and evidence["non_pm"] and not evidence["pm1_8"]:
        wrong_family = ";".join(evidence["non_pm"])
        if verdict == "candidate":
            verdict = "wrong_plate_family"
    elif evidence and not evidence["pm1_8"] and not evidence["non_pm"] and verdict == "candidate":
        # no plate named anywhere -- extractable only with a human decision
        verdict = "candidate_no_plate"

    return {
        "score": round(score, 2),
        "verdict": verdict,
        "wrong_plate_family": wrong_family,
        "data_density": round(density, 3),
        "row_compound_hits": row_hits,
        "row_names_seen": row_n,
        "col_compound_hits": col_hits,
        "col_names_seen": col_n,
        "distinct_wells": len(wells),
        "plates_in_table": plates,
        "metrics": metrics,
        "looks_like_legend": legend,
        "looks_binary": binaryish,
        "orientation": ("rows_are_compounds" if row_hits >= col_hits else "cols_are_compounds"),
        "n_rows": len(rows),
        "n_cols": len(header),
    }


ORGANISM_RE = re.compile(
    r"\b([A-Z][a-z]{2,})\s+([a-z]{3,})(?:\s+(?:subsp\.|var\.|pv\.|str\.)\s+([a-z0-9.\-]{2,}))?\b")
# "S. cerevisiae" / "P. putida" -- genus abbreviated after first mention
ABBREV_RE = re.compile(r"\b([A-Z])\.\s*([a-z]{3,})\b")

# The species slot is a lowercase word, so ordinary English words masquerade as
# binomials ("Cheongdo and", "Dunn test"). A function-word stoplist removes
# nearly all of them without needing a taxonomy lookup.
_STOP = """a an and are as at be been but by can could did do does for from had has have
he her his how if in into is it its may might must no nor not of on or our out over
per shall she should so some such than that the their them then there these they this
those through to under until up upon us was we were what when where which while who
whom why will with within would you your via versus both each either neither all any
more most other others same only also very much many few less least first second third
using used use uses shown show shows showed based between during after before above
below same different similar higher lower total mean median value values group groups
strain strains sample samples data test tests result results method methods analysis
plate plates well wells assay assays medium media culture cultures growth carbon
nitrogen source sources content contents type types level levels rate rates time times
study studies paper table figure supplementary material section""".split()
# Phrases that pass the Capitalised-lowercase shape but are boilerplate, not
# binomials. Both halves are listed because either can appear in either slot.
_BOILERPLATE = """click here additional file international license taken together
sanger sequencing statistical significance error bars supplementary information
data availability open access creative commons scale bar standard deviation
error bar fig figure supporting information conflict interest author
contribution funding acknowledgement ethics approval competing interests
availability statement corresponding author received accepted published
copyright license attribution species genus effect complex clade group
phylum family order kingdom""".split()
NOT_ORGANISM = set(_STOP) | set(_BOILERPLATE) | {
    "table", "figure", "phenotype", "microarray", "supplementary", "sole",
    "biolog", "omnilog", "microplate", "microarrays", "solution", "buffer",
    "control", "controls", "protein", "gene", "genes", "genome", "genomes",
    "acid", "acids", "post", "hoc",
}


def guess_organisms(text, limit=25):
    """Candidate binomials in a block of text, most frequent first.

    Deliberately recall-oriented -- this feeds a human/model decision about
    which organism a table belongs to, it is not the final answer. Returns
    (name, count) with abbreviated mentions folded into the full binomial
    when the genus initial is unambiguous.
    """
    counts = {}
    for m in ORGANISM_RE.finditer(text or ""):
        genus, species = m.group(1), m.group(2)
        if genus.lower() in NOT_ORGANISM or species.lower() in NOT_ORGANISM:
            continue
        if genus.isupper() or len(genus) < 4:
            continue
        name = f"{genus} {species}"
        counts[name] = counts.get(name, 0) + 1

    # fold "S. cerevisiae" into "Saccharomyces cerevisiae" when exactly one
    # full genus in the document starts with that letter
    by_initial = {}
    for full in counts:
        by_initial.setdefault(full[0], set()).add(full.split()[0])
    for m in ABBREV_RE.finditer(text or ""):
        initial, species = m.group(1), m.group(2)
        if species.lower() in NOT_ORGANISM:
            continue
        genera = by_initial.get(initial, set())
        matching = [g for g in genera if f"{g} {species}" in counts]
        if len(matching) == 1:
            counts[f"{matching[0]} {species}"] += 1
        elif not matching:
            counts[f"{initial}. {species}"] = counts.get(f"{initial}. {species}", 0) + 1

    return sorted(counts.items(), key=lambda x: -x[1])[:limit]
