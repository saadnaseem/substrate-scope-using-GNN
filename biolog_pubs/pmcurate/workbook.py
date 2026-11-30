"""CSV -> xlsx packaging. The workbook is a view, never the store (ADR-005).

Two deliberate choices:

* **No colour encoding.** Every call is a word, so the sheet is readable
  without colour and survives being pasted anywhere (US-001).
* **Deterministic output.** Zip entry timestamps and document properties are
  pinned, so two runs over unchanged inputs produce a byte-identical file and
  NFR-005 is actually checkable. The build time lives in out/BUILD.txt rather
  than in a cell, because a timestamp inside the workbook would make every
  rebuild differ and the reproducibility check meaningless.
"""
import csv
import datetime
import os
import re
import zipfile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from . import paths

#: Sheet order is the reading order: the grain, then the view, then references.
SHEETS = [
    ("observations", paths.OBSERVATIONS),
    ("matrix", paths.MATRIX_STRAIN),
    ("plate_setup", paths.PLATE_SETUP),
    ("publications", paths.PUBLICATIONS),
    ("coverage_qc", paths.COVERAGE_QC),
]

_EPOCH = datetime.datetime(2026, 9, 8, 0, 0, 0)   # pinned for determinism
_HEADER = Font(bold=True)
_WRAP = Alignment(vertical="top")

#: Columns that are prose and benefit from a wider default.
_WIDE = {"title", "evidence_quote", "metadata", "reason", "_warning",
         "threshold_note", "papers", "strains", "calls_seen"}


def _read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        r = csv.reader(fh)
        return list(r)


def _numeric(value):
    """Write numbers as numbers so Excel can sort and pivot them.

    Leading-zero strings are left alone -- a well is 'A02' and a substrate id
    must not become 9.0.
    """
    if value in ("", None):
        return None
    s = str(value)
    if s != s.strip() or (len(s) > 1 and s[0] == "0" and "." not in s):
        return s
    try:
        f = float(s)
    except ValueError:
        return s
    return int(f) if f.is_integer() and "." not in s and "e" not in s.lower() else f


def build(path=None, sheets=None):
    """Write the workbook. Returns (path, {sheet: data_row_count})."""
    path = path or paths.WORKBOOK
    sheets = sheets or SHEETS

    wb = Workbook()
    wb.remove(wb.active)
    counts = {}

    for name, csv_path in sheets:
        rows = _read(csv_path)
        if not rows:
            raise SystemExit("%s is empty -- run the pipeline scripts first" % csv_path)
        header, body = rows[0], rows[1:]
        ws = wb.create_sheet(title=name)
        ws.append(header)
        for cell in ws[1]:
            cell.font = _HEADER
            cell.alignment = _WRAP
        for row in body:
            ws.append([_numeric(v) for v in row])

        ws.freeze_panes = "A2"
        ws.auto_filter.ref = "A1:%s%d" % (get_column_letter(len(header)),
                                          len(body) + 1)
        for i, col in enumerate(header, start=1):
            ws.column_dimensions[get_column_letter(i)].width = (
                48 if col in _WIDE else min(max(len(col) + 3, 10), 30))
        counts[name] = len(body)

    wb.properties.created = _EPOCH
    wb.properties.modified = _EPOCH
    wb.properties.creator = "pm-curate"
    wb.properties.title = "Biolog Phenotype MicroArray -- curated publication results"

    os.makedirs(os.path.dirname(path), exist_ok=True)
    wb.save(path)
    _make_deterministic(path)
    return path, counts


_STAMP_RE = re.compile(
    rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*(</dcterms:(?:created|modified)>)")


def _make_deterministic(path):
    """Rewrite the archive with fixed entry timestamps and document dates.

    Two sources of drift, both fixed here so NFR-005 is genuinely checkable:
    openpyxl stamps every zip entry with the wall clock, and it overwrites
    `properties.modified` at save time no matter what was set beforehand.
    Rewriting the finished archive is cheaper and less fragile than
    monkey-patching either.
    """
    pinned = _EPOCH.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    with zipfile.ZipFile(path) as zf:
        entries = []
        for i in sorted(zf.infolist(), key=lambda x: x.filename):
            data = zf.read(i.filename)
            if i.filename == "docProps/core.xml":
                data = _STAMP_RE.sub(rb"\g<1>" + pinned + rb"\g<2>", data)
            entries.append((i.filename, data))
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 9, 8, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            zf.writestr(info, data)
    os.replace(tmp, path)
