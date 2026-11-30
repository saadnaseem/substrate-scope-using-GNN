#!/usr/bin/env python
"""Verify every citation that enters a Phase P manuscript-bound artefact.

Serves: spec 029 FR-045 / NFR-008 (CK-36), spec 030 FR-033, spec 031 FR-034, spec 032 FR-033.

Each reference is resolved against its primary record -- Crossref for DOIs, the arXiv API for
arXiv ids -- and the returned title, first author and year are compared with what is cited.
The script uses ``curl`` because the institution's TLS inspection breaks Python's certificate
chain on this machine. Verification is of the **record**; where a brief attached a specific
quantitative claim to a reference, ``claim_check`` says whether the claim itself was checked
against the source and how the manuscript must word it.

Writes out/citation_check.csv and out/citation_check.md.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, write_dataframe, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

#: (identifier, expected first author, expected year, used for, claim check)
REFS = [
    ("10.1371/journal.pcbi.1011288", "Chari", 2023, "embedding caveat: inter-cluster distances/densities not meaningful (029 FR-037)", "record only"),
    ("10.1101/2024.03.26.586728", "Lause", 2024, "the contested position: 2D embeddings do carry structure (029 FR-037)", "record only; preprint"),
    ("10.1038/s41587-020-00809-z", "Kobak", 2021, "informative initialisation (029 FR-035b)", "record only"),
    ("10.1198/jasa.2009.0111", "Chen", 2009, "chance-corrected LCMC (029 FR-036f)", "record only"),
    ("10.1016/j.neunet.2006.05.014", "Venna", 2006, "trustworthiness and continuity (029 FR-036a)", "record only"),
    ("10.1023/A:1024068626366", "Nadeau", 2003, "corrected resampled t-test (032 FR-011)", "record only"),
    ("10.1007/978-3-540-24775-3_3", "Bouckaert", 2004, "repeated-k-fold extension of the correction (032 FR-011)", "record only"),
    ("10.1162/089976698300017197", "Dietterich", 1998, "naive CV t-test inflates Type-I error (032 FR-011)", "record only"),
    ("10.1111/j.1442-9993.2001.01070.pp.x", "Anderson", 2001, "PERMANOVA (029 FR-036d)", "record only"),
    ("10.1111/j.1541-0420.2005.00440.x", "Anderson", 2006, "PERMDISP (029 FR-036d)", "record only; Crossref 'issued' is the 2005 online date, print Biometrics 2006"),
    ("10.1890/12-2010.1", "Anderson", 2013, "PERMANOVA under heterogeneous dispersion / balance (029 FR-036d)", "record only"),
    ("10.1021/acs.jcim.9b00237", "Yang", 2019, "chemprop D-MPNN (031)", "record only"),
    ("10.1021/acs.jcim.0c00502", "Hirschfeld", 2020, "no UQ method consistently superior; regression-only study (031 FR-022)", "record only; claim wording to be kept qualitative"),
    ("arXiv:2011.12203", "Pappu", 2020, "GNNs vs fingerprints in low-data settings", "abstract checked: supports 'GNNs are not competitive with fingerprint methods in small-data settings'. Does NOT state 'chemprop' or '~1,024 training points' -- the brief's specific threshold is UNVERIFIED and must not be quoted"),
    ("10.1186/s13321-020-00479-8", "Jiang", 2021, "descriptor/fingerprint models match or beat GNNs on small benchmarks", "record only"),
    ("10.1186/s13321-026-01245-y", "Huber", 2026, "count fingerprints vs bits", "record only"),
    ("10.1186/s13321-026-01170-0", "Li", 2026, "folding collisions in Morgan fingerprints (029 FR-024)", "record only"),
    ("10.1021/jm9602928", "Bemis", 1996, "Bemis-Murcko scaffolds", "record only"),
    ("10.1021/ci100050t", "Rogers", 2010, "ECFP", "record only"),
    ("arXiv:2003.06505", "Erickson", 2020, "AutoGluon-Tabular (030)", "record only"),
    ("arXiv:1802.03426", "McInnes", 2018, "UMAP (029)", "record only"),
    ("10.1021/acs.jctc.8b01176", "Bannwarth", 2019, "GFN2-xTB (030)", "record only"),
    ("10.1021/acs.jctc.1c00471", "Ehlert", 2021, "ALPB implicit solvation (030)", "record only"),
    ("10.1186/s13321-019-0336-9", "Ropp", 2019, "Dimorphite-DL protonation (030)", "record only"),
    ("10.1038/s42256-019-0138-9", "Lundberg", 2020, "TreeSHAP (030 FR-026)", "record only"),
    ("10.1080/01621459.1987.10478410", "Efron", 1987, "BCa bootstrap intervals (032 FR-010)", "record only"),
    ("10.1111/j.2517-6161.1995.tb02031.x", "Benjamini", 1995, "Benjamini-Hochberg FDR (032 FR-015)", "record only"),
    ("10.1145/1882471.1882479", "Forman", 2010, "pooled-vs-averaged AUROC bias in cross-validation (limitations)", "record only"),
]
#: JMLR issues no DOIs; verified against the journal's own page instead.
URL_REFS = [
    ("https://www.jmlr.org/papers/v11/ojala10a.html", "Ojala", 2010,
     "within-class feature permutation test (029 FR-042)", "Permutation Tests for Studying Classifier Performance"),
]


def curl(url: str) -> str:
    r = subprocess.run(["curl", "-s", "-m", "25", "-A", "phaseP-citation-check/1.0", url],
                       capture_output=True, text=True)
    return r.stdout


def resolve(ident: str) -> dict:
    if ident.startswith("arXiv:"):
        x = curl(f"https://export.arxiv.org/api/query?id_list={ident[6:]}")
        titles = re.findall(r"<title>(.*?)</title>", x, re.S)
        names = re.findall(r"<name>(.*?)</name>", x)
        years = re.findall(r"<published>(\d{4})", x)
        if len(titles) < 2:
            return dict(status="NOT_FOUND")
        return dict(title=" ".join(titles[1].split()), first_author=names[0].split()[-1] if names else "",
                    year=int(years[0]) if years else None, venue="arXiv")
    try:
        m = json.loads(curl(f"https://api.crossref.org/works/{ident}"))["message"]
    except (json.JSONDecodeError, KeyError):
        return dict(status="NOT_FOUND")
    return dict(title=" ".join((m.get("title") or [""])[0].split()),
                first_author=(m.get("author") or [{}])[0].get("family", ""),
                year=(m.get("issued", {}).get("date-parts") or [[None]])[0][0],
                venue=(m.get("container-title") or [""])[0])


def main() -> int:
    rows = []
    for ident, author, year, used, claim in REFS:
        rec = resolve(ident)
        time.sleep(1.0)
        if rec.get("status") == "NOT_FOUND":
            status = "NOT_FOUND"
        else:
            ok_author = author.lower() in str(rec.get("first_author", "")).lower()
            ok_year = rec.get("year") is not None and abs(int(rec["year"]) - year) <= 1
            status = "VERIFIED" if ok_author and ok_year else "MISMATCH"
        rows.append(dict(identifier=ident, status=status, expected_first_author=author, expected_year=year,
                         verified_title=rec.get("title", ""), verified_first_author=rec.get("first_author", ""),
                         verified_year=rec.get("year", ""), verified_venue=rec.get("venue", ""),
                         used_for=used, claim_check=claim))
    for url, author, year, used, title in URL_REFS:
        page = curl(url)
        ok = title.lower() in page.lower() and author.lower() in page.lower()
        rows.append(dict(identifier=url, status="VERIFIED" if ok else "NOT_FOUND", expected_first_author=author,
                         expected_year=year, verified_title=title if ok else "", verified_first_author=author if ok else "",
                         verified_year=year if ok else "", verified_venue="JMLR 11 (no DOI)", used_for=used,
                         claim_check="record only"))
    df = pd.DataFrame(rows)
    counts = df.status.value_counts().to_dict()
    lines = ["# Citation check — Phase P manuscript-bound references", "",
             f"Resolved against Crossref / arXiv / JMLR by `scripts/09_verify_citations.py`. Status counts: {counts}.", "",
             "Only references with status VERIFIED may appear in a manuscript-bound artefact (spec 029 FR-045).", "",
             "## Claims that must be reworded", ""]
    for r in df[df.claim_check.str.contains("UNVERIFIED|qualitative")].itertuples():
        lines.append(f"- `{r.identifier}` ({r.verified_first_author} {r.verified_year}): {r.claim_check}")
    lines += ["", "## Verified references", ""]
    for r in df[df.status == "VERIFIED"].itertuples():
        doi = r.identifier if r.identifier.startswith(("arXiv", "http")) else f"doi:{r.identifier}"
        lines.append(f"- {r.verified_first_author} et al. ({r.expected_year}) {r.verified_title}. *{r.verified_venue}*. {doi}")
    bad = df[df.status != "VERIFIED"]
    lines += ["", "## Not verified — removed from manuscript-bound artefacts", ""]
    lines += [f"- {r.identifier}: {r.status}" for r in bad.itertuples()] or ["- none"]
    write_dataframe(df, out_path("citation_check.csv"))
    write_text(out_path("citation_check.md"), "\n".join(lines) + "\n")
    print(df[["identifier", "status", "verified_first_author", "verified_year"]].to_string(index=False))
    return 0 if bad.empty else 1


if __name__ == "__main__":
    raise SystemExit(main())
