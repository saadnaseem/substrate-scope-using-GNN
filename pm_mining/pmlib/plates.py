"""Biolog PM plate reference and compound resolution.

The plate reference is the project's controlled vocabulary: an extracted
compound name only enters the database if it resolves to a (plate, well)
on a real PM plate.

Resolution is deliberately variant-based rather than fuzzy. Each reference
compound is indexed under every plausible spelling we can generate for it
(Greek letters written four different ways, stereo prefixes present or
absent, KEGG synonyms). A query name is expanded the same way and we look
for an exact hit on any variant. This keeps matches explainable -- we can
always say which variant matched -- and avoids the false positives that
edit-distance matching produces on names like "D-Xylose" vs "D-Lyxose".
"""

import csv
import os
import re
import unicodedata
from collections import defaultdict

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

# DuctApe transliterates Greek letters as a single ASCII char (g-Cyclodextrin);
# KEGG spells them out (gamma-cyclodextrin); papers use the real glyph.
GREEK_SHORT = {"α": "a", "β": "b", "γ": "g", "δ": "d", "ε": "e", "ω": "w", "μ": "m", "ι": "i"}
GREEK_LONG = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta",
              "ε": "epsilon", "ω": "omega", "μ": "mu", "ι": "iota"}
# ...and the reverse, for reference names that already use one convention.
SHORT_TO_LONG = {"a": "alpha", "b": "beta", "g": "gamma", "d": "delta",
                 "e": "epsilon", "w": "omega", "m": "mu"}

STEREO = re.compile(r"^(d|l|dl|d,l|r|s|rs|\(\+\)|\(-\)|\(\+/-\))[-\s,]+", re.I)

# Biolog-specific naming quirks that no external synonym source covers.
CURATED_SYNONYMS = {
    "3-hydroxy-2-butanone": ["acetoin"],
    "acetoin": ["3-hydroxy-2-butanone"],
    "m-inositol": ["myo-inositol", "inositol"],
    "myo-inositol": ["m-inositol", "inositol"],
    "tween 20": ["polysorbate 20"],
    "tween 40": ["polysorbate 40"],
    "tween 80": ["polysorbate 80"],
    "n-acetyl-d-glucosamine": ["nag", "glcnac"],
    "d,l-a-glycerol phosphate": ["glycerol phosphate", "glycerol-3-phosphate"],
    "a-d-glucose": ["glucose", "d-glucose", "dextrose"],
    "d-glucose": ["a-d-glucose", "glucose", "dextrose"],
    "g-amino butyric acid": ["gaba", "4-aminobutyrate", "4-aminobutanoate"],
    "gaba": ["g-amino butyric acid", "gamma-aminobutyric acid"],
    "bromo succinic acid": ["bromosuccinate", "bromosuccinic acid"],
    "mono methyl succinate": ["methyl succinate", "monomethyl succinate"],
    "d-saccharic acid": ["glucarate", "d-glucarate", "saccharate"],
    "m-tartaric acid": ["meso-tartaric acid"],
    "p-hydroxy phenyl acetic acid": ["4-hydroxyphenylacetic acid"],
    "m-hydroxy phenyl acetic acid": ["3-hydroxyphenylacetic acid"],
}


def _strip(s):
    """Collapse to a bare alphanumeric key."""
    return re.sub(r"[^a-z0-9]", "", s)


def _base_clean(s):
    """Shared pre-cleaning applied before variant generation."""
    s = unicodedata.normalize("NFKC", s or "").strip().lower()
    s = (s.replace("’", "'").replace("‘", "'")
          .replace("–", "-").replace("—", "-").replace("−", "-")
          .replace(" ", " "))
    s = re.sub(r"\s+", " ", s)
    # OCR/typesetting: digit zero standing in for letter O in glycosidic names.
    # The next char may be a Greek glyph (3-0-β-D-Galactopyranosyl-...), so the
    # lookahead has to allow non-ASCII letters too.
    s = re.sub(r"(?<=\d)-0-(?=[^\W\d_])", "-o-", s)
    # trailing footnote markers and reference numbers
    s = re.sub(r"\s*[\*†‡]+\s*$", "", s)
    s = re.sub(r"\s*\(\s*\)\s*$", "", s)
    return s.strip()


def variants(name, relax_stereo=False):
    """Every spelling of `name` we are willing to consider a match.

    relax_stereo=False (the default) keeps D-/L- prefixes significant.
    Enantiomers occupy different wells and behave differently -- a strain
    can grow on L-serine and not D-serine -- so collapsing them is a real
    error, not a harmless normalisation. The relaxed form exists only as a
    clearly-labelled fallback tier in PlateReference.resolve().

    Returns a set of stripped alphanumeric keys.
    """
    s = _base_clean(name)
    if not s:
        return set()

    forms = set()

    # Greek glyphs -> both conventions
    short = s
    long_ = s
    for g, r in GREEK_SHORT.items():
        short = short.replace(g, r)
    for g, r in GREEK_LONG.items():
        long_ = long_.replace(g, r)
    forms.update([s, short, long_])

    # A leading single letter that is really a transliterated Greek char
    # ("b-Methyl-D-Xyloside") should also index as the spelled-out form.
    for f in list(forms):
        m = re.match(r"^([abgdewm])[-\s]", f)
        if m:
            forms.add(SHORT_TO_LONG[m.group(1)] + "-" + f[m.end():])
        m2 = re.match(r"^(alpha|beta|gamma|delta|epsilon|omega|mu)[-\s]", f)
        if m2:
            rev = {v: k for k, v in SHORT_TO_LONG.items()}
            forms.add(rev[m2.group(1)] + "-" + f[m2.end():])

    # Stereochemistry -- only when explicitly relaxed (see docstring)
    if relax_stereo:
        for f in list(forms):
            stripped = STEREO.sub("", f)
            if stripped != f:
                forms.add(stripped)
            # internal descriptors too: "N-acetyl-D-glucosamine" is written
            # without the D- in the Biolog layouts about as often as with it
            inner = re.sub(r"[-\s](d|l|dl|d,l)[-\s]", "-", f)
            if inner != f:
                forms.add(inner)
                forms.add(STEREO.sub("", inner))

    # "...ic acid" <-> "...ate" is the most common cross-source difference
    for f in list(forms):
        if f.endswith(" acid"):
            forms.add(f[:-5])
        if f.endswith("ic acid"):
            forms.add(f[:-7] + "ate")

    # curated synonyms, applied to the cleaned form
    for f in list(forms):
        for syn in CURATED_SYNONYMS.get(f, []):
            forms.add(_base_clean(syn))

    return {_strip(f) for f in forms if _strip(f)}


class PlateReference:
    """PM plate well -> compound, plus name -> well resolution."""

    def __init__(self, ref_csv=None, kegg_names=None, plates=None):
        ref_csv = ref_csv or os.path.join(DATA, "pm_plate_reference_PM1-PM8.v2.csv")
        kegg_names = kegg_names or os.path.join(DATA, "kegg_compound_names.tsv")

        self.wells = []                       # list of well dicts
        self.by_plate_well = {}               # ("PM1","A02") -> well
        self._index = defaultdict(set)        # strict variant key -> {well idx}
        self._index_loose = defaultdict(set)  # stereo-relaxed key -> {well idx}

        with open(ref_csv, encoding="utf-8-sig") as fh:
            for i, row in enumerate(csv.DictReader(fh)):
                if plates and row["plate_short"] not in plates:
                    continue
                row["_idx"] = len(self.wells)
                self.wells.append(row)
                self.by_plate_well[(row["plate_short"], row["well"])] = row

        # KEGG synonym expansion
        self.kegg_syn = {}
        if os.path.exists(kegg_names):
            with open(kegg_names, encoding="utf-8") as fh:
                for line in fh:
                    parts = line.rstrip("\n").split("\t")
                    if len(parts) == 2:
                        cid = parts[0].replace("cpd:", "")
                        self.kegg_syn[cid] = [p.strip() for p in parts[1].split(";") if p.strip()]

        for w in self.wells:
            if w["is_negative_control"] == "yes":
                continue                       # never resolve a name to a control well
            syns = list(self.kegg_syn.get(w["kegg_compound"], []))
            # the other source's spelling of the same well, when they differ
            if w.get("compound_alias"):
                syns.append(w["compound_alias"])
            strict = variants(w["compound"])
            loose = variants(w["compound"], relax_stereo=True)
            for syn in syns:
                strict |= variants(syn)
                loose |= variants(syn, relax_stereo=True)
            for k in strict:
                self._index[k].add(w["_idx"])
            for k in loose:
                self._index_loose[k].add(w["_idx"])

    # -- lookup -----------------------------------------------------------

    def resolve(self, name, plate_hint=None):
        """Resolve a compound name to candidate wells.

        plate_hint: iterable of plate names the paper says it ran. This is
        what disambiguates compounds present on more than one plate -- the
        single largest precision risk in the corpus.

        Returns dict with keys: status, wells, matched_key, stereo_relaxed.
        status is one of: unique | disambiguated | ambiguous | unmatched

        Resolution is tiered. The strict tier keeps D-/L- distinct; only if
        that finds nothing do we retry with stereochemistry relaxed, and any
        hit found that way is marked `stereo_relaxed` so it can be reviewed
        rather than trusted.
        """
        idxs, matched_key, relaxed = set(), None, False
        for k in variants(name):
            if k in self._index:
                idxs |= self._index[k]
                matched_key = matched_key or k
        if not idxs:
            relaxed = True
            for k in variants(name, relax_stereo=True):
                if k in self._index_loose:
                    idxs |= self._index_loose[k]
                    matched_key = matched_key or k
        if not idxs:
            return {"status": "unmatched", "wells": [], "matched_key": None,
                    "stereo_relaxed": False}

        hits = [self.wells[i] for i in sorted(idxs)]

        if plate_hint:
            hint = {self.canon_plate(p) for p in plate_hint}
            narrowed = [w for w in hits if w["plate_short"] in hint]
            if narrowed:
                status = "unique" if len(narrowed) == 1 else "disambiguated"
                # collapse duplicate wells of the same compound on one plate
                if len({(w["plate_short"], w["well"]) for w in narrowed}) == 1:
                    status = "unique"
                return {"status": status, "wells": narrowed,
                        "matched_key": matched_key, "stereo_relaxed": relaxed}
            # The name resolves, but to no plate this paper says it ran. Either
            # the plate inventory we parsed is incomplete or the table is not
            # PM1-8 data. Assigning the well anyway would record an experiment
            # the paper never claims to have done, so this is surfaced instead.
            return {"status": "plate_conflict", "wells": hits,
                    "matched_key": matched_key, "stereo_relaxed": relaxed}

        if len(hits) == 1:
            return {"status": "unique", "wells": hits,
                    "matched_key": matched_key, "stereo_relaxed": relaxed}
        return {"status": "ambiguous", "wells": hits,
                "matched_key": matched_key, "stereo_relaxed": relaxed}

    @property
    def plates_present(self):
        """Plate names this reference actually covers."""
        if not hasattr(self, "_plates_present"):
            self._plates_present = {w["plate_short"] for w in self.wells}
        return self._plates_present

    @staticmethod
    def canon_plate(p):
        """'PM01', 'PM 1', 'PM1A', 'pm-2a' -> 'PM1' / 'PM2'."""
        m = re.search(r"PM\s*-?\s*0?(\d{1,2})", str(p), re.I)
        return "PM" + m.group(1).lstrip("0") if m else str(p).upper()

    def compound_names(self):
        return sorted({w["compound"] for w in self.wells if w["is_negative_control"] == "no"})

    def __len__(self):
        return len(self.wells)


# Well IDs as they appear in papers: A1, A01, a-1, A 1
WELL_RE = re.compile(r"\b([A-Ha-h])\s*-?\s*(0?[1-9]|1[0-2])\b")
PLATE_RE = re.compile(r"\bPM\s*-?\s*(\d{1,2})\s*([A-D])?\b", re.I)


def canon_well(w):
    m = WELL_RE.search(str(w).strip())
    if not m:
        return None
    return f"{m.group(1).upper()}{int(m.group(2)):02d}"


# Papers routinely write a plate list with the prefix stated once:
#   "PM1, 2a, 3b"   "PM 1-4"   "PM1, PM2 and PM3"   "PM9 and 10"
# A bare PLATE_RE scan finds only the first of these, which silently
# truncates the plate inventory and then causes spurious plate_conflict
# flags downstream. This scans the run of numbers that follows a PM prefix.
PLATE_LIST_RE = re.compile(
    r"\bPM\s*-?\s*0?(\d{1,2})\s*[A-Da-d]?\b"
    r"((?:\s*(?:,|and|&|\+|/|or|through|to|-|–)\s*(?:PM\s*-?\s*)?0?\d{1,2}\s*[A-Da-d]?\b)*)",
    re.I)
_NUM_RE = re.compile(r"\d{1,2}")
_RANGE_SEP = re.compile(r"\s*(?:-|–|through|to)\s*(?:PM\s*-?\s*)?0?\d{1,2}", re.I)


def find_plates(text):
    """All PM plates named in a block of text, canonicalised and deduped.

    Handles both the explicit form ("PM1, PM2") and the elided list form
    ("PM1, 2a, 3b"), including simple ranges ("PM1-4").
    """
    text = text or ""
    out = []

    def add(n):
        if 1 <= n <= 25:
            p = f"PM{n}"
            if p not in out:
                out.append(p)

    for m in PLATE_LIST_RE.finditer(text):
        first = int(m.group(1))
        add(first)
        tail = m.group(2) or ""
        prev = first
        # split the tail into its separator+number chunks so a range like
        # "1-4" expands but a list like "1, 4" does not
        for chunk in re.finditer(
                r"(,|and|&|\+|/|or|through|to|-|–)\s*(?:PM\s*-?\s*)?0?(\d{1,2})", tail, re.I):
            sep, num = chunk.group(1).lower(), int(chunk.group(2))
            if sep in ("-", "–", "through", "to") and num > prev and num - prev <= 24:
                for k in range(prev + 1, num + 1):
                    add(k)
            else:
                add(num)
            prev = num
    return out
