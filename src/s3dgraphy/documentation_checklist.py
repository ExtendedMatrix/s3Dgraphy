"""The ``documentazione`` checklist of pyArchInit (MICRO-PYA9, issue #51).

A cell of ``us_table.documentazione`` is a list of ``[entry, answer]``, the
answer in the language of the database. One reading for whoever meets it: the
importer, the older em.json (:func:`s3dgraphy.unit_row.migrate_legacy_row_fields`)
and the way back (:class:`s3dgraphy.unit_row.RowReader`).

====================  =========================================================
the answer            in the graph
====================  =========================================================
a yes (:data:`YES`)   a DocumentNode ``<unit>_doc_<entry>``, the unit
or none written       ``has_documentation``; the answer as it was written is
                      quoted at the end of the generated description. pyArchInit
                      itself prints an entry without an answer as a yes
a reference           the same document, the reference is its ``description``
(«Tav. 3»)
anything else         no document: a working note ``is_about`` the unit, with
(«No», «forse»)       the entry and the answer
====================  =========================================================

A row that is not a unit (DOC, Extractor, Combinar) admits no
``has_documentation``: there a yes or a reference makes neither a document nor a
note, it is counted in one warning for each type of row (MICRO-PYA11).

Nothing is left in ``node.data`` and no entry of a unit disappears. The notes
are not read on the way back (a note is not a datum): there :func:`fit` keeps
the entries the database already has and the graph has no document for.
"""
from __future__ import annotations

import ast
import hashlib
import re
import unicodedata
from collections import Counter
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Tuple

#: The «yes» of pyArchInit in its 11 languages, as it writes them.
YES: Dict[str, str] = {
    "it": "Si", "en": "Yes", "de": "Ja", "fr": "Oui", "es": "Sí", "ca": "Sí",
    "pt": "Sim", "ro": "Da", "el": "Ναι", "ar": "نعم", "pl": "Tak"}


def fold(text: Any) -> str:
    """Without case, accents and doubled spaces."""
    s = unicodedata.normalize("NFKD", str(text or ""))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).lower().split())


#: Every answer that is a yes, folded: THE list, there is no other.
YES_WORDS = frozenset(map(fold, YES.values())) | {"y", "true", "1", "x"}

#: What opens the description this module writes on a document.
PRESENT = "pyArchInit documentation present: "

YES_ANSWER, REFERENCE, OTHER = "yes", "reference", "other"

#: «Tavola III», «Inv. B»: a word, then a Roman number or one capital letter
_NUMBERED = re.compile(r"[^\W\d]{2,}[.\s]\s*(?:[IVXLCDM]+|[A-Z])$")
#: a file or an address
_FILE = re.compile(r"://|\w\.[A-Za-z]{3,4}$")


class Entry(NamedTuple):
    label: str
    answer: str     #: as written, "" when there is none
    kind: str       #: YES_ANSWER, REFERENCE or OTHER

    @property
    def key(self) -> Tuple[str, str]:
        """What the entry says: two yes of two languages say the same."""
        return self.label, "" if self.kind == YES_ANSWER else self.answer


def is_yes(answer: Any) -> bool:
    return fold(answer) in YES_WORDS


def is_reference(answer: Any) -> bool:
    """Whether an answer points at something: it has a number («Tav. 3»,
    «2019/14»), a numeral or a letter after a word («Tavola III», «Inv. B»), or
    it is a file or an address. A bare «0» is a no."""
    text = str(answer or "").strip()
    if not text or is_yes(text) or text == "0":
        return False
    return bool(re.search(r"\d", text) or _NUMBERED.search(text) or _FILE.search(text))


def _entry(raw: Any) -> Entry:
    parts = list(raw) if isinstance(raw, (list, tuple)) else [raw]
    label, *rest = [("" if p is None else str(p)).strip() for p in parts] or [""]
    # a cell has two columns; what an odd one has beyond them is said too
    answer = ", ".join(r for r in rest if r)
    if not label:
        kind = OTHER
    elif not answer or is_yes(answer):
        kind = YES_ANSWER
    else:
        kind = REFERENCE if is_reference(answer) else OTHER
    return Entry(label, answer, kind)


def _raws(value: Any) -> Optional[List[Any]]:
    if isinstance(value, (list, tuple)):
        return list(value)
    try:
        found = ast.literal_eval(str(value).strip() or "[]")
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return None
    if found is None:
        return []
    return list(found) if isinstance(found, (list, tuple)) else None


def read(value: Any) -> Optional[List[Entry]]:
    """The entries of a cell, the blank rows of the sheet left out; ``None``
    when the cell is not a list."""
    raws = _raws(value)
    return None if raws is None else [
        e for e in map(_entry, raws) if e.label or e.answer]


# ── into the graph ───────────────────────────────────────────────────────────

def slug(label: str) -> str:
    """The entry in its document's id: ``[a-z0-9]`` as ever; with the letters
    of its own alphabet when the first form keeps none of them («Φωτογραφίες»,
    «Τομή 2»)."""
    ascii_ = re.sub(r"[^a-z0-9]+", "_", label.strip().lower()).strip("_")
    if re.search(r"[a-z]", ascii_) or (ascii_ and not re.search(r"[^\W\d_]", label)):
        return ascii_
    own = unicodedata.normalize("NFC", label.strip().lower())
    return re.sub(r"\W+", "_", own).strip("_") or _digest(label)


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:8]


def describe(entry: Entry) -> str:
    """The description of the document of an entry."""
    if entry.kind == REFERENCE:
        return entry.answer
    return f"{PRESENT}{entry.label}" + (f" («{entry.answer}»)" if entry.answer else "")


def answer_of(document: Any) -> Optional[str]:
    """The answer a document says it had: the yes quoted in its description, or
    the reference that is its description; ``None`` when nobody wrote one."""
    text = str(getattr(document, "description", "") or "").strip()
    if text.startswith(PRESENT):
        said = re.search(r" \(«([^«»]*)»\)$", text)
        return said.group(1) if said and is_yes(said.group(1)) else None
    return text if is_reference(text) else None


def _note(graph: Any, node: Any, text: str) -> str:
    from .data_to_nodes import add_note
    add_note(graph, node, f"pyArchInit documentation, {text}")
    return text


def write(graph: Any, node: Any, value: Any, *, content_nature: Optional[str] = None,
          overwrite: bool = False,
          aside: Optional[Dict[str, int]] = None) -> List[str]:
    """Every entry of the cell *value* of the unit *node*, as a document or as
    a note. → what became a note, for the warning. Idempotent.

    On a row that admits no document a yes or a reference makes nothing: it is
    added to *aside*, by type of row, for the warning.

    A document that is there already keeps the text a person gave it: the
    reference it does not say becomes a note, or its description with
    *overwrite*."""
    from .graph import Graph
    from .nodes.document_node import DocumentNode
    entries = read(value)
    if entries is None:
        return [_note(graph, node, f"not a list: «{str(value).strip()}»")]
    admits = Graph.validate_connection(
        getattr(node, "node_type", None), "document", "has_documentation")
    noted: List[str] = []
    taken: Dict[str, Tuple[str, str]] = {}
    for entry in entries:
        said = f"«{entry.label}»: «{entry.answer}»"
        if entry.kind == OTHER:
            noted.append(_note(graph, node, said))
            continue
        if not admits:
            if aside is not None:
                set_aside(aside, node, [entry])
            continue
        did = f"{node.node_id}_doc_{slug(entry.label)}"
        if taken.get(did, entry.key) != entry.key:
            # two entries of one name («Tav. 3», «Tav. 5») or of one slug
            did += "_" + _digest(*entry.key)
        taken[did] = entry.key
        doc = graph.find_node_by_id(did)
        if doc is None:
            graph.add_node(DocumentNode(node_id=did, name=entry.label,
                                        description=describe(entry),
                                        content_nature=content_nature))
        elif (overwrite and entry.answer) or str(doc.description or "").startswith(PRESENT):
            if entry.answer:
                doc.description = describe(entry)
        elif entry.kind == REFERENCE and answer_of(doc) != entry.answer:
            noted.append(_note(graph, node, said))
        edge_id = f"{node.node_id}_has_documentation_{did}"
        if graph.find_edge_by_id(edge_id) is None:
            graph.add_edge(edge_id, node.node_id, did, "has_documentation")
    return noted


def set_aside(aside: Dict[str, int], node: Any,
              entries: Optional[Iterable[Entry]]) -> None:
    """Count in *aside*, ``{type of row: number}``, the entries of a row that
    admits no document; ``None`` is a cell that is not a list, one entry."""
    from .unit_row import row_code
    n = 1 if entries is None else len(list(entries))
    if n:
        code = row_code(node) or type(node).__name__
        aside[code] = aside.get(code, 0) + n


def aside_warning(aside: Dict[str, int]) -> List[str]:
    """One line for each type of row whose entries were set aside."""
    return [f"pyArchInit documentation: {n} answer(s) on the {code} rows make "
            f"no document and no note, has_documentation does not go out of them. A row "
            f"that is in the database keeps its cell; an emptied table does not get "
            f"these answers back" for code, n in sorted(aside.items())]


def warning(noted: Dict[str, List[str]]) -> List[str]:
    """One line for the entries of an import, ``{unit: [entry]}``, that are
    notes and not documents."""
    if not noted:
        return []
    n = sum(map(len, noted.values()))
    some = "; ".join(f"{unit} {', '.join(said)}" for unit, said in list(noted.items())[:5])
    return [f"pyArchInit documentation: {n} answer(s) that are neither a yes nor a "
            f"reference, kept as working notes on {len(noted)} unit(s): {some}"
            + ("…" if len(noted) > 5 else "")]


# ── back to the cell ─────────────────────────────────────────────────────────

def yes_in(lang: Optional[str], documents: Iterable[Any] = ()) -> str:
    """The yes of the database: of its language when it is known, else the one
    its own documents quote most, else «Si»."""
    if lang in YES:
        return YES[lang]
    said = Counter(a for a in map(answer_of, documents) if a and is_yes(a))
    return said.most_common(1)[0][0] if said else YES["it"]


def same(a: Any, b: Any) -> Optional[bool]:
    """Whether two cells say the same documents, in any order and with the yes
    of any language; ``None`` when neither has one, or one cannot be read."""
    one, two = read(a), read(b)
    if one is None or two is None:
        return None
    one, two = ([e.key for e in side if e.kind != OTHER] for side in (one, two))
    return sorted(one) == sorted(two) if one or two else None


def fit(cell: Any, in_database: Any) -> Any:
    """The *cell* the graph says beside the one of the database: an entry that
    says the same is left as it is written there and in its place, and one that
    has no document (a «No», an unclear answer) is not lost."""
    left, raws = read(cell), _raws(in_database)
    if left is None or not raws:
        return cell
    kept = {}
    for i, raw in enumerate(raws):
        same_ = next((e for e in left if e.key == _entry(raw).key
                      and _entry(raw).kind != OTHER), None)
        if same_ is not None:
            left.remove(same_)
            kept[i] = raw
    out = []
    for i, raw in enumerate(raws):
        entry = _entry(raw)
        changed = next((e for e in left if e.label and e.label == entry.label), None)
        if i in kept:
            out.append(raw)
        elif changed is not None:
            left.remove(changed)
            out.append([changed.label, changed.answer])
        elif entry.kind == OTHER:
            out.append(raw)
    out += [[e.label, e.answer] for e in left]
    return in_database if out == raws else str(out)
