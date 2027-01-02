"""The word of a cell and its CONCEPT, when the source chooses it from a list
that exists in SKOS (MICRO-PYA5, E.D. 29 Dec 2026) — grammar 1.11.

A column says which list of the source it is chosen from (``source_list``,
grammar 1.9). When that list is published as a ``skos:ConceptScheme``, the
mapping names it::

    "source_list": {"code": "2.11", "name": "Consistenza",
                    "scheme": "https://w3id.org/extendedmatrix/vocab/pyarchinit/us/2.11/"}

* **the import** looks the value up among the labels of that scheme, in every
  language, and writes the concept in ``data.concept`` of the PropertyNode, as
  ``value_terms`` does (:mod:`.value_terms`): the value stays the source's word.
  A withdrawn concept is followed to the one that replaces it
  (``dct:isReplacedBy``). A word outside the list has no concept, and stays as
  it is; a word that names two concepts of the list has none either: it is
  counted, never guessed;
* **the way back** writes the word in the language of the database, when the
  caller names it and the concept has it (:class:`Words`).

The schemes are read from the vocabularies INSTALLED on this machine
(:mod:`s3dgraphy.authorities.packages`): nothing is fetched here, and a list
that is not installed gives no concepts and one line of warning.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from .value_terms import _fold

#: what became of a value
FOUND, UNKNOWN, AMBIGUOUS, ABSENT = "found", "unknown", "ambiguous", "absent"


def scheme_of(column: Any) -> Optional[str]:
    """The SKOS scheme of a column's ``source_list``, or None."""
    spec = column.get("source_list") if isinstance(column, Mapping) else None
    scheme = spec.get("scheme") if isinstance(spec, Mapping) else None
    return str(scheme) if scheme else None


def language(code: Any) -> str:
    """``it`` for «IT», «it_IT», «it-IT»."""
    return str(code or "").strip().replace("_", "-").split("-")[0].lower()


def labels_of(concept: Mapping[str, Any]) -> Iterable[Tuple[str, str]]:
    """``(language, label)`` of a concept, the preferred ones first."""
    yield from (concept.get("pref") or {}).items()
    for lang, texts in (concept.get("alt") or {}).items():
        for text in texts:
            yield lang, text


class _Scheme:
    """One list of an installed vocabulary, by its labels."""

    def __init__(self, concepts: Mapping[str, Any], scheme: str,
                 everything: Mapping[str, Any]) -> None:
        #: every installed concept: what replaces a withdrawn one may be in
        #: another list («Struttura in muratura», from 2.3 to 2.4), or in the
        #: list of another table
        self.source = everything
        self.concepts = {u: c for u, c in concepts.items() if scheme in (c.get("in_scheme") or ())}
        self._exact: Dict[str, set] = {}
        self._folded: Dict[str, set] = {}
        # with the words of the concepts the list sends to, from its withdrawn ones
        sent = {n for u, c in self.concepts.items() if c.get("deprecated")
                for n in self.current(u)}
        for uri in sorted(set(self.concepts) | sent):
            for _lang, text in labels_of(everything.get(uri) or {}):
                self._exact.setdefault(" ".join(text.split()), set()).add(uri)
                self._folded.setdefault(_fold(text), set()).add(uri)

    def current(self, uri: str) -> List[str]:
        """The concept in use for ``uri``: itself, or what replaces it (also
        when the vocabulary of the replacement is not installed: the source
        names it)."""
        seen, todo, out = set(), [uri], []
        while todo:
            at = todo.pop()
            if at in seen:
                continue
            seen.add(at)
            concept = self.source.get(at) or {}
            nexts = list(concept.get("replaced_by") or ())
            if concept.get("deprecated") and nexts:
                todo += nexts
            else:
                out.append(at)
        return sorted(out)

    def find(self, value: Any) -> List[Tuple[str, str]]:
        """``[(concept in use, concept whose label it is)]`` of a word, the
        concepts in use each once: exact, else with case and accents folded.
        One still in use wins over one withdrawn with the same word."""
        text = " ".join(str(value or "").split())
        hits = self._exact.get(text) or self._folded.get(_fold(text)) or set()
        live = [u for u in hits if not self.source[u].get("deprecated")]
        out: Dict[str, str] = {}
        for uri in sorted(live or hits):
            for now in self.current(uri):
                out.setdefault(now, uri)
        return sorted(out.items())

    def languages(self, uri: str, value: Any) -> List[str]:
        """The languages in which the word is a label of the concept."""
        concept = self.source.get(uri) or {}
        text, folded = " ".join(str(value or "").split()), _fold(value)
        exact = {l for l, t in labels_of(concept) if " ".join(t.split()) == text}
        return sorted(exact or {l for l, t in labels_of(concept) if _fold(t) == folded})


class Schemes:
    """The lists of the installed vocabularies, read once per import."""

    def __init__(self) -> None:
        from ..authorities.packages import ready_vocabularies
        self._ready = ready_vocabularies()
        self._made: Dict[str, Optional[_Scheme]] = {}
        self._concepts: Dict[str, Any] = {}
        #: concept → the summary of the vocabulary it is of
        self.vocabulary_of: Dict[str, Mapping[str, Any]] = {}
        for summary, idx in self._ready:
            if idx.get("schemes"):
                for uri, concept in (idx.get("concepts") or {}).items():
                    if self._concepts.setdefault(uri, concept) is concept:
                        self.vocabulary_of[uri] = summary

    def get(self, scheme: str) -> Optional[_Scheme]:
        if scheme not in self._made:
            self._made[scheme] = next(
                (_Scheme(idx.get("concepts") or {}, scheme, self._concepts)
                 for _s, idx in self._ready
                 if scheme in (idx.get("schemes") or ())), None)
        return self._made[scheme]


class Lookup:
    """The words of an import, tied to their concepts and counted by list."""

    def __init__(self) -> None:
        self.schemes = Schemes()
        #: scheme → {code, name, found, unknown: {word: n}, ambiguous: {word: n}, absent}
        self.report: Dict[str, Dict[str, Any]] = {}
        self._languages: Dict[str, int] = {}

    def row(self, pairs: Iterable[Tuple[Any, Mapping[str, Any], Any]], graph: Any = None) -> int:
        """Write the concepts of one row: ``[(PropertyNode, column, word)]``, in the
        ``graph`` the properties are in (:func:`s3dgraphy.terms.set_term`).

        A word may be the same in two languages («Ceramica»): the language
        written beside the concept is the one most of the ROW is in, then the
        one most of the import is in, then the first by code."""
        from ..terms import make_term, set_term
        found = []
        votes: Dict[str, int] = {}
        for prop, column, word in pairs:
            scheme = scheme_of(column)
            if scheme is None or prop is None or word in (None, ""):
                continue
            spec = column["source_list"]
            count = self.report.setdefault(scheme, {
                "code": spec.get("code"), "name": spec.get("name"), FOUND: 0,
                UNKNOWN: {}, AMBIGUOUS: {}, ABSENT: 0})
            held = self.schemes.get(scheme)
            if held is None:
                count[ABSENT] += 1
                continue
            hits = held.find(word)
            if len(hits) != 1:
                side = count[AMBIGUOUS if hits else UNKNOWN]
                side[str(word)] = side.get(str(word), 0) + 1
                continue
            uri, labelled = hits[0]
            count[FOUND] += 1
            langs = held.languages(labelled, word)
            for lang in langs:
                votes[lang] = votes.get(lang, 0) + 1
            found.append((prop, self.schemes.vocabulary_of.get(uri) or {}, uri, word, langs))
        for prop, summary, uri, word, langs in found:
            lang = min(langs, key=lambda l: (-votes[l], -self._languages.get(l, 0), l),
                       default="")
            set_term(prop, make_term(uri, str(word), lang, summary.get("id"),
                                     summary.get("version")), write_value=False, graph=graph)
        for lang, n in votes.items():
            self._languages[lang] = self._languages.get(lang, 0) + n
        return len(found)

    def lines(self) -> List[str]:
        """What the import says at its end."""
        if not self.report:
            return []
        out = []
        absent = sorted(s for s, r in self.report.items() if r[ABSENT])
        rows = {s: r for s, r in self.report.items() if not r[ABSENT]}
        if rows:
            out.append("Values tied to the concept of their list: " + "; ".join(
                f"{r['code'] or s} «{r['name']}» {r[FOUND]}"
                + (f", {sum(r[UNKNOWN].values())} outside the list "
                   f"({', '.join(sorted(r[UNKNOWN])[:3])}"
                   f"{'…' if len(r[UNKNOWN]) > 3 else ''})" if r[UNKNOWN] else "")
                + (f", {sum(r[AMBIGUOUS].values())} with more than one concept "
                   f"({', '.join(sorted(r[AMBIGUOUS])[:3])}"
                   f"{'…' if len(r[AMBIGUOUS]) > 3 else ''})" if r[AMBIGUOUS] else "")
                for s, r in sorted(rows.items())))
        if absent:
            out.append(f"{len(absent)} lists of the source are not installed on this machine, "
                       f"their values have no concept (they stay as words): "
                       + ", ".join(absent[:5]) + ("…" if len(absent) > 5 else ""))
        return out


class Words:
    """The word a value goes back as."""

    def __init__(self, lang: Optional[str] = None) -> None:
        self.lang = language(lang) or None
        self._schemes: Optional[Schemes] = None

    def _held(self, column: Any) -> Optional[_Scheme]:
        scheme = scheme_of(column)
        if scheme is None:
            return None
        if self._schemes is None:
            self._schemes = Schemes()
        return self._schemes.get(scheme)

    def of(self, prop: Any, column: Any, word: Any, graph: Any = None) -> Any:
        """The label of the value's concept in the language of the database.
        The word itself when no language is asked, when the concept has none in
        that language, or when the word is not one of the concept's labels:
        somebody wrote another value, and the value is what counts."""
        if self.lang is None or word in (None, ""):
            return word
        held = self._held(column)
        if held is None:
            return word
        from ..terms import term_of
        uri = (term_of(prop, graph) or {}).get("concept")
        hits = held.find(word)
        if uri is None or uri not in [now for now, _ in hits]:
            return word
        if self.lang in {language(l) for l in held.languages(uri, word)}:
            return word
        from ..authorities.packages import label_in
        label = label_in(held.source.get(uri) or {}, self.lang)
        return label[0] if label else word

    def same(self, column: Any, a: Any, b: Any) -> bool:
        """Whether two words name one concept of the column's list in two
        LANGUAGES. Two words of one language are two values, although the list
        holds them as one: somebody chose the other."""
        held = self._held(column)
        if held is None or a in (None, "") or b in (None, ""):
            return False
        one, two = held.find(a), held.find(b)
        if len(one) != 1 or len(two) != 1 or one[0][0] != two[0][0]:
            return False
        if " ".join(str(a).split()) == " ".join(str(b).split()):
            return True
        return not set(held.languages(one[0][1], a)) & set(held.languages(two[0][1], b))


def database_language(connection: Any) -> Optional[str]:
    """The language a pyArchInit database is in, when its thesaurus says one
    only (``pyarchinit_thesaurus_sigle.lingua``); None when it has several, or
    none: a database that serves many countries does not say which one this
    excavation writes in."""
    from sqlalchemy import text
    try:
        rows = connection.execute(text(
            "SELECT DISTINCT lingua FROM pyarchinit_thesaurus_sigle")).fetchall()
    except Exception:                      # noqa: BLE001 — a database without a thesaurus
        return None
    found = {language(r[0]) for r in rows if r[0]}
    return found.pop() if len(found) == 1 else None
