"""Human authorship with AI support, and the verification that clears it.

E.D., revisione della scrivania v7 (29 Sep 2026): an AI proposal a person
accepts stays SIGNED BY THE PERSON, with the mark «supporto AI». Anything made
with AI stays among the warnings until a person verifies it, signing with their
identity (ORCID). The narrative blocks already work this way (``validated_by``,
MICRO of 3 Oct); this module is the same rule for NODES.

The marker, in ``data`` of any node
-----------------------------------

``data.ai_assisted`` = ``{model, by, prompt_ref, launched_by?, fields?}``

* ``by`` — id of the ``AuthorAINode`` that assisted (required);
* ``model`` — the model string as the tool reported it (optional);
* ``prompt_ref`` — id of the PromptExtractor / prompt document, when there is
  one (optional);
* ``launched_by`` — id of the ``AuthorNode`` of the person who launched the model
  (MICRO-SF253g, E.D. 1 Jan 2027, 12:32). Absent: nobody says it, an older file or
  an automatic process. Never inferred from ``created_by``, which says who
  created the node and not who had its text written;
* ``fields`` — the fields the AI touched, in the CRDT's field vocabulary
  (``name``, ``description``, ``data.<key>``). ABSENT means the whole node.

Before and after the verification (MICRO-SF253f, E.D. 1 Jan 2027, 09:10;
corrects MICRO-SF253c/d/e): BEFORE, the author of what a model wrote is the
model (its AuthorAINode), and the text is «not verified»; the general author, or
the author inherited, does not cover it: for that node the inheritance stops.
AFTER a person verifies, the authors are persons and the model passes to
``supported_by`` (:func:`s3dgraphy.resolvers.authors_of`, key ``unverified``).

The verification
----------------

``data.validated_by`` = id of a human ``AuthorNode`` carrying a well-formed
``data.orcid``; ``data.validated_at`` = when (ISO 8601 UTC). A node with
``ai_assisted`` and no ``validated_by`` is NOT VALIDATED. Marking a node again
clears a previous verification: the new help has not been checked by anyone.

Who LAUNCHED the model, when a person did, is an author too, beside it:
:func:`mark_ai_assisted` with ``used_by`` signs them on a node the model wrote
whole, or on a property, with :func:`s3dgraphy.data_to_nodes.sign_new`, and keeps
them in ``launched_by``. Who only CREATED the node is not an author of the text a
model wrote there later (:func:`s3dgraphy.editorial.only_created`). When an
automatic process launched it there is no person: the software of the D7 keeps
the trace, the author is the model alone, and that is no defect: ``api.validate``
gives an information ``[not verified]`` (:func:`models_without_person`).

Who CHECKS becomes ``validated_by`` + ``validated_at`` AND an author, or a
coauthor beside who launched it, of the node checked only (MICRO-SF253e):
:func:`validate_node` and :func:`verify` write ``has_author`` (role ``author``)
unless they are an author already (:func:`s3dgraphy.data_to_nodes.sign_check`).
Who CHANGES the text without checking is a reviser (``revisore``), or stays an
author if they are one already (:func:`s3dgraphy.data_to_nodes.add_reviser`).

Node or field
-------------

Measured (2026-10-04): EMStudio proposes AI content only in narrative blocks;
on nodes AI enters through StratiMiner, which makes whole nodes (a PropertyNode
and its chain) — so the NODE is the unit today. But the CRDT merges per field
and a unit whose description alone was suggested is the next case, so the
marker takes an optional ``fields`` list rather than a second marker shape:
without it the node is the unit, with it only those fields are withheld.

Same names as the narrative blocks
----------------------------------

======================  ==========================  =========================
meaning                 narrative block             node (``data``)
======================  ==========================  =========================
made with AI            ``ai_generated: true``      ``ai_assisted: {...}``
the AI author           ``authored_by`` (AI id)     ``ai_assisted.by``
the prompt              ``prompt_ref``              ``ai_assisted.prompt_ref``
who verified            ``validated_by``            ``validated_by``
when                    ``validated_at``            ``validated_at``
======================  ==========================  =========================

The one divergence is declared as an ALIAS: a node whose data says
``ai_generated: true`` (the block's word) is read as ``ai_assisted`` with
``by = data.authored_by`` and ``prompt_ref = data.prompt_ref``. Only the reader
accepts it; every writer here writes ``ai_assisted``.

Exports
-------

:func:`export_view` is what the exporters call: a copy of the graph in which an
unvalidated AI node is absent (or, with a ``fields`` list, those fields are
empty), plus the list of what was left out. ``include_unvalidated=True`` keeps
them, with :data:`UNVALIDATED_MARK` at the start of every touched text field.
em.json is the record and is never filtered.

Only the exits towards others call it — publication and the exports for third
parties (html, docx, LaTeX, ipynb, xlsx, RDF ``mode="publish"``). The RDF
``round_trip`` does not: it is a technical transformation, and ttl → graph must
give back the same graph, the unvalidated node included, still unvalidated
(E.D. 2026-09-29).
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Tuple

from .nodes.narrative_node import UNVALIDATED_MARK, UNVALIDATED_NOTICE  # noqa: F401

AI_ASSISTED = "ai_assisted"
#: the narrative block's word, read as an alias on a node
AI_GENERATED_ALIAS = "ai_generated"
VALIDATED_BY = "validated_by"
VALIDATED_AT = "validated_at"

#: text fields that carry the mark when a whole node is forced into an export.
#: Not the name: in EM a name is an identifier (US5, D.3) that exports use as a
#: key, and a key with a symbol in front is a different key. The name is marked
#: only when the node has no other text to carry the mark.
_WHOLE_NODE_TEXT_FIELDS = ("description", "value")


class AIValidationError(ValueError):
    """The marker or the verification was given something it does not admit."""


def _data(node: Any) -> Dict[str, Any]:
    data = getattr(node, "data", None)
    if data is None:
        data = {}
        try:
            node.data = data
        except AttributeError:
            pass
    return data


def ai_marker(node: Any) -> Optional[Dict[str, Any]]:
    """The node's AI marker, normalised, or None. Reads the alias too."""
    data = getattr(node, "data", None) or {}
    if not isinstance(data, dict):
        return None
    marker = data.get(AI_ASSISTED)
    if isinstance(marker, dict):
        return dict(marker)
    if marker:                       # a bare truthy value: the fact, no detail
        return {}
    if data.get(AI_GENERATED_ALIAS):
        return {k: v for k, v in (("by", data.get("authored_by")),
                                  ("prompt_ref", data.get("prompt_ref")))
                if v}
    return None


def is_ai_assisted(node: Any) -> bool:
    return ai_marker(node) is not None


def is_validated(node: Any) -> bool:
    data = getattr(node, "data", None) or {}
    return bool(isinstance(data, dict) and data.get(VALIDATED_BY))


def is_unvalidated_ai(node: Any) -> bool:
    """AI-assisted and nobody has verified it."""
    return is_ai_assisted(node) and not is_validated(node)


def touched_fields(node: Any) -> Optional[List[str]]:
    """The fields the marker names, or None when it is the whole node."""
    marker = ai_marker(node) or {}
    fields = marker.get("fields")
    if isinstance(fields, (list, tuple)) and fields:
        return [str(f) for f in fields]
    return None


def launcher_of(graph: Any, node: Any) -> Any:
    """The AuthorNode of the person who launched the model that helped with
    ``node`` (``ai_assisted.launched_by``, an id of the graph or an ORCID iD), else
    None: nobody says it, or the graph has no node of that person. Read only."""
    from .editorial import normalize_orcid
    said = (ai_marker(node) or {}).get("launched_by")
    if not said:
        return None
    there = graph.find_node_by_id(said)
    if there is not None:
        return there if getattr(there, "node_type", None) == "author" else None
    orcid = normalize_orcid(said)
    return next((n for n in graph.get_nodes_by_type("author")
                 if orcid and normalize_orcid((n.data or {}).get("orcid")) == orcid), None)


def mark_ai_assisted(graph: Any, node: Any, *, by: str,
                     model: Optional[str] = None,
                     prompt_ref: Optional[str] = None,
                     fields: Optional[List[str]] = None,
                     used_by: Any = None) -> Dict[str, Any]:
    """Write the marker on ``node`` and clear any previous verification.

    ``by`` must name an ``AuthorAINode`` of ``graph`` (when a graph is given):
    the marker is the credit of a model, and crediting a person as the model
    would say the opposite of what happened.

    ``used_by`` — the person who used the tool (who launched the sheet or the
    session): the author of what the model wrote (MICRO-SF253d). On a node the
    model wrote WHOLE (no ``fields``) they are signed with the rule of
    :func:`s3dgraphy.data_to_nodes.sign_new`: an edge only when they are not the
    author the node inherits. On some fields of a node that is there already the
    author of the node stays who it is. Never a model. In every case the marker
    keeps their id, ``launched_by`` (MICRO-SF253g).
    """
    from .nodes.author_node import AuthorAINode
    if not by:
        raise AIValidationError("ai_assisted needs `by`, the AuthorAINode id")
    if graph is not None:
        ai = graph.find_node_by_id(by)
        if not isinstance(ai, AuthorAINode):
            raise AIValidationError(
                f"'{by}' is not an AuthorAINode of this graph: ai_assisted.by "
                f"names the model that helped")
    launched: List[str] = []
    if used_by is not None and graph is not None:
        from .data_to_nodes import _author_ids
        launched = _author_ids(graph, used_by)
        if any(isinstance(graph.find_node_by_id(a), AuthorAINode) for a in launched):
            raise AIValidationError(
                "used_by names who used the tool, a person: a model is a support")
    marker: Dict[str, Any] = {"by": by}
    if model:
        marker["model"] = model
    if prompt_ref:
        marker["prompt_ref"] = prompt_ref
    if launched:
        marker["launched_by"] = launched[0]
    if fields:
        marker["fields"] = sorted({str(f) for f in fields})
    data = _data(node)
    data[AI_ASSISTED] = marker
    data.pop(AI_GENERATED_ALIAS, None)
    data.pop(VALIDATED_BY, None)
    data.pop(VALIDATED_AT, None)
    if used_by is not None and graph is not None and (
            not fields or getattr(node, "node_type", None) == "property"):
        from .data_to_nodes import sign_new
        sign_new(graph, node, used_by)                # beside the model, in ai_assisted.by
    return marker


def models_without_person(graph: Any) -> List[Dict[str, Any]]:
    """The nodes whose only authors are models: a model wrote them, nobody has
    verified them, and no person launched it, an automatic process did
    (MICRO-SF253f, E.D. 1 Jan 2027, 09:10). Not a defect: the author is the model
    until a person verifies, and the software of the D7 keeps the trace of the
    program. An information «not verified»: ``[{node, name, node_type, models}]``.
    Read only."""
    from .resolvers import authors_of
    from .resolvers.builtin_rules import unverified_models
    out = []
    for node in getattr(graph, "nodes", []) or []:
        if getattr(node, "node_type", None) in ("author", "author_ai"):
            continue
        models = unverified_models(graph, node)
        if not models:
            continue
        try:
            said = authors_of(graph, node)
        except Exception:                             # pragma: no cover — a node outside the rule
            continue
        if set(said["authors"]) <= set(models):
            out.append({"node": node.node_id, "name": getattr(node, "name", "") or node.node_id,
                        "node_type": getattr(node, "node_type", None), "models": list(models)})
    return out


def resolve_validator(graph: Any, author_id: str):
    """The human AuthorNode that may verify, or raise.

    A person, never a model (the rule of the narrative, same function), and a
    person with an ORCID iD: the verification is a signature, and a signature
    has to be traceable to someone who can be asked about it.
    """
    from .editorial import normalize_orcid
    from .nodes.narrative_node import NarrativeError, resolve_human_author
    try:
        author = resolve_human_author(graph, author_id)
    except NarrativeError as exc:
        raise AIValidationError(str(exc)) from None
    orcid = normalize_orcid((getattr(author, "data", None) or {}).get("orcid"))
    if not orcid:
        raise AIValidationError(
            f"'{author_id}' has no ORCID iD: a verification is signed with "
            f"the person's identity (data.orcid)")
    return author


def _model_of_older_node(graph: Any, node: Any) -> Optional[str]:
    """The AuthorAINode an older node names with ``has_author`` and no mark: a
    document imported before MICRO-SMK1 (StratiMiner, a source an AI proposed for
    the proxy). None when the node is marked, or names no model."""
    if graph is None or is_ai_assisted(node) or getattr(node, "node_id", None) is None:
        return None
    from .editorial import is_model
    for edge in graph.indices.edges_by_source_type.get((node.node_id, "has_author"), ()):
        if is_model(graph.find_node_by_id(edge.edge_target)):
            return edge.edge_target
    return None


def _mark_older_node(graph: Any, node: Any) -> None:
    """A person verifies an older node with only the edge to a model (MICRO-SMK1,
    E.D. 1 Jan 2027, 13:38): the mark is written first, with the model of the edge
    and nobody as who launched it (the file does not say it), so the verification
    is that of :func:`sign_check`: who verifies becomes the author, the model a
    support, the author above does not come back."""
    model = _model_of_older_node(graph, node)
    if model is not None:
        _data(node)[AI_ASSISTED] = {"by": model}


def _becomes_author(graph: Any, node: Any, author_id: str) -> None:
    if graph is not None and is_ai_assisted(node) and graph.find_node_by_id(node.node_id) is node:
        from .data_to_nodes import sign_check
        sign_check(graph, node, author_id)


def validate_node(graph: Any, node: Any, author_id: str, *,
                  at: Optional[str] = None, auth: Any = None) -> Dict[str, Any]:
    """A person verifies an AI-assisted node: ``validated_by`` + ``validated_at``
    (+ ``validated_auth``, how the person had entered — dev27), and becomes a
    coauthor of it unless they are one already (MICRO-SF253e).

    Only AI-assisted content needs it; a node without the marker is refused
    rather than silently stamped (a verification of nothing is noise that
    reads as a statement).
    """
    from .editorial import normalize_auth, now_iso, normalize_instant
    resolve_validator(graph, author_id)
    how = normalize_auth(auth)
    _mark_older_node(graph, node)
    if not is_ai_assisted(node):
        raise AIValidationError(
            f"'{getattr(node, 'node_id', '?')}' is not AI-assisted: human "
            f"content already has an author and needs no verification")
    data = _data(node)
    data[VALIDATED_BY] = author_id
    data[VALIDATED_AT] = normalize_instant(at) if at else now_iso()
    if how:
        data["validated_auth"] = how
    else:
        data.pop("validated_auth", None)
    _becomes_author(graph, node, author_id)
    out = {VALIDATED_BY: data[VALIDATED_BY], VALIDATED_AT: data[VALIDATED_AT]}
    if how:
        out["validated_auth"] = how
    return out


def unvalidated_ai(graph: Any) -> List[Dict[str, Any]]:
    """Every node made with AI that no person has verified.

    One row per node: ``{node, name, node_type, fields, by, model,
    prompt_ref}`` — ``fields`` is None when the whole node is touched. Narrative
    blocks are not here (``api.narrative_unvalidated`` lists them): a narrative
    NODE is listed only if the node itself carries the marker.
    """
    out: List[Dict[str, Any]] = []
    for node in getattr(graph, "nodes", []) or []:
        if not is_unvalidated_ai(node):
            continue
        marker = ai_marker(node) or {}
        out.append({
            "node": node.node_id,
            "name": getattr(node, "name", "") or "",
            "node_type": getattr(node, "node_type", "") or "",
            "fields": touched_fields(node),
            "by": marker.get("by"),
            "model": marker.get("model"),
            "prompt_ref": marker.get("prompt_ref"),
        })
    return out


# ── the export view ─────────────────────────────────────────────────────────

def _get(node: Any, field: str):
    if field.startswith("data."):
        found = (getattr(node, "data", None) or {}).get(field[5:])
        return getattr(node, "definition", None) if found is None and field == "data.definition" else found
    return getattr(node, field, None)


def _set(node: Any, field: str, value: Any) -> None:
    if field.startswith("data."):
        data = _data(node)
        if field == "data.definition" and getattr(node, "definition", None) is not None:
            node.definition = value         # a unit keeps it beside its data
            if field[5:] not in data:
                return
        if value is None:
            data.pop(field[5:], None)
        else:
            data[field[5:]] = value
        return
    try:
        setattr(node, field, value)
    except AttributeError:
        pass


def _flag(value: Any) -> Any:
    if isinstance(value, str) and value and not value.startswith(UNVALIDATED_MARK):
        return f"{UNVALIDATED_MARK} {value}"
    return value


def strip_mark(value: Any) -> Tuple[Any, bool]:
    """``(value without a leading mark, whether it had one)`` — for the readers
    of a forced export, so an unvalidated value re-imported is not laundered
    into a human one."""
    if isinstance(value, str) and value.startswith(UNVALIDATED_MARK):
        return value[len(UNVALIDATED_MARK):].lstrip(), True
    return value, False


def export_view(graph: Any, *, include_unvalidated: bool = False
                ) -> Tuple[Any, List[Dict[str, Any]]]:
    """``(graph to export, rows left out or flagged)``.

    Nothing to withhold → the graph itself, untouched. Otherwise a deep copy:

    * default — a whole-node row: the node and every edge touching it are
      absent; a ``fields`` row: those fields are emptied (``name`` keeps the
      id, so the node stays addressable);
    * ``include_unvalidated=True`` — nothing is removed and every touched text
      field starts with :data:`UNVALIDATED_MARK` («⚠︎»).

    The rows are :func:`unvalidated_ai`'s, so an interface can show before
    exporting what will be missing (or marked).
    """
    rows = unvalidated_ai(graph)
    if not rows:
        return graph, []
    view = copy.deepcopy(graph)
    by_id = {n.node_id: n for n in view.nodes}
    gone = set()
    for row in rows:
        node = by_id.get(row["node"])
        if node is None:
            continue
        fields = row["fields"]
        if include_unvalidated:
            targets = fields or [f for f in _WHOLE_NODE_TEXT_FIELDS
                                 if isinstance(_get(node, f), str) and _get(node, f)]
            for f in targets or ["name"]:
                _set(node, f, _flag(_get(node, f)))
            continue
        if fields is None:
            gone.add(node.node_id)
            continue
        for f in fields:
            _set(node, f, node.node_id if f == "name" else
                 (None if f.startswith("data.") else ""))
    if gone:
        view.nodes = [n for n in view.nodes if n.node_id not in gone]
        view.edges = [e for e in view.edges
                      if e.edge_source not in gone and e.edge_target not in gone]
        if hasattr(view, "_indices_dirty"):
            view._indices_dirty = True
    return view, rows


def unflag_node(node: Any) -> bool:
    """Take the leading mark off the fields of an AI-assisted node read back
    from a forced export. The marker already came back on its own (RDF: the
    em:ai* triples), so the mark on the text is redundant there and would
    otherwise be exported twice. Returns whether anything changed."""
    if not is_ai_assisted(node):
        return False
    changed = False
    for f in (touched_fields(node) or list(_WHOLE_NODE_TEXT_FIELDS) + ["name"]):
        clean, marked = strip_mark(_get(node, f))
        if marked:
            _set(node, f, clean)
            changed = True
    return changed


# ── what waits for a person: AI, a review asked for, a translation to realign ─
#
# E.D. 2026-10-01 («Le traduzioni»): ONE vocabulary for what a person still has
# to look at. AI content is unverified until ``validated_by``; a person who
# translates by hand may ask for a review (``data.review_requested``, «da
# rivedere») and the same ``validated_by`` closes it; a translation whose
# original changed is «da riallineare», and no signature closes that — only a
# new translation of the new text does.

REVIEW_REQUESTED = "review_requested"

#: the reasons, in the order an interface lists them
REASON_AI = "ai"
REASON_REVIEW = "review_requested"
REASON_STALE = "stale"
REASONS = (REASON_AI, REASON_REVIEW, REASON_STALE)


def review_requested(node: Any) -> bool:
    data = getattr(node, "data", None) or {}
    return bool(isinstance(data, dict) and data.get(REVIEW_REQUESTED))


def needs_review(node: Any, graph: Any = None) -> List[str]:
    """Why ``node`` waits for a person — ``[]`` when it does not.

    * ``ai`` — made with AI and nobody verified it (:func:`is_unvalidated_ai`);
    * ``review_requested`` — its author asked for a review and nobody has
      signed it yet;
    * ``stale`` — a translation whose original is no longer the text that was
      translated (needs ``graph``, where the original is; without it the reason
      cannot be measured and is not claimed).

    The same function for every node: a translation is a node like the others,
    and an AI-made unit has nothing to realign.

    A translation that a newer one REALIGNED (``was_revision_of``, dev27) waits
    for nobody: it is history, kept with its author and its verification."""
    if graph is not None and getattr(node, "node_type", None) == "translation":
        from .translation import is_superseded
        if is_superseded(graph, node):
            return []
    reasons: List[str] = []
    if is_unvalidated_ai(node):
        reasons.append(REASON_AI)
    if review_requested(node) and not is_validated(node):
        reasons.append(REASON_REVIEW)
    if graph is not None and getattr(node, "node_type", None) == "translation":
        from .translation import is_stale
        if is_stale(graph, node):
            reasons.append(REASON_STALE)
    return reasons


def to_review(graph: Any) -> List[Dict[str, Any]]:
    """Everything that waits for a person, and why.

    One row per node: ``{node, name, node_type, reasons}``, plus — for a
    translation — ``of`` (the translated node), ``field``, ``lang``, ``method``,
    and for AI ``by`` / ``model`` as :func:`unvalidated_ai` gives them. The
    verified content is not here; who verified it is on the node
    (``validated_by``, ``validated_at``)."""
    out: List[Dict[str, Any]] = []
    for node in getattr(graph, "nodes", []) or []:
        reasons = needs_review(node, graph)
        if not reasons:
            continue
        row: Dict[str, Any] = {
            "node": node.node_id,
            "name": getattr(node, "name", "") or "",
            "node_type": getattr(node, "node_type", "") or "",
            "reasons": reasons,
        }
        if REASON_AI in reasons:
            marker = ai_marker(node) or {}
            row["by"] = marker.get("by")
            row["model"] = marker.get("model")
        if getattr(node, "node_type", None) == "translation":
            from .translation import original_of
            data = getattr(node, "data", None) or {}
            original = original_of(graph, node)
            row["of"] = getattr(original, "node_id", None)
            row["field"] = data.get("field")
            row["lang"] = data.get("lang")
            row["method"] = data.get("method")
        out.append(row)
    return out


def verify(graph: Any, node: Any, author_id: str, *,
           at: Optional[str] = None, auth: Any = None) -> Dict[str, Any]:
    """A person signs what waited for them: AI content OR a requested review.

    The same signature as :func:`validate_node` (``validated_by`` = a human
    AuthorNode with an ORCID iD, ``validated_at``) and the same refusal of a
    node that waits for nothing. ``review_requested`` stays written: it says
    the review was asked for, and ``validated_by`` says it was done and by whom.
    A stale translation is not cleared by a signature (see :func:`needs_review`).
    An older node with the edge to a model and no mark (imported before
    MICRO-SMK1) is verified as a text of that model, not refused.

    ``auth`` — how the signer had entered (dev27, *l'accesso sul campo*):
    ``"orcid"`` or ``{"mode": "node_password", "attested_by": <node>}``,
    written as ``validated_auth`` beside ``validated_by``
    (:func:`s3dgraphy.editorial.normalize_auth`).
    """
    from .editorial import normalize_auth, now_iso, normalize_instant
    resolve_validator(graph, author_id)
    how = normalize_auth(auth)
    _mark_older_node(graph, node)
    if not (is_ai_assisted(node) or review_requested(node)):
        raise AIValidationError(
            f"'{getattr(node, 'node_id', '?')}' waits for no verification: it is "
            f"neither AI-assisted nor marked «da rivedere»")
    data = _data(node)
    data[VALIDATED_BY] = author_id
    data[VALIDATED_AT] = normalize_instant(at) if at else now_iso()
    if how:
        data["validated_auth"] = how
    else:
        data.pop("validated_auth", None)
    _becomes_author(graph, node, author_id)
    out = {VALIDATED_BY: data[VALIDATED_BY], VALIDATED_AT: data[VALIDATED_AT]}
    if how:
        out["validated_auth"] = how
    return out
