"""Reading a damaged em.json: bytes → text → JSON, saving what can be read.

Nothing here adds a value. A cut file keeps every COMPLETE record before the
cut; the record the cut fell in, and everything after it, goes to the remnants
as the characters it was. Only the «spine» of the document — the document
itself, its header, the graphs, a graph, its lists of nodes, edges and links,
its layout — is closed where the file stops; a node, an edge, a header value
is either whole or not there.
"""

from __future__ import annotations

import codecs
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Set, Tuple

from .model import (DOES_NOT_OPEN, OPENS_WITH_LOSSES, TO_REVIEW, Action,
                    Finding, Loss, Remnant, Where)
from .codes import CODES

Path = Tuple[Any, ...]


def choice_for(choices: Mapping[str, str], code: str, key: str) -> Optional[str]:
    """The caller's choice for one fault: by its key, else by its code."""
    if not choices:
        return None
    got = choices.get(key)
    if got is None:
        got = choices.get(code)
    return None if got is None else str(got)


def finding(code: str, message: str, where: Where = Where(), *, key: str = "",
            choices: Tuple[str, ...] = (), cure: Optional[str] = None,
            severity: Optional[str] = None) -> Finding:
    row = CODES[code]
    if cure is None and row.safe_cure and not row.safe_cure.startswith("none"):
        cure = row.safe_cure
    return Finding(code=code, severity=severity or row.severity, message=message,
                   where=where, cure=cure, choices=tuple(choices),
                   key=key or code)


# ── positions ────────────────────────────────────────────────────────────────

def line_col(text: Any, pos: int) -> Tuple[int, int]:
    """1-based line and column of ``pos`` in ``text`` (str or bytes)."""
    nl = "\n" if isinstance(text, str) else b"\n"
    line = text.count(nl, 0, pos) + 1
    col = pos - (text.rfind(nl, 0, pos) + 1) + 1
    return line, col


def at(text: Any, pos: int, **kw) -> Where:
    line, col = line_col(text, pos)
    return Where(offset=pos, line=line, column=col, **kw)


# ── the spine ────────────────────────────────────────────────────────────────

_SECTION_LISTS = {"nodes", "edges", "links", "layout"}


def is_spine(path: Path) -> bool:
    """May a container at ``path`` be kept PARTIALLY when the file stops
    inside it? Yes for the document's spine (collections of independent
    records); no for a record (a node, an edge, a header value…)."""
    n = len(path)
    if n == 0:
        return True
    head = path[0]
    if n == 1:
        return head in ("header", "graphs", "graph", "layout", "vocabularies")
    if head == "layout":
        return n == 2
    if head == "graphs":
        sec = 2
    elif head == "graph":
        sec = 1
    else:
        return False
    if n == sec:
        return True
    if n == sec + 1:
        return path[sec] in _SECTION_LISTS
    if n == sec + 2:
        return path[sec] == "layout"
    return False


# ── the reading ──────────────────────────────────────────────────────────────

@dataclass
class Reading:
    raw: Optional[bytes] = None
    text: Optional[str] = None
    doc: Any = None
    findings: List[Finding] = field(default_factory=list)
    actions: List[Action] = field(default_factory=list)
    lost: List[Loss] = field(default_factory=list)
    remnants: List[Remnant] = field(default_factory=list)
    #: losses/remnants that exist only if the document is rewritten
    deferred_lost: List[Loss] = field(default_factory=list)
    deferred_remnants: List[Remnant] = field(default_factory=list)
    #: containers closed where the file stopped
    truncated: Set[Path] = field(default_factory=set)
    #: nothing of the document could be read (a reference may take its place)
    nothing_read: bool = False
    #: a cure needs a choice the caller did not give: no document
    blocked: bool = False
    #: the bytes must be rewritten even if the document is otherwise sound
    changed: bool = False
    #: style of the original text, to write the repaired one alike
    indent: Optional[int] = 2
    ensure_ascii: bool = False
    final_newline: bool = True


_ONEDRIVE = re.compile(
    r"^(?P<base>.+?)-(?P<machine>(?:DESKTOP|LAPTOP|WIN|PC)-[A-Z0-9]{4,}"
    r"|[A-Za-z0-9-]*(?:MacBook|iMac|Mac-mini|Mac-Studio|Mac-Pro)[A-Za-z0-9-]*)"
    r"(?:-\d+)?$")


def onedrive_copy_of(name: str) -> Optional[str]:
    """The name of the file a OneDrive conflict copy was made of, or None."""
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    for ext in (".em.json", ".emj", ".json"):
        if base.lower().endswith(ext):
            stem, suffix = base[: -len(ext)], base[-len(ext):]
            break
    else:
        return None
    m = _ONEDRIVE.match(stem)
    return f"{m.group('base')}{suffix}" if m else None


def read(source: Any, *, name: Optional[str] = None,
         choices: Optional[Mapping[str, str]] = None) -> Reading:
    """Read ``source`` (bytes, text or an already-parsed dict) as far as it
    can be read. Never raises for a damaged input."""
    choices = choices or {}
    r = Reading()
    if name:
        other = onedrive_copy_of(name)
        if other:
            r.findings.append(finding(
                "file.onedrive_conflict_copy",
                f"The name of this file looks like a copy OneDrive makes when two "
                f"computers save the same file at once; the other copy is probably "
                f"«{other}». Compare the two before working on either.",
                Where(path=(name,))))
    if isinstance(source, (bytes, bytearray, memoryview)):
        r.raw = bytes(source)
        text = _bytes_to_text(r, r.raw, choices)
        if text is None:
            return r
    elif isinstance(source, str):
        r.raw = None
        text = source
        if text.startswith("\ufeff"):
            r.findings.append(finding("file.bom",
                "The text starts with a byte-order mark, which JSON does not allow.",
                Where(offset=0, line=1, column=1)))
            r.actions.append(Action("file.bom", "Removed the byte-order mark.",
                                    Where(offset=0, line=1, column=1)))
            text = text[1:]
            r.changed = True
        if not text.strip(" \t\r\n"):
            r.findings.append(finding("file.empty", "The file is empty: there is nothing to read."))
            r.nothing_read = True
            return r
    elif isinstance(source, (dict, list)):
        r.doc = source
        _check_root(r)
        _scan_constants_in_dict(r, choices)
        return r
    else:
        r.findings.append(finding("file.not_a_document",
            f"This is not an em.json: got a {type(source).__name__}."))
        r.nothing_read = True
        return r
    r.text = text
    _style(r, text)
    text = _conflicts(r, text, choices)
    if text is None:
        return r
    r.text = text
    _parse(r, text, choices)
    if r.doc is not None:
        _check_root(r)
    return r


def _style(r: Reading, text: str) -> None:
    m = re.match(r"\{\r?\n([ \t]*)\S", text)
    if m:
        r.indent = len(m.group(1).expandtabs(1)) or None
    elif text.lstrip().startswith("{"):
        r.indent = None
    r.ensure_ascii = all(ord(c) < 128 for c in text[:200000]) and "\\u" in text
    r.final_newline = text.endswith("\n")


def _check_root(r: Reading) -> None:
    if not isinstance(r.doc, dict):
        r.findings.append(finding("file.not_a_document",
            f"The file is valid JSON but holds a {type(r.doc).__name__}, not an "
            f"em.json document; it is kept in the remnants."))
        r.remnants.append(Remnant("file.not_a_document",
                                  "the whole file, not an em.json document",
                                  value=r.doc))
        r.lost.append(Loss("file.not_a_document", "the whole file"))
        r.doc = None
        r.nothing_read = True


# ── bytes → text ─────────────────────────────────────────────────────────────

def _bytes_to_text(r: Reading, data: bytes, choices) -> Optional[str]:
    if not data.strip(b" \t\r\n"):
        r.findings.append(finding("file.empty", "The file is empty: there is nothing to read."))
        r.nothing_read = True
        return None
    if not data.strip(b" \t\r\n\x00"):
        r.findings.append(finding("file.zeros",
            f"The file holds only zero bytes ({len(data)} of them): the computer "
            f"reserved the space but the content was never written."))
        r.nothing_read = True
        return None
    if data.startswith(b"PK\x03\x04"):
        data = _unzip(r, data, choices)
        if data is None:
            return None
        return _bytes_to_text(r, data, choices)
    wide = data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE,
                            codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) or (
        len(data) >= 4 and (data[1] == 0) != (data[0] == 0))
    body = data if wide else data.rstrip(b" \t\r\n\x00")
    if b"\x00" in data[len(body):]:
        zeros = data.count(b"\x00", len(body))
        r.findings.append(finding("file.zero_tail",
            f"The file ends with {zeros} zero bytes after byte {len(body)}: the "
            f"saving stopped before the content was written.", at(data, len(body))))
        r.actions.append(Action("file.zero_tail",
            f"Dropped the {zeros} zero bytes at the end.", at(data, len(body))))
        r.changed = True
        data = body
    enc = None
    if data.startswith(codecs.BOM_UTF8):
        data, enc = data[3:], "UTF-8 with a byte-order mark"
        text = None
    elif data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        enc = "UTF-32"
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        enc = "UTF-16"
    elif len(data) >= 4 and data[0] != 0 and data[1] == 0 and data[3] == 0:
        enc = "UTF-16-LE"
    elif len(data) >= 4 and data[0] == 0 and data[1] != 0 and data[2] == 0:
        enc = "UTF-16-BE"
    if enc and enc != "UTF-8 with a byte-order mark":
        try:
            text = data.decode({"UTF-32": "utf-32", "UTF-16": "utf-16"}.get(enc, enc.lower()))
        except UnicodeDecodeError:
            text = data.decode({"UTF-32": "utf-32", "UTF-16": "utf-16"}.get(enc, enc.lower()),
                               errors="replace")
        r.findings.append(finding("file.bom",
            f"The file is written in {enc}; em.json is UTF-8.", Where(offset=0, line=1, column=1)))
        r.actions.append(Action("file.bom", f"Read it as {enc}; written back as UTF-8.",
                                Where(offset=0, line=1, column=1)))
        r.changed = True
        return text.lstrip("\ufeff")
    if enc:
        r.findings.append(finding("file.bom",
            "The file starts with a byte-order mark, which JSON does not allow.",
            Where(offset=0, line=1, column=1)))
        r.actions.append(Action("file.bom", "Removed the byte-order mark.",
                                Where(offset=0, line=1, column=1)))
        r.changed = True
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    return _decode_mixed(r, data, choices)


def _unzip(r: Reading, data: bytes, choices) -> Optional[bytes]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        names = [i.filename for i in zf.infolist() if not i.is_dir()]
    except Exception as exc:  # noqa: BLE001 — a broken archive is a finding
        r.findings.append(finding("file.zip",
            f"The file is a zip archive, and the archive itself is damaged ({exc}).",
            Where(offset=0, line=1, column=1), cure="none"))
        r.nothing_read = True
        return None
    jsons = [n for n in names if n.lower().endswith((".json", ".emj"))]
    key = "file.zip"
    picked = choice_for(choices, "file.zip", key)
    member = None
    if picked and picked.startswith("member:") and picked[7:] in names:
        member = picked[7:]
    elif len(jsons) == 1:
        member = jsons[0]
    r.findings.append(finding("file.zip",
        f"The file is a zip archive, not JSON; it holds {len(names)} file(s)"
        + (f", one of them JSON («{jsons[0]}»)." if len(jsons) == 1 else
           f": {', '.join(names[:10])}."),
        Where(offset=0, line=1, column=1),
        choices=tuple(f"member:{n}" for n in (jsons or names)) if len(jsons) != 1 else ()))
    if member is None:
        r.blocked = True
        return None
    r.actions.append(Action("file.zip", f"Read «{member}» from the archive.",
                            choice=picked if picked else None))
    r.changed = True
    try:
        return zf.read(member)
    except Exception as exc:  # noqa: BLE001
        r.findings.append(finding("file.zip",
            f"«{member}» cannot be read from the archive ({exc}).", cure="none"))
        r.nothing_read = True
        return None


_SURROGATES = re.compile("[\udc80-\udcff]+")


def _decode_mixed(r: Reading, data: bytes, choices) -> str:
    text = data.decode("utf-8", errors="surrogateescape")
    runs = list(_SURROGATES.finditer(text))
    picked = choice_for(choices, "file.encoding", "file.encoding")
    first = runs[0].start() if runs else 0
    total = sum(len(m.group()) for m in runs)
    r.findings.append(finding("file.encoding",
        f"{total} byte(s) in {len(runs)} place(s) are not UTF-8 (the first at "
        f"line {line_col(text, first)[0]}): the file was probably written by a "
        f"program using another encoding.", at(text, first), choices=("cp1252",)))
    out: List[str] = []
    last = 0
    for m in runs:
        raw = bytes(ord(c) - 0xDC00 for c in m.group())
        where = at(text, m.start())
        out.append(text[last:m.start()])
        if picked == "cp1252":
            out.append(raw.decode("cp1252", errors="replace"))
        else:
            out.append("\ufffd" * len(raw))
            r.lost.append(Loss("file.encoding",
                f"{len(raw)} unreadable byte(s) {raw.hex(' ')}, written as U+FFFD", where))
            r.remnants.append(Remnant("file.encoding", "bytes that are not UTF-8",
                                      where, value={"bytes_hex": raw.hex()}))
        last = m.end()
    out.append(text[last:])
    r.actions.append(Action("file.encoding",
        ("Read the bytes that are not UTF-8 as Windows-1252." if picked == "cp1252"
         else "Each byte that is not UTF-8 became U+FFFD (listed as lost)."),
        at(text, first), choice=picked))
    r.changed = True
    return "".join(out)


# ── git conflict markers ─────────────────────────────────────────────────────

_HUNK = re.compile(
    r"^<<<<<<<[^\n]*\n(?P<ours>.*?)"
    r"(?:^\|\|\|\|\|\|\|[^\n]*\n(?P<base>.*?))?"
    r"^=======[ \t]*\r?\n(?P<theirs>.*?)"
    r"^>>>>>>>[^\n]*(?:\n|\Z)", re.S | re.M)
_MARK = re.compile(r"^(?:<<<<<<<|>>>>>>>|=======$)", re.M)


def _conflicts(r: Reading, text: str, choices) -> Optional[str]:
    if "<<<<<<<" not in text and ">>>>>>>" not in text:
        return text
    hunks = list(_HUNK.finditer(text))
    if not hunks:
        m = _MARK.search(text)
        if m is None:
            return text
        r.findings.append(finding("file.conflict_markers",
            "A git conflict marker is in the file, without its other half: the "
            "merge was edited by hand and left unfinished.", at(text, m.start()),
            cure="none"))
        return text
    out: List[str] = []
    last = 0
    missing = False
    for m in hunks:
        where = at(text, m.start())
        key = f"file.conflict_markers@line:{where.line}"
        r.findings.append(finding("file.conflict_markers",
            f"A git conflict starts at line {where.line}: two versions of the same "
            f"lines are both in the file. Choose «ours» (the first) or «theirs» "
            f"(the second).", where, key=key, choices=("ours", "theirs")))
        picked = choice_for(choices, "file.conflict_markers", key)
        out.append(text[last:m.start()])
        if picked in ("ours", "theirs"):
            out.append(m.group(picked))
            other = "theirs" if picked == "ours" else "ours"
            r.actions.append(Action("file.conflict_markers",
                f"Kept «{picked}» of the conflict at line {where.line}.", where, choice=picked))
            r.deferred_remnants.append(Remnant("file.conflict_markers",
                f"the «{other}» side of the conflict at line {where.line}", where,
                text=m.group(other)))
        else:
            missing = True
            out.append(m.group())
        last = m.end()
    out.append(text[last:])
    if missing:
        r.blocked = True
        return None
    r.changed = True
    return "".join(out)


# ── JSON ─────────────────────────────────────────────────────────────────────

class _Const(float):
    """A NaN / Infinity read from the file, remembering how it was spelt."""
    literal = "NaN"


class _DupDict(dict):
    """An object in which a key appeared more than once."""
    dups: Dict[str, List[Any]]


def _hooks(flags: Dict[str, bool]):
    def pairs(items):
        d = dict(items)
        if len(d) != len(items):
            flags["dup"] = True
            seen: Dict[str, List[Any]] = {}
            for k, v in items:
                seen.setdefault(k, []).append(v)
            dd = _DupDict(d)
            dd.dups = {k: vs for k, vs in seen.items() if len(vs) > 1}
            return dd
        return d

    def const(name):
        flags["const"] = True
        c = _Const(float(name))
        c.literal = name
        return c
    return pairs, const


def _loads(text: str, strict: bool, flags):
    pairs, const = _hooks(flags)
    return json.loads(text, strict=strict, object_pairs_hook=pairs, parse_constant=const)


def _parse(r: Reading, text: str, choices) -> None:
    flags: Dict[str, bool] = {}
    error = None
    control_at = None
    doc = None
    for strict in (True, False):
        try:
            doc = _loads(text, strict, flags)
            error = None
            break
        except json.JSONDecodeError as exc:
            error = exc
            if strict and exc.msg.startswith("Invalid control character"):
                control_at = exc.pos
                continue
            break
    if error is not None and error.msg.startswith("Extra data"):
        dec = json.JSONDecoder(strict=False, object_pairs_hook=_hooks(flags)[0],
                               parse_constant=_hooks(flags)[1])
        start = len(text) - len(text.lstrip())
        try:
            doc, end = dec.raw_decode(text, start)
            tail = text[end:]
            where = at(text, end + (len(tail) - len(tail.lstrip())))
            r.findings.append(finding("file.trailing_data",
                f"The document ends at line {where.line}, and {len(tail.strip())} more "
                f"character(s) follow it (perhaps a second save written after the "
                f"first). They are kept in the remnants.", where))
            r.actions.append(Action("file.trailing_data",
                "Kept the document; what follows it went to the remnants.", where))
            r.remnants.append(Remnant("file.trailing_data",
                "what follows the end of the document", where, text=tail))
            r.lost.append(Loss("file.trailing_data",
                f"{len(tail.strip())} character(s) after the end of the document", where))
            r.changed = True
            error = None
        except json.JSONDecodeError as exc:
            error = exc
    if error is not None:
        doc = _salvage(r, text, error, flags)
        if doc is None:
            r.nothing_read = True
            return
    if control_at is not None:
        where = at(text, control_at)
        r.findings.append(finding("file.control_characters",
            f"A text value holds a raw control character (a tab or a line break "
            f"typed inside the quotes) at line {where.line}; strict JSON readers "
            f"refuse it.", where))
        r.actions.append(Action("file.control_characters",
            "Read the raw control characters; they are written escaped.", where))
        r.changed = True
    r.doc = doc
    if flags.get("dup") or flags.get("const"):
        r.doc = _resolve(r, doc, (), choices)


_TOK = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"|[{}\[\],:]')
_ID_IN = re.compile(r'"id"\s*:\s*("(?:[^"\\]|\\.){0,400}")')


class _Frame:
    __slots__ = ("kind", "start", "path", "good", "key", "index", "want_key")

    def __init__(self, kind, start, path):
        self.kind = kind
        self.start = start
        self.path = path
        self.good = start + 1
        self.key = None
        self.index = 0
        self.want_key = kind == "{"


def _decode_key(raw: str) -> Any:
    try:
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        return raw


def _salvage(r: Reading, text: str, error: json.JSONDecodeError, flags) -> Any:
    stop = error.pos
    rest = text[stop:]
    truncated = (error.msg.startswith("Unterminated string")
                 or not rest.strip(" \t\r\n"))
    stack: List[_Frame] = []
    closed_root = False
    for m in _TOK.finditer(text, 0, stop):
        s = m.start()
        c = text[s]
        if c == '"':
            if stack:
                f = stack[-1]
                if f.want_key:
                    f.key = m.group()
                    f.want_key = False
                else:
                    f.good = m.end()
        elif c == "{" or c == "[":
            if stack:
                p = stack[-1]
                seg = _decode_key(p.key) if p.kind == "{" else p.index
                path = p.path + (seg,)
            else:
                path = ()
            stack.append(_Frame(c, s, path))
        elif c == "}" or c == "]":
            if stack:
                stack.pop()
            if stack:
                stack[-1].good = m.end()
            else:
                closed_root = True
                break
        elif c == ",":
            if stack:
                f = stack[-1]
                f.good = s
                if f.kind == "{":
                    f.want_key = True
                else:
                    f.index += 1
    code = "file.truncated" if truncated else "file.syntax_error"
    where_err = at(text, stop)
    if not stack or closed_root:
        r.findings.append(finding(code,
            (f"The file stops at line {where_err.line} before any of the document "
             f"could be read." if truncated else
             f"The file is broken at line {where_err.line} ({error.msg}) before any "
             f"of the document could be read."), where_err, cure="none"))
        r.remnants.append(Remnant(code, "the whole file, unreadable", where_err, text=text))
        r.lost.append(Loss(code, "the whole document"))
        return None
    cut_i = None
    for i, f in enumerate(stack):
        if i > 0 and not is_spine(f.path):
            cut_i = i
            break
    keep = stack if cut_i is None else stack[:cut_i]
    cut = keep[-1].good
    closers = "".join("}" if f.kind == "{" else "]" for f in reversed(keep))
    salvaged = text[:cut] + closers
    try:
        doc = _loads(salvaged, False, flags)
    except json.JSONDecodeError:
        try:
            doc = _loads(text[:keep[0].good] + closers[-1:], False, flags)
            keep = keep[:1]
        except json.JSONDecodeError:
            doc = None
    if doc is None:
        r.findings.append(finding(code,
            f"The file is broken at line {where_err.line} and nothing of it could be "
            f"read.", where_err, cure="none"))
        r.remnants.append(Remnant(code, "the whole file, unreadable", where_err, text=text))
        r.lost.append(Loss(code, "the whole document"))
        return None
    r.truncated = {f.path for f in keep}
    where_cut = at(text, cut)
    inside = "/".join(str(p) for p in keep[-1].path) or "the document"
    if truncated:
        msg = (f"The file stops at line {where_err.line}, column {where_err.column}, "
               f"in the middle of {inside}: what came after was never written to it. "
               f"Every complete record before the cut is kept.")
    else:
        msg = (f"The file is broken at line {where_err.line}, column "
               f"{where_err.column} ({error.msg}), in the middle of {inside}. "
               f"Every complete record before the break is kept; the rest of the "
               f"file goes to the remnants.")
    r.findings.append(finding(code, msg, where_err))
    r.actions.append(Action(code,
        f"Closed {inside} after the last complete record (line {where_cut.line}).",
        where_cut))
    r.remnants.append(Remnant(code,
        "the characters from the last complete record to the end of the file",
        where_cut, text=text[cut:]))
    if cut_i is not None:
        rec = stack[cut_i]
        frag = text[rec.start:stop]
        m = _ID_IN.search(frag)
        rid = _decode_key(m.group(1)) if m else None
        r.lost.append(Loss(code,
            f"the record {'/'.join(str(p) for p in rec.path)}"
            + (f" (id {rid})" if rid else "") + f", cut at line {where_err.line}",
            at(text, rec.start, item_id=str(rid) if rid else None, path=rec.path)))
    elif cut < stop and text[cut:stop].strip(" \t\r\n,"):
        r.lost.append(Loss(code,
            f"an incomplete value at the end of {inside}", where_cut))
    if not truncated:
        seen = set()
        for m in _ID_IN.finditer(text, stop):
            rid = _decode_key(m.group(1))
            if rid in seen:
                continue
            seen.add(rid)
            r.lost.append(Loss(code, f"a record with id {rid}, in the unreadable part",
                               at(text, m.start(), item_id=str(rid))))
    for f in keep:
        r.lost.append(Loss(code,
            f"whatever followed in {'/'.join(str(p) for p in f.path) or 'the document'}"
            f" after the cut", Where(path=f.path)))
    r.changed = True
    return doc


def _resolve(r: Reading, value: Any, path: Path, choices) -> Any:
    """Duplicate keys and NaN/Infinity, now that their place is known."""
    if isinstance(value, dict):
        if isinstance(value, _DupDict):
            out = {}
            for k, v in value.items():
                out[k] = v
            for k, vals in value.dups.items():
                key = f"file.duplicate_keys@{'/'.join(str(p) for p in path + (k,))}"
                where = Where(path=path + (k,))
                r.findings.append(finding("file.duplicate_keys",
                    f"The key «{k}» appears {len(vals)} times in "
                    f"{'/'.join(str(p) for p in path) or 'the document'}: a reader keeps "
                    f"the last and drops the others without a word.", where, key=key,
                    choices=("first", "last")))
                picked = choice_for(choices, "file.duplicate_keys", key)
                keep_i = 0 if picked == "first" else len(vals) - 1
                out[k] = vals[keep_i]
                if picked == "first":
                    r.actions.append(Action("file.duplicate_keys",
                        f"Kept the first «{k}».", where, choice=picked))
                    r.changed = True
                    lost_to = r.remnants
                    lost_l = r.lost
                else:
                    # «last» is what every reader does: nothing to rewrite for
                    # it; the others are lost only if the file is rewritten
                    lost_to = r.deferred_remnants
                    lost_l = r.deferred_lost
                for j, v in enumerate(vals):
                    if j != keep_i:
                        lost_to.append(Remnant("file.duplicate_keys",
                            f"another value of «{k}»", where, value=_plain(v)))
                        lost_l.append(Loss("file.duplicate_keys",
                            f"another value of «{k}» in "
                            f"{'/'.join(str(p) for p in path) or 'the document'}", where))
            value = out
        return {k: _resolve(r, v, path + (k,), choices) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(r, v, path + (i,), choices) for i, v in enumerate(value)]
    if isinstance(value, _Const):
        return _const(r, value, value.literal, path, choices)
    return value


def _const(r: Reading, value: float, literal: str, path: Path, choices) -> Any:
    key = f"file.nan@{'/'.join(str(p) for p in path)}"
    where = Where(path=path)
    r.findings.append(finding("file.nan",
        f"{'/'.join(str(p) for p in path)} is {literal}, which is not a number in "
        f"JSON: EMStudio and the node refuse the file.", where, key=key,
        choices=("null",)))
    if choice_for(choices, "file.nan", key) == "null":
        r.actions.append(Action("file.nan", f"Wrote null instead of {literal}.",
                                where, choice="null"))
        r.lost.append(Loss("file.nan", f"the value {literal} of "
                           f"{'/'.join(str(p) for p in path)}", where))
        r.changed = True
        return None
    return float(value)


def _plain(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_plain(x) for x in v]
    if isinstance(v, _Const):
        return float(v)
    return v


def _scan_constants_in_dict(r: Reading, choices) -> None:
    """A dict handed in may hold float NaN/inf."""
    import math

    def walk(v, path):
        if isinstance(v, dict):
            for k, x in list(v.items()):
                nv = walk(x, path + (k,))
                if nv is not x:
                    v[k] = nv
            return v
        if isinstance(v, list):
            for i, x in enumerate(list(v)):
                nv = walk(x, path + (i,))
                if nv is not x:
                    v[i] = nv
            return v
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            lit = "NaN" if math.isnan(v) else ("Infinity" if v > 0 else "-Infinity")
            out = _const(r, v, lit, path, choices)
            return v if out is not None else None
        return v
    if choices and any(k == "file.nan" or k.startswith("file.nan@") for k in choices):
        import copy
        r.doc = copy.deepcopy(r.doc)
    walk(r.doc, ())
