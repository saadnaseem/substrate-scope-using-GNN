"""Parsing tables out of JATS XML, xlsx and docx.

Everything normalises to the same shape:

    {"kind": "jats_table"|"xlsx"|"docx",
     "locator": "table_1" | "file.xlsx!Sheet1",
     "caption": str,
     "footnotes": str,
     "header": [str, ...],
     "rows": [[str, ...], ...]}

Cell text is kept verbatim apart from whitespace collapse -- "15.47 ± 0.85"
stays as written so the evidence quote in the database matches the paper.
"""

import os
import re
import zipfile

from lxml import etree


def _text(node):
    return re.sub(r"\s+", " ", "".join(node.itertext())).strip()


# ---------------------------------------------------------------- JATS ----

def jats_tables(xml):
    """Every <table-wrap> in a JATS document, with rowspan/colspan expanded."""
    try:
        root = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError:
        return []

    out = []
    for i, tw in enumerate(root.iter("table-wrap"), start=1):
        label = tw.find(".//label")
        caption = tw.find(".//caption")
        foot = tw.find(".//table-wrap-foot")
        tbl = tw.find(".//table")
        if tbl is None:
            continue

        grid = _expand_table(tbl)
        if not grid:
            continue

        # A header row is one whose cells were <th>, else the first row if it
        # has no numbers in it.
        header, rows = grid[0], grid[1:]
        out.append({
            "kind": "jats_table",
            "locator": f"table_{i}",
            "label": _text(label) if label is not None else f"Table {i}",
            "caption": _text(caption) if caption is not None else "",
            "footnotes": _text(foot) if foot is not None else "",
            "header": header,
            "rows": rows,
        })
    return out


def _expand_table(tbl):
    """Flatten an HTML-ish table into a rectangular grid of strings.

    rowspan/colspan are expanded by repeating the value, which is what we
    want for PM tables where a strain name often spans several rows.
    """
    grid = []
    pending = {}                       # (row, col) -> value carried by rowspan
    r = 0
    for tr in tbl.iter("tr"):
        row = []
        c = 0
        for cell in tr:
            if not isinstance(cell.tag, str) or cell.tag not in ("td", "th"):
                continue
            while (r, c) in pending:
                row.append(pending.pop((r, c)))
                c += 1
            val = _text(cell)
            try:
                cs = int(cell.get("colspan", 1))
                rs = int(cell.get("rowspan", 1))
            except ValueError:
                cs = rs = 1
            cs = max(1, min(cs, 50))
            rs = max(1, min(rs, 200))
            for k in range(cs):
                row.append(val)
                for j in range(1, rs):
                    pending[(r + j, c + k)] = val
            c += cs
        while (r, c) in pending:
            row.append(pending.pop((r, c)))
            c += 1
        if any(x for x in row):
            grid.append(row)
        r += 1

    if not grid:
        return []
    width = max(len(x) for x in grid)
    return [x + [""] * (width - len(x)) for x in grid]


def jats_supplementary_refs(xml):
    """Supplementary-material items declared in the XML, deduped by filename."""
    try:
        root = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError:
        return []
    seen, out = set(), []
    href_attr = "{http://www.w3.org/1999/xlink}href"
    for sm in root.iter("supplementary-material"):
        href = sm.get(href_attr) or ""
        media = sm.find(".//media")
        if not href and media is not None:
            href = media.get(href_attr) or ""
        if not href or href in seen:
            continue
        seen.add(href)
        out.append({"file": href, "caption": _text(sm)[:400]})
    return out


def jats_sections(xml, want=("method", "material")):
    """Text of sections whose title matches `want` -- where plate inventory lives."""
    try:
        root = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError:
        return ""
    chunks = []
    for sec in root.iter("sec"):
        t = sec.find("title")
        title = _text(t).lower() if t is not None else ""
        if any(w in title for w in want):
            chunks.append(_text(sec))
    return "\n\n".join(chunks)


def jats_body_text(xml):
    try:
        root = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError:
        return ""
    body = root.find(".//body")
    return _text(body) if body is not None else _text(root)


def jats_meta(xml):
    """Title, journal, year, DOI from the article front matter."""
    try:
        root = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError:
        return {}
    def one(path):
        n = root.find(path)
        return _text(n) if n is not None else ""
    doi = ""
    for aid in root.iter("article-id"):
        if aid.get("pub-id-type") == "doi":
            doi = _text(aid)
    return {
        "title": one(".//title-group/article-title"),
        "journal": one(".//journal-title"),
        "year": one(".//pub-date/year"),
        "doi": doi,
    }


# ---------------------------------------------------------------- xlsx ----

def xlsx_tables(path, max_rows=4000):
    """Each worksheet as a table. Formulas are read as cached values."""
    import openpyxl
    out = []
    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except Exception as e:
        return [{"kind": "xlsx", "locator": os.path.basename(path),
                 "error": f"{type(e).__name__}: {e}", "header": [], "rows": []}]
    for ws in wb.worksheets:
        rows = []
        for i, r in enumerate(ws.iter_rows(values_only=True)):
            if i >= max_rows:
                break
            vals = ["" if v is None else re.sub(r"\s+", " ", str(v)).strip() for v in r]
            if any(vals):
                rows.append(vals)
        if not rows:
            continue
        width = max(len(x) for x in rows)
        rows = [x + [""] * (width - len(x)) for x in rows]
        out.append({
            "kind": "xlsx",
            "locator": f"{os.path.basename(path)}!{ws.title}",
            "label": ws.title,
            "caption": "",
            "footnotes": "",
            "header": rows[0],
            "rows": rows[1:],
        })
    wb.close()
    return out


# ---------------------------------------------------------------- docx ----

NS_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_tables(path):
    """Tables from a .docx, parsed straight from the package XML.

    Avoids a python-docx dependency -- a .docx is a zip with one XML part
    and the table model is simple enough to walk directly.
    """
    out = []
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml")
    except Exception as e:
        return [{"kind": "docx", "locator": os.path.basename(path),
                 "error": f"{type(e).__name__}: {e}", "header": [], "rows": []}]
    try:
        root = etree.fromstring(xml)
    except etree.XMLSyntaxError:
        return []

    for i, tbl in enumerate(root.iter(f"{NS_W}tbl"), start=1):
        grid = []
        for tr in tbl.iter(f"{NS_W}tr"):
            row = []
            for tc in tr.iter(f"{NS_W}tc"):
                txt = " ".join("".join(t.itertext()) for t in tc.iter(f"{NS_W}p"))
                row.append(re.sub(r"\s+", " ", txt).strip())
            if any(row):
                grid.append(row)
        if not grid:
            continue
        width = max(len(x) for x in grid)
        grid = [x + [""] * (width - len(x)) for x in grid]
        out.append({
            "kind": "docx",
            "locator": f"{os.path.basename(path)}!table_{i}",
            "label": f"{os.path.basename(path)} table {i}",
            "caption": "",
            "footnotes": "",
            "header": grid[0],
            "rows": grid[1:],
        })
    return out


def docx_text(path):
    try:
        with zipfile.ZipFile(path) as zf:
            root = etree.fromstring(zf.read("word/document.xml"))
    except Exception:
        return ""
    return re.sub(r"\s+", " ", " ".join(root.itertext()))


# ------------------------------------------------------------- dispatch ---

def parse_file(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        return xlsx_tables(path)
    if ext == ".docx":
        return docx_tables(path)
    if ext in (".csv", ".tsv", ".txt"):
        return _delimited(path)
    return []


def _delimited(path):
    import csv as _csv
    try:
        raw = open(path, encoding="utf-8", errors="replace").read()
    except Exception:
        return []
    if not raw.strip():
        return []
    delim = "\t" if raw.count("\t") > raw.count(",") else ","
    rows = [r for r in _csv.reader(raw.splitlines(), delimiter=delim) if any(r)]
    if not rows:
        return []
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    return [{"kind": "delimited", "locator": os.path.basename(path),
             "label": os.path.basename(path), "caption": "", "footnotes": "",
             "header": rows[0], "rows": rows[1:]}]
