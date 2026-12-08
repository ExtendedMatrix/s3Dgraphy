"""SPOT HEIGHTS FROM A MAPPED TABLE — the generic import (MICRO-PT16, E.D. 8 Dec
2026: «questa funzione vale per i carotaggi (non necessariamente geofisica) e
per i punti quota in generale: possono venire anche da mappe o da
testimonianze di quote, come succede spesso a Roma … un sistema di mapping di
file Excel, perché potrei avere epoche diverse nell'Excel e la cosa va resa
assolutamente modulare»).

A row of a table may be a borehole, a height read on a historical map, a
testimony («a –3,50 dal piano del nuovo fabbricato»), an excavation height.
What they share is the GRAMMAR, and that is all this module writes: for each
reading of a row, through the nodes that already exist —

* a **DocumentNode**: the record itself (a borehole, one per row) or the
  document a column names (a bibliographic source shared by many rows);
* an **ExtractorNode** with ``data.spot_height`` (node datamodel 1.6.67): the
  VALUES read — the type codes as written and, when a vocabulary is named,
  their concepts; the category; the qualifiers («<=», «c.ca», a range); the
  reference of a relative height; the row it comes from;
* its **region**, an AnnotationRegion of kind point in the WORLD (``crs``,
  [E, N, H]) on the document, when the row has a position; without one the
  extractor reads the document directly and is reported «not placed»;
* a **USD** with ``elevation_max_absolute`` / ``elevation_min_absolute``
  whose provenance is the extractor (a height read) or, for depths along
  the core, the PLACE COMBINER of the reading, which also writes the USD's
  ``absolute_position`` (MICRO-PT21, :func:`s3dgraphy.readings.
  declare_place`; the collar and the axis are readings of the record's head
  and axis), in the EPOCH the category is mapped on
  (``has_first_epoch``) — the same epoch written in bulk as the time the
  reading refers to (``data.refers_to``, set_by ``import``);
* the **campaign** of the row (a DTC acquisition of kind ``coring``, as
  MICRO-PT13 writes it) and, for a document per record, the stratigraphy
  inside the core (``overlies`` where the heights say so).

What it does NOT do: interpolate, grid, contour, take the centroid of a
polygon — no geometry is computed here (s3Dgraphy/CLAUDE.md). A position is
read (two columns, or the POINT of a point layer) or given by the caller
(``positions``: a plugin or a tool that computed it). It does not interpret
an acronym nor guess an epoch: the categories and their epochs are said by the
mapping and confirmed or changed at import; a category without an epoch makes
extractors with no time reference, and the report says which.

## The mapping (``kind: "spot_heights"``)

::

    {"name": "…", "kind": "spot_heights", "version": "1.0",
     "source_settings": {"format_type": "xlsx|csv|ods|dbf|shp",
                         "sheet_name": …, "header_row": 1, "start_row": 2},
     "spot_heights": {
       "prefix": "pq",
       "record":   {"id": "NOME", "name": …, "document": …, "source": …,
                    "campaign": …, "note": …, "keep": ["ATTGEO"]},
       "position": {"x": "X", "y": "Y"} | {"geometry": true},
       "crs": "EPSG:3004",
       "heights": "absolute" | "depth" | "relative",
       "heights_by": {"column": "MISURA", "values": {"profondità": "depth"}},
       "reference": {"column": "BOCCAF", "value": …, "label": {…},
                     "label_column": …, "collar": true},
       "absent": [0, "", "nr"],
       "vocabulary": {"scheme": "https://w3id.org/extendedmatrix/vocab/spot-height-type/",
                      "version": "0.1.0"},
       "groups": {"triplet": {"max": "{key}_MAX", "type_max": "N_{key}_MX",
                              "type_min": "N_{key}_MN", "min": "{key}_MIN"},
                  "top": {"max": "{key}", "type_max": "N_{key}"}},
       "categories": [{"key": "TA", "group": "top", "label": {…},
                       "epoch": "Tardoantico", "natural": false,
                       "columns": {…override…}, "constants": {"type_max": "Pq1"}}],
       "category_from": {"column": "Cronologia", "group": "point",
                         "empty": "—", "labels": {…}},
       "epochs": {"TA": "Tardoantico", "GEO": null}
     }}

* A **column reference** is a header name (compared as the sheet importer
  does: case, spaces and punctuation aside), ``@R`` (the spreadsheet's column
  letter) or ``@18`` (its 1-based position) — the 2011 tables have headers on
  five merged rows, and there a letter is the only honest name.
* A **group** is the schema of a repeated set of columns, declared ONCE: its
  roles (``max``, ``min``, ``type_max``, ``type_min``, ``text``) name columns
  through ``{key}`` (the category's key) or as ``+N`` (N columns right of the
  category's ``at``). A category may override any role (``columns``) or fix a
  value (``constants``).
* ``category_from`` reads ONE reading per row whose category is the VALUE of
  a column (a testimony's chronology), with the group it names.
* ``epochs`` maps a category key on an epoch of the graph — by id or by name,
  never guessed; the import may change it (``epochs=`` of :func:`run`).
* ``absent``: the values that mean «not there» (0.00 in the Metro C tables).
* ``heights``: ``absolute`` (the value is the height), ``depth`` (reference −
  value), ``relative`` (reference + a signed value); ``heights_by`` lets a
  column say it ROW BY ROW (a row that gives a depth among rows of heights).
* ``vocabulary``: the SKOS scheme the type codes are read in (its
  ``skos:notation``): the concept and its ``relation`` are READ from it
  (installed through the vocabulary manager, or ``path``); a code it does not
  know is kept as written and reported.

Functions: :func:`read_source`, :func:`propose`, :func:`validate`,
:func:`preview`, :func:`run` (the import and its report).
"""
from __future__ import annotations

import csv
import io
import math
import os
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

KIND = "spot_heights"
#: the sources a spot-height mapping reads
FORMATS = ("xlsx", "csv", "ods", "dbf", "shp")
HEIGHTS = ("absolute", "depth", "relative")
ROLES = ("max", "min", "type_max", "type_min", "text")
DEFAULT_ABSENT: Tuple[Any, ...] = (0, "", "nr", "n.r.", "n/r")
DEFAULT_PREFIX = "pq"
#: ``ExtractorNode.data.spot_height`` (node datamodel 1.6.64, widened 1.6.67)
SPOT_KEY = "spot_height"
COLLAR_KEY = "collar_elevation"
BOREHOLE_KEY = "borehole"
HEIGHT_QUALIA = ("elevation_max_absolute", "elevation_min_absolute")
#: the qualifiers a value may carry, as read (never corrected)
QUALIFIERS = ("le", "ge", "approx", "range")


class SpotMappingError(ValueError):
    """A spot-height mapping that cannot be applied (said in words)."""


# ── the source ───────────────────────────────────────────────────────────────

def _letter(n: int) -> str:
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _letter_index(text: str) -> Optional[int]:
    t = text.strip().upper()
    if t.isdigit():
        return int(t) - 1 if int(t) >= 1 else None
    if not t or not t.isalpha():
        return None
    n = 0
    for ch in t:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _norm(name: Any) -> str:
    """A header compared as the sheet importer compares it (mapped_xlsx_importer)."""
    s = unicodedata.normalize("NFKC", str(name if name is not None else "")).strip().upper()
    # «#TA», «#st.in.max»: the 2011 tables write the CODE column with a «#»
    # where the GIS export writes «N_» — one name for both
    s = re.sub(r"^#\s*", "N_", s)
    s = re.sub(r"[\s\-/\\()\[\].,;:–—'\"“”‘’]+", "_", s)
    return s.strip("_")


def format_of(path: str, declared: Optional[str] = None) -> str:
    if declared:
        return str(declared).lower()
    ext = os.path.splitext(str(path))[1].lower().lstrip(".")
    return {"xlsm": "xlsx", "tsv": "csv", "txt": "csv"}.get(ext, ext)


def _ods_rows(path: str, sheet: Any) -> Tuple[List[str], List[List[Any]]]:
    """The cells of one sheet of an OpenDocument spreadsheet, read with the
    standard library (no odfpy): repeated rows/columns expanded up to the last
    filled cell; a number is the cell's ``office:value``, else its text."""
    T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    TX = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    OF = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    with zipfile.ZipFile(path) as zf:
        root = ET.fromstring(zf.read("content.xml"))
    tables = list(root.iter(T + "table"))
    names = [t.get(T + "name") for t in tables]
    if not tables:
        raise SpotMappingError(f"{os.path.basename(path)}: no sheet")
    if sheet is None or sheet == 0 or sheet == "":
        tb = tables[0]
    elif isinstance(sheet, int):
        tb = tables[sheet]
    else:
        want = str(sheet).strip().casefold()
        hit = [t for t, n in zip(tables, names) if str(n).strip().casefold() == want]
        if not hit:
            raise SpotMappingError(f"no sheet {sheet!r} (have: {', '.join(map(str, names))})")
        tb = hit[0]
    rows: List[List[Any]] = []
    pending_empty = 0
    for row in tb.iter(T + "table-row"):
        rep = int(row.get(T + "number-rows-repeated", "1"))
        cells: List[Any] = []
        for c in row:
            if not c.tag.endswith("table-cell") and not c.tag.endswith("covered-table-cell"):
                continue
            cr = int(c.get(T + "number-columns-repeated", "1"))
            vtype = c.get(OF + "value-type")
            if vtype in ("float", "percentage", "currency"):
                try:
                    val: Any = float(c.get(OF + "value"))
                except (TypeError, ValueError):
                    val = None
            else:
                val = "\n".join("".join(p.itertext()) for p in c.findall(TX + "p")) or None
            cells.extend([val] * min(cr, 512))
        while cells and (cells[-1] is None or cells[-1] == ""):
            cells.pop()
        if not cells:
            pending_empty += min(rep, 1000)
            continue
        rows.extend([[] for _ in range(pending_empty)])
        pending_empty = 0
        rows.extend([list(cells) for _ in range(min(rep, 1000))])
    return [str(n) for n in names], rows


def _xlsx_rows(path: str, sheet: Any) -> Tuple[List[str], List[List[Any]]]:
    from openpyxl import load_workbook  # noqa: PLC0415
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        names = list(wb.sheetnames)
        if sheet is None or sheet == 0 or sheet == "":
            ws = wb[names[0]]
        elif isinstance(sheet, int):
            ws = wb[names[sheet]]
        else:
            want = str(sheet).strip().casefold()
            hit = [n for n in names if n == sheet] or [n for n in names if n.strip().casefold() == want]
            if not hit:
                raise SpotMappingError(f"no sheet {sheet!r} (have: {', '.join(names)})")
            ws = wb[hit[0]]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    while rows and not any(v not in (None, "") for v in rows[-1]):
        rows.pop()
    return names, rows


def _csv_rows(path: str) -> List[List[Any]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        text = fh.read()
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return [list(r) for r in csv.reader(io.StringIO(text), dialect)]


def read_source(path: str, settings: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """The table a spot-height mapping reads: ``{format, table, sheets,
    header (the names, one per column), letters, rows (lists of cells),
    first_row (the 1-based row of rows[0]), positions ({row index: [x, y]}
    read from a POINT geometry), geometry (the layer's kind or None), note}``.

    xlsx (openpyxl), csv, ods (standard library), dbf and shp (the core's
    reader, without GDAL). A layer of POINTS gives each row its point; a
    layer of polygons gives no position — its centroid is a computation, not
    a reading (s3Dgraphy/CLAUDE.md): the tool or the plugin passes it as
    ``positions``, or the mapping uses the point layer or two columns."""
    s = dict(settings or {})
    fmt = format_of(path, s.get("format_type"))
    if fmt not in FORMATS:
        raise SpotMappingError(f"a spot-height table is one of {', '.join(FORMATS)}, not {fmt!r}")
    sheets: List[str] = []
    positions: Dict[int, List[float]] = {}
    geometry = None
    note = None
    if fmt in ("dbf", "shp"):
        from ..gis.shapefile import _read_dbf, read_shapefile  # noqa: PLC0415
        if fmt == "shp":
            shp = read_shapefile(path)
            geometry = shp.get("geometry_type")
            recs = []
            for i, f in enumerate(shp["features"]):
                recs.append(dict(f.get("attributes") or {}))
                c = f.get("coords")
                pt = _point_of(c) if geometry in ("Point", "MultiPoint") else None
                if pt is not None:
                    positions[i] = pt
            if geometry not in ("Point", "MultiPoint"):
                note = (f"a layer of {geometry}: no position is read from it (its centroid is a "
                        f"computation; give the point layer, two columns, or positions)")
            fields = [f["name"] if isinstance(f, dict) else str(f) for f in shp.get("fields") or []]
        else:
            recs = _read_dbf(path, s.get("encoding") or "latin-1")
            fields = list(recs[0]) if recs else []
        fields = fields or (list(recs[0]) if recs else [])
        rows = [[r.get(f) for f in fields] for r in recs]
        return {"format": fmt, "table": os.path.basename(path), "sheets": [], "header": fields,
                "letters": [_letter(i) for i in range(len(fields))], "rows": rows, "first_row": 2,
                "header_row": 1, "positions": positions, "geometry": geometry, "note": note}
    if fmt == "xlsx":
        sheets, grid = _xlsx_rows(path, s.get("sheet_name"))
    elif fmt == "ods":
        sheets, grid = _ods_rows(path, s.get("sheet_name"))
    else:
        grid = _csv_rows(path)
    hr = int(s.get("header_row") or 1)
    if hr < 1:
        raise SpotMappingError("header_row is 1-based")
    start = int(s.get("start_row") or (hr + 1))
    width = max((len(r) for r in grid), default=0)
    head = list(grid[hr - 1]) if len(grid) >= hr else []
    head = [("" if h is None else str(h).strip()) for h in head] + [""] * (width - len(head))
    body = [list(r) + [None] * (width - len(r)) for r in grid[start - 1:]]
    while body and not any(v not in (None, "") for v in body[-1]):
        body.pop()
    return {"format": fmt, "table": os.path.basename(path), "sheets": sheets, "header": head,
            "letters": [_letter(i) for i in range(width)], "rows": body, "first_row": start,
            "header_row": hr, "positions": positions, "geometry": geometry, "note": note}


def _point_of(coords: Any) -> Optional[List[float]]:
    """The POINT of a point or of a multipoint of one point — read, not
    computed; a multipoint of several points has no single position."""
    c = coords
    while isinstance(c, list) and len(c) == 1 and isinstance(c[0], list):
        c = c[0]
    if isinstance(c, list) and len(c) >= 2 and all(isinstance(v, (int, float)) for v in c[:2]):
        return [float(c[0]), float(c[1])]
    return None


# ── columns ──────────────────────────────────────────────────────────────────

class _Columns:
    def __init__(self, header: Sequence[str]):
        self.header = list(header)
        self.by_norm: Dict[str, int] = {}
        for i, h in enumerate(self.header):
            k = _norm(h)
            if k and k not in self.by_norm:
                self.by_norm[k] = i

    def index(self, ref: Any) -> Optional[int]:
        if ref is None or ref == "":
            return None
        if isinstance(ref, int):
            return ref - 1 if ref >= 1 else None
        r = str(ref).strip()
        if r.startswith("@"):
            i = _letter_index(r[1:])
            return i if i is not None and i < max(len(self.header), 1) + 4096 else None
        return self.by_norm.get(_norm(r))

    def label(self, i: Optional[int]) -> Optional[str]:
        if i is None:
            return None
        name = self.header[i] if i < len(self.header) else ""
        return f"{name} ({_letter(i)})" if name else _letter(i)


def _expand(template: Any, key: str, at: Optional[int], cols: _Columns) -> Tuple[Optional[int], Optional[str]]:
    """A group's role for one category: ``(column index, the reference as
    resolved)``; ``+N`` is N columns right of the category's ``at``."""
    if template is None or template == "":
        return None, None
    t = str(template)
    m = re.fullmatch(r"\s*\+\s*(\d+)\s*", t)
    if m:
        if at is None:
            return None, t
        return at + int(m.group(1)), "@" + _letter(at + int(m.group(1)))
    ref = t.replace("{key}", key)
    return cols.index(ref), ref


def categories_of(spec: Mapping[str, Any], cols: _Columns) -> List[Dict[str, Any]]:
    """The categories of a mapping, their groups EXPANDED: ``[{key, label,
    group, at, columns: {role: index}, refs: {role: as written}, missing:
    [role], constants, natural, present}]``."""
    groups = spec.get("groups") or {}
    out = []
    for c in spec.get("categories") or []:
        if not isinstance(c, Mapping) or not str(c.get("key") or "").strip():
            continue
        key = str(c["key"]).strip()
        g = groups.get(c.get("group")) if c.get("group") else {}
        if c.get("group") and not isinstance(g, Mapping):
            g = {}
        at = cols.index(c.get("at")) if c.get("at") is not None else None
        roles = dict(g or {})
        roles.update(c.get("columns") or {})
        idx, refs, missing = {}, {}, []
        for role in ROLES:
            tpl = roles.get(role)
            if tpl in (None, ""):
                continue
            i, ref = _expand(tpl, key, at, cols)
            refs[role] = ref
            if i is None:
                missing.append(role)
            else:
                idx[role] = i
        out.append({"key": key, "label": c.get("label"), "group": c.get("group"), "at": at,
                    "columns": idx, "refs": refs, "missing": missing,
                    "constants": dict(c.get("constants") or {}), "concept": c.get("concept"),
                    "natural": bool(c.get("natural")), "present": bool(c.get("present"))})
    return out


# ── values ───────────────────────────────────────────────────────────────────

_NUM = r"(\d+(?:[.,]\d+)?)"
_APPROX = re.compile(r"\(?\s*(c\.\s*ca|circa|ca\.|approx\.?|~)\s*\)?", re.I)


def _to_float(t: str) -> Optional[float]:
    t = t.strip()
    if t.count(",") == 1 and "." not in t:
        t = t.replace(",", ".")
    elif t.count(",") >= 1 and t.count(".") == 1 and t.index(",") < t.index("."):
        t = t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def is_absent(v: Any, absent: Sequence[Any] = DEFAULT_ABSENT) -> bool:
    if v is None:
        return True
    if isinstance(v, float) and math.isnan(v):
        return True
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return any(isinstance(a, (int, float)) and not isinstance(a, bool) and float(a) == float(v) for a in absent)
    s = str(v).strip()
    keys = {str(a).strip().casefold() for a in absent if not isinstance(a, (int, float)) or isinstance(a, bool)}
    if s.casefold() in keys:
        return True
    f = _to_float(s)
    return f is not None and any(isinstance(a, (int, float)) and not isinstance(a, bool) and float(a) == f for a in absent)


def parse_value(v: Any, absent: Sequence[Any] = DEFAULT_ABSENT) -> Dict[str, Any]:
    """A height as a table writes it, read and never corrected: ``{value,
    low, qualifier, rest, problem, absent}``.

    ``45,90`` (a comma decimal) → 45.9; ``<=36,90`` → 36.9 ``le`` (an upper
    bound); ``>= 3`` → ``ge``; ``30,80 c.ca`` / ``45,00 (circa)`` →
    ``approx``; ``25,00-30,00`` → 30.0 with ``low`` 25.0, ``range``; ``– 3,50
    «dal piano…»`` → −3.5 with the words in ``rest``; a value in ``absent``
    (0.00, empty, «nr») → ``absent``; anything else → ``problem``."""
    out: Dict[str, Any] = {"value": None, "low": None, "qualifier": None, "rest": None,
                           "problem": None, "absent": False}
    if is_absent(v, absent):
        out["absent"] = True
        return out
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        out["value"] = float(v)
        return out
    s = unicodedata.normalize("NFKC", str(v)).strip()
    q = None
    if _APPROX.search(s):
        q = "approx"
        s = _APPROX.sub(" ", s).strip()
    m = re.match(r"^(<=|>=|≤|≥|<|>)\s*", s)
    if m:
        q = "le" if m.group(1) in ("<=", "≤", "<") else "ge"
        s = s[m.end():]
    m = re.match(r"^([+\-–−]?)\s*" + _NUM + r"(?![\d,.])", s)
    if not m:
        out["problem"] = f"not a number: {str(v).strip()!r}"
        return out
    sign = -1.0 if m.group(1) in ("-", "–", "−") else 1.0
    val = _to_float(m.group(2))
    rest = s[m.end():].strip()
    r2 = re.match(r"^[-–]\s*" + _NUM + r"(?![\d,.])", rest)
    if r2 and sign > 0:
        hi = _to_float(r2.group(1))
        if val is not None and hi is not None:
            out["value"], out["low"] = max(val, hi), min(val, hi)
            out["qualifier"] = "range"
            rest = rest[r2.end():].strip()
            out["rest"] = rest or None
            if q == "approx":
                out["rest"] = ((out["rest"] or "") + " c.ca").strip()
            return out
    if val is None or re.match(r"^[.,]", rest):
        out["problem"] = f"not a number: {str(v).strip()!r}"
        return out
    out["value"] = sign * val
    out["qualifier"] = q
    out["rest"] = rest or None
    return out


# ── the vocabulary of the type codes ─────────────────────────────────────────

def _code_key(code: Any) -> str:
    return re.sub(r"\s+", "", str(code or "")).upper()


def _skos_codes_rdflib(data: bytes, fmt: str, scheme: str) -> Dict[str, Dict[str, Any]]:
    import rdflib  # noqa: PLC0415
    from rdflib.namespace import SKOS  # noqa: PLC0415
    g = rdflib.Graph()
    g.parse(data=data, format={"ttl": "turtle", "nt": "nt", "rdf": "xml", "rdfxml": "xml"}.get(fmt, "turtle"))
    out: Dict[str, Dict[str, Any]] = {}
    for c in set(g.subjects(SKOS.notation, None)):
        uri = str(c)
        if scheme and not uri.startswith(scheme):
            continue
        labels = {o.language or "": str(o) for o in g.objects(c, SKOS.prefLabel)}
        notes = [str(o) for o in g.objects(c, SKOS.scopeNote)]
        for n in g.objects(c, SKOS.notation):
            out[_code_key(n)] = {"concept": uri, "notation": str(n), "labels": labels,
                                 "relation": _relation(notes)}
    return out


def _relation(notes: Sequence[str]) -> Optional[str]:
    for n in notes:
        m = re.match(r"\s*relation:\s*([a-z_]+)", n)
        if m:
            return m.group(1)
    return None


def _skos_codes_text(text: str, scheme: str) -> Dict[str, Dict[str, Any]]:
    """A Turtle reader for the shape of the EM modules (one subject per
    block, ``prefix:local a skos:Concept ; … .``), used when rdflib is not
    installed: the notation, the prefLabels, the scopeNote's relation."""
    prefixes = dict(re.findall(r"@prefix\s+([\w-]*):\s*<([^>]+)>\s*\.", text))
    out: Dict[str, Dict[str, Any]] = {}
    for m in re.finditer(r"(?ms)^([\w-]*):([\w.-]+)\s+a\s+skos:Concept\b(.*?)\s\.\s*$", text):
        pfx, local, body = m.groups()
        uri = prefixes.get(pfx, "") + local
        if scheme and not uri.startswith(scheme):
            continue
        labels = {lang: lab for lab, lang in re.findall(r'skos:prefLabel\s+"([^"]*)"@([\w-]+)', body)}
        notes = re.findall(r'skos:scopeNote\s+"([^"]*)"', body)
        for n in re.findall(r'skos:notation\s+"([^"]*)"', body):
            out[_code_key(n)] = {"concept": uri, "notation": n, "labels": labels, "relation": _relation(notes)}
    return out


def _vocab_file(vocab: Mapping[str, Any], base_dir: Optional[str]) -> Optional[Path]:
    p = vocab.get("path")
    if p:
        q = Path(str(p)).expanduser()
        if not q.is_absolute() and base_dir:
            q = Path(base_dir) / q
        return q if q.is_file() else None
    scheme = vocab.get("scheme")
    if not scheme:
        return None
    try:
        from ..authorities.packages import find_installed  # noqa: PLC0415
        found = find_installed(str(scheme), vocab.get("version"))
    except Exception:   # noqa: BLE001 — no manager, no vocabulary: said by the caller
        found = []
    for folder, manifest in found:
        src = (manifest.get("source") or {}).get("file")
        cands = [Path(folder) / src] if src else []
        cands += sorted(Path(folder).glob("*.ttl")) + sorted(Path(folder).glob("*.nt")) + sorted(Path(folder).glob("*.rdf"))
        for c in cands:
            if c.is_file():
                return c
    return None


def code_table(vocab: Optional[Mapping[str, Any]], *, base_dir: Optional[str] = None) -> Dict[str, Any]:
    """The codes of the vocabulary a mapping names: ``{status (read |
    not_found | none), scheme, version, file, codes: {CODE: {concept,
    notation, labels, relation}}}``. Read from the vocabulary, never written
    here: another community brings another scheme and the same import reads
    it."""
    if not vocab or not vocab.get("scheme") and not vocab.get("path"):
        return {"status": "none", "codes": {}}
    f = _vocab_file(vocab, base_dir)
    base = {"scheme": vocab.get("scheme"), "version": vocab.get("version")}
    if f is None:
        return {**base, "status": "not_found", "file": None, "codes": {}}
    data = f.read_bytes()
    fmt = f.suffix.lstrip(".").lower()
    scheme = str(vocab.get("scheme") or "")
    try:
        codes = _skos_codes_rdflib(data, fmt, scheme)
    except ImportError:
        codes = _skos_codes_text(data.decode("utf-8"), scheme)
    if not base["version"]:
        m = re.search(rb'owl:versionInfo\s+"([^"]+)"', data)
        base["version"] = m.group(1).decode() if m else None
    return {**base, "status": "read", "file": str(f), "codes": codes}


# ── validation ───────────────────────────────────────────────────────────────

def is_spot_mapping(mapping: Any) -> bool:
    return isinstance(mapping, Mapping) and (mapping.get("kind") == KIND or isinstance(mapping.get(KIND), Mapping))


def validate(mapping: Mapping[str, Any]) -> Dict[str, Any]:
    """``{ok, errors, warnings}`` of a spot-height mapping, structural (no
    source read): what makes it unusable is an error, what makes it
    surprising a warning — an editor saves work in progress."""
    errors: List[str] = []
    warnings: List[str] = []
    spec = mapping.get(KIND)
    if not isinstance(spec, Mapping):
        return {"ok": False, "errors": [f"a {KIND} mapping needs its block «{KIND}»"], "warnings": []}
    settings = mapping.get("source_settings") or mapping.get("table_settings") or {}
    fmt = str(settings.get("format_type") or "").lower()
    if fmt and fmt not in FORMATS:
        errors.append(f"source_settings.format_type {fmt!r} is not one of {list(FORMATS)}")
    rec = spec.get("record") or {}
    if not rec.get("id"):
        errors.append("record.id is missing: the column that identifies a row (a borehole, a point)")
    pos = spec.get("position") or {}
    if pos and not pos.get("geometry") and bool(pos.get("x")) != bool(pos.get("y")):
        errors.append("position: x and y go together")
    if not pos:
        warnings.append("no position: the readings will not be placed in the world (reported, kept)")
    heights = spec.get("heights", "absolute")
    if heights not in HEIGHTS:
        errors.append(f"heights {heights!r} is not one of {list(HEIGHTS)}")
    ref = spec.get("reference") or {}
    hb = spec.get("heights_by") or {}
    row_modes = set((hb.get("values") or {}).values()) if hb else set()
    if hb and not hb.get("column"):
        errors.append("heights_by.column is missing")
    bad_modes = sorted(m for m in row_modes if m not in HEIGHTS)
    if bad_modes:
        errors.append(f"heights_by.values: {bad_modes} not in {list(HEIGHTS)}")
    if (heights in ("depth", "relative") or row_modes & {"depth", "relative"}) and not (
            ref.get("column") or ref.get("value") is not None):
        errors.append("depths or relative heights need a reference (reference.column or reference.value)")
    groups = spec.get("groups") or {}
    if not isinstance(groups, Mapping):
        errors.append("groups is an object {name: {role: column template}}")
        groups = {}
    for gname, g in groups.items():
        if not isinstance(g, Mapping):
            errors.append(f"group {gname!r} is not an object")
            continue
        bad = [r for r in g if r not in ROLES]
        if bad:
            errors.append(f"group {gname!r}: unknown roles {bad} (roles: {list(ROLES)})")
        if not (g.get("max") or g.get("min")):
            errors.append(f"group {gname!r} reads no height (max or min)")
    cats = spec.get("categories") or []
    keys = []
    for i, c in enumerate(cats):
        if not isinstance(c, Mapping) or not str(c.get("key") or "").strip():
            errors.append(f"categories[{i}]: a category needs its key")
            continue
        keys.append(str(c["key"]).strip())
        if c.get("group") and c["group"] not in groups:
            errors.append(f"category {c['key']!r}: no group {c['group']!r}")
        roles = dict(groups.get(c.get("group")) or {}) if c.get("group") else {}
        roles.update(c.get("columns") or {})
        if not (roles.get("max") or roles.get("min")):
            errors.append(f"category {c['key']!r} reads no height (max or min)")
        if any(re.fullmatch(r"\s*\+\s*\d+\s*", str(v)) for v in roles.values() if v) and c.get("at") is None:
            errors.append(f"category {c['key']!r}: its group counts columns (+N) from «at», which is missing")
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        errors.append(f"categories declared twice: {dup}")
    cf = spec.get("category_from")
    if cf:
        if not cf.get("column"):
            errors.append("category_from.column is missing")
        if not cf.get("group") or cf.get("group") not in groups:
            errors.append("category_from.group must name a group")
    if not cats and not cf:
        errors.append("no category: say the categories (columns) or category_from (a column whose value is the category)")
    epochs = spec.get("epochs") or {}
    for c in cats:
        if isinstance(c, Mapping) and c.get("key") and c.get("epoch") is None and epochs.get(c["key"]) is None:
            warnings.append(f"category {c['key']!r} has no epoch: its extractors will have no time reference")
    v = spec.get("vocabulary")
    if not v:
        warnings.append("no vocabulary for the type codes: they are kept as written, not interpreted")
    elif not (v.get("scheme") or v.get("path")):
        errors.append("vocabulary: name its scheme (IRI) or its path")
    if pos and not spec.get("crs"):
        warnings.append("no crs in the mapping: it must be declared at import (EPSG:<n>)")
    return {"ok": not errors, "errors": errors, "warnings": warnings}


# ── proposing a mapping from the columns ─────────────────────────────────────

def propose(header: Sequence[str]) -> Dict[str, Any]:
    """The categories a table SEEMS to hold, for an editor to offer (the
    person confirms, renames, maps on epochs): a height column ``X`` /
    ``X_MAX`` / ``X_MX`` (and ``X_MIN`` / ``X_MN``) with a type column
    ``N_X…``; the columns of each category written as a TEMPLATE in
    ``{key}``, and the categories with the same template gathered in ONE
    group. ``{groups: {name: {role: template}}, categories: [{key, group,
    columns?}]}``. Acronyms are never interpreted, no epoch is proposed."""
    # compared NORMALISED (_norm: case, punctuation, «#» = «N_»), so «st.in.max»
    # and «ST_IN_MAX» are one name; the templates are written normalised too,
    # and resolve against the header the same way
    fs = [n for n in (_norm(h) for h in header if h) if n]
    fs = list(dict.fromkeys(fs))
    types = [f for f in fs if f.startswith("N_")]
    used = set()
    found = []

    def base_of(f):
        u = f.upper()
        for suf, kind in (("_MAX", "max"), ("_MX", "max"), ("_MIN", "min"), ("_MN", "min")):
            if u.endswith(suf):
                return f[: -len(suf)], kind
        return f, "max"
    bases: Dict[str, Dict[str, str]] = {}
    for f in fs:
        if f in types:
            continue
        b, kind = base_of(f)
        bases.setdefault(b, {})[kind] = f
    for b, g in bases.items():
        cands = [t for t in types if t[2:].upper().startswith(b.upper()) and t not in used]
        cands = [t for t in cands if not any(len(o) > len(b) and t[2:].upper().startswith(o.upper()) for o in bases)]
        if not cands:
            continue
        tmax = next((t for t in cands if t.upper().endswith(("_MX", "_MAX"))), None)
        tmin = next((t for t in cands if t.upper().endswith(("_MN", "_MIN"))), None)
        rest = [t for t in cands if t not in (tmax, tmin)]
        if tmax is None and rest:
            tmax = rest.pop(0)
        used.update(t for t in (tmax, tmin) if t)
        cols = {"max": g.get("max"), "min": g.get("min"), "type_max": tmax, "type_min": tmin}
        found.append((b, {k: v for k, v in cols.items() if v}))
    groups: Dict[str, Dict[str, str]] = {}
    sig_name: Dict[Tuple, str] = {}
    cats = []
    for key, cols in found:
        tpl = {r: c.replace(key, "{key}", 1) if key in c else c for r, c in cols.items()}
        sig = tuple(sorted(tpl.items()))
        if any("{key}" not in v for v in tpl.values()):
            cats.append({"key": key, "columns": cols})
            continue
        if sig not in sig_name:
            n = len(tpl)
            name = {2: "pair", 3: "triplet", 4: "quadruplet"}.get(n, f"group{n}")
            while name in groups:
                name += "+"
            sig_name[sig] = name
            groups[name] = tpl
        cats.append({"key": key, "group": sig_name[sig]})
    # a group of ONE category is no repetition: its columns are written out
    count: Dict[str, int] = {}
    for c in cats:
        if c.get("group"):
            count[c["group"]] = count.get(c["group"], 0) + 1
    for c in cats:
        g = c.get("group")
        if g and count[g] == 1:
            c.pop("group")
            c["columns"] = {r: v.replace("{key}", c["key"]) for r, v in groups[g].items()}
    groups = {k: v for k, v in groups.items() if count.get(k, 0) > 1}
    return {"groups": groups, "categories": cats}


# ── epochs ───────────────────────────────────────────────────────────────────

def graph_epochs(graph: Any) -> List[Dict[str, Any]]:
    out = []
    for n in getattr(graph, "nodes", []) or []:
        if (getattr(n, "node_type", None) or type(n).__name__) in ("EpochNode", "epoch"):
            out.append({"id": n.node_id, "name": getattr(n, "name", None) or n.node_id,
                        "start": getattr(n, "start_time", None), "end": getattr(n, "end_time", None)})
    return out


def resolve_epoch(graph: Any, value: Any) -> Optional[str]:
    """An epoch said by id or by NAME (compared without case and outer
    spaces) → its id; None when the graph has none such. Never a guess."""
    if value in (None, ""):
        return None
    eps = graph_epochs(graph) if graph is not None else []
    v = str(value).strip()
    for e in eps:
        if e["id"] == v:
            return e["id"]
    hits = [e["id"] for e in eps if str(e["name"]).strip().casefold() == v.casefold()]
    return hits[0] if len(hits) == 1 else None


def epoch_table(spec: Mapping[str, Any], keys: Sequence[str], graph: Any = None,
                override: Optional[Mapping[str, Any]] = None) -> List[Dict[str, Any]]:
    """The table category → epoch an import uses: the mapping's (the
    category's ``epoch``, else ``epochs``), CHANGED by ``override`` (what the
    person confirmed or chose at import; an explicit None takes the epoch
    away). ``[{key, said, epoch (an id of the graph or None), source
    (mapping | import), unresolved}]``."""
    cats = {str(c.get("key")).strip(): c for c in spec.get("categories") or [] if isinstance(c, Mapping) and c.get("key")}
    m_epochs = dict(spec.get("epochs") or {})
    out = []
    for k in keys:
        said = cats.get(k, {}).get("epoch") if cats.get(k, {}).get("epoch") is not None else m_epochs.get(k)
        src = "mapping"
        if override is not None and k in override:
            said, src = override[k], "import"
        eid = resolve_epoch(graph, said) if graph is not None else None
        out.append({"key": k, "said": said, "epoch": eid, "source": src,
                    "unresolved": bool(said not in (None, "") and eid is None)})
    return out


# ── planning the readings of the rows ────────────────────────────────────────

def _slug(s: Any) -> str:
    t = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    t = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in t.strip())
    t = re.sub(r"_+", "_", t).strip("_")
    return t or "x"


def _cell(row: Sequence[Any], i: Optional[int]) -> Any:
    if i is None or i >= len(row):
        return None
    v = row[i]
    if isinstance(v, str):
        v = v.strip()
        return v or None
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def _text(v: Any) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    s = str(v).strip()
    return s or None


def _lab(label: Any, lang: str) -> Optional[str]:
    if isinstance(label, Mapping):
        return label.get(lang) or label.get("en") or next(iter(label.values()), None)
    return str(label) if label else None


def plan(mapping: Mapping[str, Any], src: Mapping[str, Any], *, graph: Any = None,
         epochs: Optional[Mapping[str, Any]] = None, positions: Optional[Mapping[Any, Sequence[float]]] = None,
         limit: Optional[int] = None, lang: str = "it", base_dir: Optional[str] = None) -> Dict[str, Any]:
    """What the import WILL do, row by row, without writing: ``{records:
    [{row, id, name, document, document_name, position, campaign, source,
    note, keep, reference, readings: [{key, label, max, min, low, type_max,
    type_min, concept_max, concept_min, relation_max, relation_min,
    qualifier_max, qualifier_min, text, epoch, natural, present}]}],
    skipped_rows, skipped_readings, absent, categories, epochs, vocabulary,
    unknown_codes, missing_columns}``."""
    spec = mapping.get(KIND) or {}
    cols = _Columns(src["header"])
    rec = spec.get("record") or {}
    i_id = cols.index(rec.get("id"))
    if i_id is None:
        raise SpotMappingError(f"record.id {rec.get('id')!r} names no column of the table")
    i_name = cols.index(rec.get("name")) if rec.get("name") else None
    i_doc = cols.index(rec.get("document")) if rec.get("document") else None
    i_src = cols.index(rec.get("source")) if rec.get("source") else None
    i_camp = cols.index(rec.get("campaign")) if rec.get("campaign") else None
    i_note = cols.index(rec.get("note")) if rec.get("note") else None
    keep = [(k, cols.index(k)) for k in rec.get("keep") or []]
    pos = spec.get("position") or {}
    i_x = cols.index(pos.get("x")) if pos.get("x") else None
    i_y = cols.index(pos.get("y")) if pos.get("y") else None
    # MICRO-PT18: the axis of a sounding (optional columns): inclination from
    # the vertical and azimuth, in degrees — the georeference of the record
    i_inc = cols.index(pos.get("inclination")) if pos.get("inclination") else None
    i_azi = cols.index(pos.get("azimuth")) if pos.get("azimuth") else None
    use_geom = bool(pos.get("geometry"))
    ref = spec.get("reference") or {}
    i_ref = cols.index(ref.get("column")) if ref.get("column") else None
    i_refl = cols.index(ref.get("label_column")) if ref.get("label_column") else None
    heights = spec.get("heights", "absolute")
    hb = spec.get("heights_by") or {}
    i_hb = cols.index(hb.get("column")) if hb.get("column") else None
    hb_values = {str(k).strip().casefold(): v for k, v in (hb.get("values") or {}).items()}
    absent = spec.get("absent") if spec.get("absent") is not None else list(DEFAULT_ABSENT)
    cats = categories_of(spec, cols)
    missing_columns: List[Dict[str, Any]] = []
    for name, i, said in (("record.id", i_id, rec.get("id")), ("record.name", i_name, rec.get("name")),
                          ("record.document", i_doc, rec.get("document")), ("record.source", i_src, rec.get("source")),
                          ("record.campaign", i_camp, rec.get("campaign")), ("record.note", i_note, rec.get("note")),
                          ("position.x", i_x, pos.get("x")), ("position.y", i_y, pos.get("y")),
                          ("position.inclination", i_inc, pos.get("inclination")),
                          ("position.azimuth", i_azi, pos.get("azimuth")),
                          ("reference.column", i_ref, ref.get("column")),
                          ("heights_by.column", i_hb, hb.get("column")),
                          ("reference.label_column", i_refl, ref.get("label_column"))):
        if said and i is None:
            missing_columns.append({"what": name, "column": said})
    for k, i in keep:
        if i is None:
            missing_columns.append({"what": "record.keep", "column": k})
    for c in cats:
        for role in c["missing"]:
            missing_columns.append({"what": f"{c['key']}.{role}", "column": c["refs"].get(role)})
    cf = spec.get("category_from") or None
    cf_cat = None
    if cf:
        i_cf = cols.index(cf.get("column"))
        if i_cf is None:
            missing_columns.append({"what": "category_from.column", "column": cf.get("column")})
        g = (spec.get("groups") or {}).get(cf.get("group")) or {}
        cf_cat = {"i": i_cf, "columns": {}, "refs": {}}
        for role in ROLES:
            if g.get(role):
                j = cols.index(str(g[role]))
                cf_cat["refs"][role] = g[role]
                if j is None:
                    missing_columns.append({"what": f"category_from.{role}", "column": g[role]})
                else:
                    cf_cat["columns"][role] = j
    vocab = code_table(spec.get("vocabulary"), base_dir=base_dir)
    codes = vocab.get("codes") or {}
    unknown: Dict[str, int] = {}

    def code(raw):
        t = _text(raw)
        if t is None or is_absent(t, absent):
            return None, None, None
        hit = codes.get(_code_key(t))
        if hit is None:
            if vocab["status"] == "read":
                unknown[t] = unknown.get(t, 0) + 1
            return t, None, None
        return t, hit["concept"], hit.get("relation")
    rows = src["rows"] if limit is None else src["rows"][:limit]
    geo_pos = src.get("positions") or {}
    given = {str(k): v for k, v in (positions or {}).items()}
    records, skipped_rows, skipped_readings = [], [], []
    inverted: List[Dict[str, Any]] = []
    absent_count = 0
    seen: Dict[str, int] = {}
    keys_seen: List[str] = [c["key"] for c in cats]
    for r_i, row in enumerate(rows):
        excel_row = src.get("first_row", 2) + r_i
        rid = _text(_cell(row, i_id))
        if rid is None:
            if any(v not in (None, "") for v in row):
                skipped_rows.append({"row": excel_row, "id": None, "why": "no id"})
            continue
        n = seen.get(rid, 0)
        seen[rid] = n + 1
        key_id = _slug(rid) + (f"~{n + 1}" if n else "")
        name = _text(_cell(row, i_name)) or rid
        # position: two columns, the point of the layer, or given by the caller
        xy = None
        if i_x is not None and i_y is not None:
            px, py = parse_value(_cell(row, i_x), ()), parse_value(_cell(row, i_y), ())
            if px["value"] is not None and py["value"] is not None:
                xy = [px["value"], py["value"]]
        elif use_geom and r_i in geo_pos:
            xy = list(geo_pos[r_i])
        if given:
            g = given.get(rid) or given.get(str(r_i)) or given.get(key_id)
            if g is not None:
                xy = [float(g[0]), float(g[1])]
        refv = None
        if i_ref is not None:
            p = parse_value(_cell(row, i_ref), absent)
            refv = p["value"]
        elif ref.get("value") is not None:
            refv = float(ref["value"])
        ref_label = _text(_cell(row, i_refl)) if i_refl is not None else _lab(ref.get("label"), lang)
        doc_val = _text(_cell(row, i_doc)) if i_doc is not None else None
        mode = heights
        if i_hb is not None:
            mode = hb_values.get(str(_text(_cell(row, i_hb)) or "").casefold(), heights)
        rec_out = {"row": excel_row, "index": r_i, "id": rid, "key": key_id, "name": name,
                   "document": doc_val, "position": xy,
                   "campaign": _text(_cell(row, i_camp)), "source": _text(_cell(row, i_src)),
                   "note": _text(_cell(row, i_note)),
                   "keep": {k: _cell(row, i) for k, i in keep if i is not None},
                   "reference": ({"label": ref_label, "height": refv} if (ref_label or refv is not None) else None),
                   "collar": refv if ref.get("collar") else None,
                   "inclination": parse_value(_cell(row, i_inc), absent)["value"] if i_inc is not None else None,
                   "azimuth": parse_value(_cell(row, i_azi), absent)["value"] if i_azi is not None else None,
                   "readings": []}
        todo = []
        for c in cats:
            todo.append((c["key"], c, c["columns"]))
        if cf_cat is not None:
            kv = _text(_cell(row, cf_cat["i"])) if cf_cat["i"] is not None else None
            k = kv if kv is not None else str(cf.get("empty") or "—")
            if k not in keys_seen:
                keys_seen.append(k)
            lbls = (cf.get("labels") or {}).get(k)
            todo.append((k, {"key": k, "label": lbls, "constants": {}, "natural": False, "present": False,
                             "concept": (cf.get("concepts") or {}).get(k)},
                         cf_cat["columns"]))
        for key, c, colsx in todo:
            const = c.get("constants") or {}
            pmax = parse_value(const["max"], absent) if "max" in const else parse_value(_cell(row, colsx.get("max")), absent)
            pmin = parse_value(const["min"], absent) if "min" in const else parse_value(_cell(row, colsx.get("min")), absent)
            probs = [p["problem"] for p in (pmax, pmin) if p["problem"]]
            if probs:
                skipped_readings.append({"row": excel_row, "id": rid, "key": key, "why": "; ".join(probs)})
                continue
            hi, lo = pmax["value"], pmin["value"]
            if pmax["qualifier"] == "range" and lo is None:
                lo = pmax["low"]
            if hi is None and lo is None:
                if pmax["absent"] and pmin["absent"]:
                    absent_count += 1
                continue
            if mode != "absolute":
                if refv is None:
                    skipped_readings.append({"row": excel_row, "id": rid, "key": key,
                                             "why": f"heights «{mode}» without a reference height"})
                    continue
                sgn = -1.0 if mode == "depth" else 1.0
                if mode == "depth" and rec_out.get("inclination"):
                    # MICRO-PT18: a depth is ALONG THE AXIS of an inclined sounding
                    import math  # noqa: PLC0415
                    sgn *= math.cos(math.radians(float(rec_out["inclination"])))
                hi = None if hi is None else refv + sgn * hi
                lo = None if lo is None else refv + sgn * lo
            if hi is not None and lo is not None and lo > hi:
                # the bottom above the top, as the table writes it: KEPT
                # (never corrected — the codes belong to their side) and said
                inverted.append({"row": excel_row, "id": rid, "key": key, "max": hi, "min": lo})
            tmx, cmx, rmx = code(const.get("type_max") if "type_max" in const else _cell(row, colsx.get("type_max")))
            tmn, cmn, rmn = code(const.get("type_min") if "type_min" in const else _cell(row, colsx.get("type_min")))
            text = _text(_cell(row, colsx.get("text"))) if colsx.get("text") is not None else None
            rest = " ".join(x for x in (pmax.get("rest"), pmin.get("rest")) if x) or None
            rec_out["readings"].append({
                "key": key, "label": _lab(c.get("label"), lang), "max": hi, "min": lo,
                "depth_max": pmax["value"] if mode == "depth" else None,
                "depth_min": pmin["value"] if mode == "depth" else None, "mode": mode,
                "type_max": tmx, "type_min": tmn, "concept_max": cmx, "concept_min": cmn,
                "relation_max": rmx, "relation_min": rmn,
                "qualifier_max": pmax["qualifier"], "qualifier_min": pmin["qualifier"],
                "text": text or rest, "natural": bool(c.get("natural")), "present": bool(c.get("present")),
                "category_concept": c.get("concept")})
        if not rec_out["readings"]:
            skipped_rows.append({"row": excel_row, "id": rid, "why": "no reading (every height absent or unreadable)",
                                 "code": "no_reading"})
        records.append(rec_out)
    etab = epoch_table(spec, keys_seen, graph, epochs)
    return {"records": records, "skipped_rows": skipped_rows, "skipped_readings": skipped_readings,
            "absent": absent_count, "inverted": inverted, "categories": [{"key": c["key"], "label": _lab(c.get("label"), lang),
                                                    "group": c.get("group"),
                                                    "columns": {r: cols.label(i) for r, i in c["columns"].items()},
                                                    "missing": c["missing"]} for c in cats],
            "category_from": ({"column": cf.get("column"), "group": cf.get("group"),
                               "keys": [k for k in keys_seen if k not in {c['key'] for c in cats}]} if cf else None),
            "epochs": etab, "vocabulary": {k: v for k, v in vocab.items() if k != "codes"},
            "unknown_codes": unknown, "missing_columns": missing_columns,
            "heights": heights, "rows_read": len(rows), "table": src.get("table"),
            "note": src.get("note")}


def preview(mapping: Mapping[str, Any], path: str, *, graph: Any = None, rows: int = 5,
            epochs: Optional[Mapping[str, Any]] = None, positions: Optional[Mapping[Any, Sequence[float]]] = None,
            lang: str = "it", base_dir: Optional[str] = None) -> Dict[str, Any]:
    """The first ``rows`` rows → the nodes that WILL be born (nothing is
    written): the plan of those rows, and ``nodes`` {documents, extractors,
    units, regions, campaigns} counted on them."""
    src = read_source(path, mapping.get("source_settings") or mapping.get("table_settings"))
    p = plan(mapping, src, graph=graph, epochs=epochs, positions=positions, limit=rows, lang=lang,
             base_dir=base_dir)
    prefix = (mapping.get(KIND) or {}).get("prefix") or DEFAULT_PREFIX
    nodes = []
    for r in p["records"]:
        did = _doc_id(prefix, r)
        for rd in r["readings"]:
            xid = f"{prefix}.{r['key']}.{_slug(rd['key'])}"
            nodes.append({"row": r["row"], "document": did, "extractor": f"{xid}.x", "unit": xid,
                          # MICRO-PT18: no region is born, the place is derived
                          "region": None, "placed": bool(r["position"]),
                          "max": rd["max"], "min": rd["min"], "type_max": rd["type_max"], "key": rd["key"]})
    p["nodes"] = {"documents": len({n["document"] for n in nodes}), "extractors": len(nodes),
                  "units": len(nodes), "regions": 0, "placed": sum(1 for n in nodes if n["placed"]),
                  "campaigns": len({r["campaign"] for r in p["records"] if r["campaign"]})}
    p["born"] = nodes
    p["source"] = {"format": src["format"], "header": src["header"], "letters": src["letters"],
                   "sheets": src["sheets"], "rows": len(src["rows"]), "header_row": src.get("header_row"),
                   "geometry": src.get("geometry")}
    return p


def _doc_id(prefix: str, r: Mapping[str, Any]) -> str:
    if r.get("document"):
        return f"{prefix}.doc.{_slug(r['document'])}"
    return f"{prefix}.{r['key']}"


# ── the import ───────────────────────────────────────────────────────────────

def run(graph: Any, mapping: Mapping[str, Any], path: str, *, epochs: Optional[Mapping[str, Any]] = None,
        crs: Optional[str] = None, positions: Optional[Mapping[Any, Sequence[float]]] = None,
        stratigraphy: Optional[bool] = None, lang: str = "it", base_dir: Optional[str] = None,
        mapping_name: Optional[str] = None) -> Dict[str, Any]:
    """Import a table of spot heights into ``graph`` through ``mapping``;
    ``epochs`` changes the mapping's table category → epoch (what the person
    confirmed at import), ``crs`` declares the positions' CRS when the
    mapping does not. Ids are stable (``<prefix>.<record>…``): importing again
    updates. Returns the REPORT: ``{ok, rows, records, extractors, placed,
    not_placed, units, documents, campaigns, absent, skipped_rows,
    skipped_readings, without_time, unknown_codes, categories, epochs,
    vocabulary, missing_columns, warnings, ids}``."""
    from ..nodes.annotation_region_node import AnnotationRegionNode  # noqa: PLC0415
    from ..nodes.document_node import DocumentNode  # noqa: PLC0415
    from ..nodes.extractor_node import ExtractorNode  # noqa: PLC0415
    from ..nodes.property_node import PropertyNode  # noqa: PLC0415
    from ..nodes.stratigraphic_node import DocumentaryStratigraphicUnit  # noqa: PLC0415
    from .. import readings as R  # noqa: PLC0415
    verdict = validate(mapping)
    if not verdict["ok"]:
        raise SpotMappingError("; ".join(verdict["errors"]))
    spec = mapping.get(KIND) or {}
    prefix = spec.get("prefix") or DEFAULT_PREFIX
    src = read_source(path, mapping.get("source_settings") or mapping.get("table_settings"))
    p = plan(mapping, src, graph=graph, epochs=epochs, positions=positions, lang=lang, base_dir=base_dir)
    crs = crs or spec.get("crs")
    if any(r["position"] for r in p["records"]) and not crs:
        raise SpotMappingError("declare the CRS of the positions (EPSG:<n>): a spot height is a place in the world")
    for e in p["epochs"]:
        if e["epoch"] is not None and graph.find_node_by_id(e["epoch"]) is None:
            raise KeyError(f"no epoch {e['epoch']!r} in this graph (category {e['key']})")
    ep_of = {e["key"]: e["epoch"] for e in p["epochs"]}
    vocab = p["vocabulary"]
    table = src.get("table")
    per_record_doc = not (spec.get("record") or {}).get("document")
    if stratigraphy is None:
        stratigraphy = per_record_doc
    warnings: List[str] = list(verdict["warnings"])
    if src.get("note"):
        warnings.append(src["note"])
    for e in p["epochs"]:
        if e["unresolved"]:
            warnings.append(f"category {e['key']!r}: the epoch {e['said']!r} is not in this graph — "
                            f"its extractors have no time reference")
    if vocab.get("status") == "not_found":
        warnings.append(f"the vocabulary {vocab.get('scheme')} {vocab.get('version') or ''} is not installed: "
                        f"the type codes are kept as written, not interpreted")

    def node(nid):
        return graph.find_node_by_id(nid)

    def add_edge(a, b, t):
        eid = f"{a}__{t}__{b}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, a, b, t)

    docs, exts, units, regions = [], [], [], []
    placed = not_placed = 0
    by_campaign: Dict[str, Dict[str, Any]] = {}
    without_time: Dict[str, int] = {}
    for r in p["records"]:
        if not r["readings"]:
            continue
        did = _doc_id(prefix, r)
        dn = node(did)
        if per_record_doc:
            # MICRO-PT18: data keeps only WHICH row of WHICH table the document
            # is; the collar, the axis and the kept fields are its properties
            ddata: Dict[str, Any] = {BOREHOLE_KEY: {"table": table, "row": r["row"]}}
            dname, ddesc = r["name"], f"{r['name']}: the record of the table {table}, read as a document"
        else:
            ddata, dname = {}, r["document"]
            ddesc = f"{r['document']}: the document the rows of {table} cite"
        if dn is None:
            graph.add_node(DocumentNode(did, dname, description=ddesc, data=ddata))
        else:
            dn.data.update(ddata)
            for k in (COLLAR_KEY,):
                dn.data.pop(k, None)
            if isinstance(dn.data.get(BOREHOLE_KEY), dict):
                dn.data[BOREHOLE_KEY].pop("fields", None)
        head_here = per_record_doc and r["position"] is not None
        if head_here:
            R.set_head(graph, did, position=[r["position"][0], r["position"][1], r["collar"]], crs=crs,
                       inclination=r.get("inclination"), azimuth=r.get("azimuth"),
                       fields=dict(r["keep"]) or None)
        elif per_record_doc and r["keep"]:
            R.set_head(graph, did, fields=dict(r["keep"]))
        if did not in docs:
            docs.append(did)
        if r["campaign"]:
            ck = " ".join(r["campaign"].lower().split())
            b = by_campaign.setdefault(ck, {"name": r["campaign"], "forms": [], "members": []})
            if r["campaign"] not in b["forms"]:
                b["forms"].append(r["campaign"])
            if all(m[0] != did for m in b["members"]):
                b["members"].append((did, dname, r["row"]))
        for rd in r["readings"]:
            ck = _slug(rd["key"])
            base = f"{prefix}.{r['key']}.{ck}"
            xid, uid, rgid = f"{base}.x", base, f"{base}.r"
            # MICRO-PT18: on the extractor only the act (the row read, by which
            # mapping; the passage read as its description); what it states
            # about what it read are properties whose provenance it is
            rec_act = {"table": table, "row": r["row"], "id": r["id"],
                       **({"fields": dict(r["keep"])} if (r["keep"] and not per_record_doc) else {}),
                       **({"mapping": mapping_name or mapping.get("name")} if (mapping_name or mapping.get("name")) else {}),
                       **({"source": r["source"]} if r["source"] else {})}
            ext = node(xid)
            shown = f"{rd['key']} ({rd['label']})" if rd["label"] else rd["key"]
            desc = rd["text"] or r["note"] or "A spot height read from the table"
            if ext is None:
                graph.add_node(ExtractorNode(xid, f"{r['name']} · {shown}", description=desc,
                                             data={"record": rec_act}))
            else:
                ext.data["record"] = rec_act
                for k in (SPOT_KEY, "refers_to"):
                    ext.data.pop(k, None)
                if rd["text"]:
                    ext.description = rd["text"]
            R.write_spot(graph, xid, type_max=rd["type_max"], type_min=rd["type_min"], category=rd["key"],
                         label=rd["label"], natural=bool(rd["natural"]), present=bool(rd["present"]),
                         category_concept=rd.get("category_concept"),
                         concept_max=rd["concept_max"], concept_min=rd["concept_min"],
                         vocabulary=({"scheme": vocab.get("scheme"), "version": vocab.get("version")}
                                     if vocab.get("status") == "read" else None),
                         depth_top=rd["depth_max"] if rd["mode"] == "depth" else None,
                         depth_bottom=rd["depth_min"] if rd["mode"] == "depth" else None,
                         # a reading on a shared document states its own place
                         position=(r["position"] if (r["position"] and not head_here) else None), crs=crs)
            if r["position"]:
                # the place in the world is DERIVED (readings.reading_position):
                # no region is written; an earlier import's region goes
                old = node(rgid)
                if old is not None:
                    graph.remove_node(rgid)
                placed += 1
            else:
                not_placed += 1
            add_edge(xid, did, "extracted_from")
            exts.append(xid)
            if node(uid) is None:
                graph.add_node(DocumentaryStratigraphicUnit(uid, f"{r['name']} {rd['key']}"))
            units.append(uid)
            # MICRO-PT21: a depth along the core is not a height read — the
            # place combiner (head + axis + reading) writes the unit's heights
            computed = head_here and rd["mode"] == "depth"
            if computed:
                R.declare_place(graph, xid, uid, heights={
                    q: (None if v is None else round(float(v), 3))
                    for q, v in zip(HEIGHT_QUALIA, (rd["max"], rd["min"]))})
            for qual, val in zip(HEIGHT_QUALIA, (rd["max"], rd["min"])):
                if val is None:
                    continue
                pid = f"{uid}.{qual}"
                pn = node(pid)
                v3 = round(float(val), 3)
                if pn is None:
                    graph.add_node(PropertyNode(pid, qual, value=v3, property_type=qual,
                                                data={"property_type": qual, "value": v3}))
                else:
                    pn.value = v3
                    pn.data["value"] = v3
                q_side = rd["qualifier_max" if qual == HEIGHT_QUALIA[0] else "qualifier_min"]
                if q_side:
                    node(pid).data["qualifier"] = q_side   # «<=21,40»: a bound of the height, kept as such
                else:
                    node(pid).data.pop("qualifier", None)
                if r["reference"] and r["collar"] is None:
                    # the datum the height was read from (not the collar: that is
                    # the document's georeference)
                    node(pid).data["reference"] = dict(r["reference"])
                if not computed:
                    add_edge(pid, xid, "has_data_provenance")
                    if graph.find_node_by_id(R.place_id(xid)) is not None:
                        # an earlier import from depths: the height is read now
                        stale = f"{pid}__has_data_provenance__{R.place_id(xid)}"
                        if graph.find_edge_by_id(stale) is not None:
                            graph.remove_edge(stale)
            # the second shore: the unit has the properties of scope «unit»
            # the reading states (MICRO-PT21: never the type, the depth, the time)
            R.link_reading(graph, xid, uid)
            if head_here and not computed:
                # MICRO-PT21: the «where» of the unit, written by its place combiner
                R.declare_place(graph, xid, uid)
            eid = ep_of.get(rd["key"])
            if eid:
                add_edge(uid, eid, "has_first_epoch")
                _refers_in_bulk(graph, xid, eid)
            else:
                without_time[rd["key"]] = without_time.get(rd["key"], 0) + 1
    strat = None
    camps = None
    if stratigraphy and docs:
        from ..paleosurface import core_stratigraphy  # noqa: PLC0415 — the graph's deduction (grammar)
        strat = core_stratigraphy(graph, sorted(set(docs)))
    if by_campaign:
        from ..paleosurface import write_campaigns  # noqa: PLC0415 — the DTC acquisition (grammar)
        camps = write_campaigns(graph, by_campaign, table=table, field=(spec.get("record") or {}).get("campaign"),
                                prefix=prefix)
    counts: Dict[str, int] = {}
    for r in p["records"]:
        for rd in r["readings"]:
            counts[rd["key"]] = counts.get(rd["key"], 0) + 1
    return {
        "ok": True, "table": table, "rows": p["rows_read"],
        "records": sum(1 for r in p["records"] if r["readings"]),
        "extractors": len(exts), "placed": placed, "not_placed": not_placed,
        "units": len(set(units)), "documents": len(docs), "regions": len(regions),
        "campaigns": camps or [], "absent": p["absent"],
        "skipped_rows": p["skipped_rows"], "skipped_readings": p["skipped_readings"],
        "inverted": p["inverted"],
        "without_time": without_time, "unknown_codes": p["unknown_codes"],
        "categories": [{"key": e["key"], "epoch": e["epoch"], "said": e["said"], "source": e["source"],
                        "count": counts.get(e["key"], 0), "without_time": e["epoch"] is None}
                       for e in p["epochs"]],
        "vocabulary": vocab, "missing_columns": p["missing_columns"],
        "stratigraphy": ({k: strat.get(k) for k in ("pairs", "overlapping", "boreholes")} | {"edges": len(strat.get("edges") or []), "anomalies": len(strat.get("anomalies") or [])}) if strat else None,
        "warnings": warnings, "crs": crs,
        "ids": {"documents": docs, "extractors": exts, "units": sorted(set(units)), "regions": regions},
    }


def _refers_in_bulk(graph: Any, extractor_id: str, epoch_id: str) -> None:
    """The epoch of the category as the time the reading refers to (set_by
    «import»); what a person wrote by hand is kept, an import's follows the
    mapping (MICRO-PT14). A property the reading states (MICRO-PT18)."""
    from ..extractors_space import set_refers_to  # noqa: PLC0415
    from ..extractors_space import _refers_raw, _index  # noqa: PLC0415
    n = graph.find_node_by_id(extractor_id)
    cur = _refers_raw(_index(graph), n) if n is not None else None
    if isinstance(cur, dict) and cur and cur.get("set_by") != "import":
        return
    set_refers_to(graph, [extractor_id], from_epoch=epoch_id, to_epoch=epoch_id, set_by="import")


def report_text(report: Mapping[str, Any], lang: str = "it") -> List[str]:
    """The report in words, a line each (EN or IT)."""
    it = lang == "it"
    L = []
    L.append((f"Righe lette: {report['rows']} · record con almeno una lettura: {report['records']}" if it else
              f"Rows read: {report['rows']} · records with at least one reading: {report['records']}"))
    L.append((f"Estrattori: {report['extractors']} (collocati {report['placed']}, senza posizione {report['not_placed']}) · USD {report['units']} · documenti {report['documents']}" if it else
              f"Extractors: {report['extractors']} (placed {report['placed']}, without a position {report['not_placed']}) · USD {report['units']} · documents {report['documents']}"))
    if report.get("campaigns"):
        L.append(("Campagne: " if it else "Campaigns: ") + ", ".join(f"{c['name']} ({c['count']})" for c in report["campaigns"]))
    L.append((f"Valori assenti (sentinella): {report['absent']}" if it else f"Absent values (sentinel): {report['absent']}"))
    for s in report.get("skipped_rows") or []:
        why = ("nessuna lettura (ogni quota assente o illeggibile)" if it and s.get("code") == "no_reading" else s["why"])
        L.append((f"Scartata la riga {s['row']} ({s.get('id') or '—'}): {why}" if it else
                  f"Row {s['row']} ({s.get('id') or '—'}) skipped: {s['why']}"))
    for s in report.get("skipped_readings") or []:
        L.append((f"Scartata la lettura {s['key']} della riga {s['row']} ({s['id']}): {s['why']}" if it else
                  f"Reading {s['key']} of row {s['row']} ({s['id']}) skipped: {s['why']}"))
    for s in report.get("inverted") or []:
        L.append((f"Da verificare: {s['id']} {s['key']} (riga {s['row']}) ha la minima {s['min']} sopra la massima {s['max']}; tenuta com'è scritta" if it else
                  f"To verify: {s['id']} {s['key']} (row {s['row']}) has its bottom {s['min']} above its top {s['max']}; kept as written"))
    for k, n in sorted((report.get("without_time") or {}).items()):
        L.append((f"Categoria {k}: {n} estrattori senza riferimento temporale (nessuna epoca)" if it else
                  f"Category {k}: {n} extractors without a time reference (no epoch)"))
    for c, n in sorted((report.get("unknown_codes") or {}).items()):
        L.append((f"Codice {c!r} non nel vocabolario: {n} volte, conservato com'è" if it else
                  f"Code {c!r} not in the vocabulary: {n} times, kept as written"))
    return L
