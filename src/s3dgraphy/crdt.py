"""P4.1 — the algebra that makes async and real-time the same thing.

The thesis (design note `EM_design_P4_realtime-collaborazione.md`): co-editing
does not need a NEW mechanism, it needs P3's dated merge promoted to a **CRDT**.
One model — operations keyed by UUID, tombstones, LWW-per-field with the
editorial stamps as clocks — answers BOTH "integrate later" (offline) and "we
are typing at the same time" (live). Async and real-time become the same thing
at two latencies.

This module is **only the algebra**: no server, no socket, no UI. It is provable
on a table — apply two op-logs in opposite orders and compare the digests — and
that is the whole point of doing it first.

Three pieces:

**Clocks.** ``(ts, author)`` — the editorial stamps EM already writes
(AUDIT1). Comparison is by instant, then by author, lexicographically smaller
first. The tie-break is arbitrary and DECLARED (``tie-author``); what it must
never be is "whichever I saw last", because then two people merging the same two
files get different projects and no way to tell. The SAME clock on two different
values (one hand, one instant: a connector's batch, a burst of renames) is
settled by the value itself (``tie-value``, :func:`tie_rank`) — measured on 12
Oct 2026, it used to be settled by arrival, and two copies kept two names.

**Tombstones.** A deletion is not an absence, it is a mark: ``data.removed =
{ts, by}``, inline, keeping the id. Views hide it; the merge SEES it. Without
this, delete-vs-edit silently resurrects the dead — two people, one deletes, one
edits, and the deletion evaporates because "absent" and "not yet known" look
identical.

**LWW-per-field.** A node is not one register but one per field. A changes the
description while B changes the dating: different fields, **both kept**. Same
field: the newer clock wins and the loser is REPORTED (it becomes awareness in
P4.3, not an error to resolve by hand). Field clocks are written LAZILY — only
where two versions actually diverged — so a node nobody fought over stays as
light as it was.

The unit of exchange is the **em.json node payload** (``{id, node_type, name,
description, data}``), which is also what `container.ts` works on: one shape, two
languages, and the canonical digest as the oracle that they agree.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ── what is NOT content ──────────────────────────────────────────────────────
#
# The editorial stamps, the field clocks and the tombstone all live in `data`
# because that is where a node's metadata travels — but they are ABOUT the
# content, not part of it. Comparing them as content would make a merge report a
# conflict on "when you saved", which is noise, and would let a clock look like
# an edit.

#: The four editorial stamps (AUDIT1).
STAMP_KEYS = ("created_by", "created_at", "modified_by", "modified_at")
#: Where the lazy per-field clocks live.
FIELD_CLOCKS_KEY = "field_clocks"
#: Where the tombstone lives.
REMOVED_KEY = "removed"
#: Everything in `data` that is metadata rather than content.
META_KEYS = set(STAMP_KEYS) | {FIELD_CLOCKS_KEY, REMOVED_KEY, "em_volatile_aux"}

#: The closed set of operations. An op outside this is refused BY NAME — the
#: difference between "I do not do that" and a silent no-op.
OPS = ("add_node", "update_field", "remove_node", "add_edge", "remove_edge")

#: Why one side won a field.
#:
#: ``newer``       — its clock is later.
#: ``tie-author``  — same instant; the smaller author id decided, and says so.
#: ``unstamped``   — neither side carries a clock, so the DATE DID NOT DECIDE.
#:                   The incoming value is kept (P3's behaviour) and the reason
#:                   exists so nobody reads that as a judgement.
#: ``resurrected`` — an edit later than a deletion brought the node back.
#: ``tie-explicit``— same instant, same author, and only ONE side carries the
#:                   field's own clock (the other is dated by its node's stamp):
#:                   the field's own clock wins — a field is written on a node
#:                   that is already there.
#: ``tie-value``   — same instant, same author, both clocks the field's own, two
#:                   different values: the greater :func:`tie_rank` wins. Not a
#:                   judgement — the one choice every copy makes whatever order
#:                   the two arrive in.
FIELD_REASONS = ("newer", "tie-author", "unstamped", "resurrected",
                 "tie-explicit", "tie-value")


# ── clocks ───────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Clock:
    """When something was said, and by whom. ``ts=None`` means unstamped."""

    ts: Optional[str] = None
    by: Optional[str] = None

    @property
    def stamped(self) -> bool:
        return bool(self.ts)

    def as_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        if self.ts:
            out["ts"] = self.ts
        if self.by:
            out["by"] = self.by
        return out

    @staticmethod
    def from_dict(raw: Any) -> "Clock":
        if not isinstance(raw, dict):
            return Clock()
        return Clock(ts=(str(raw["ts"]) if raw.get("ts") else None),
                     by=(str(raw["by"]) if raw.get("by") else None))


def _instant(ts: Optional[str]) -> Optional[float]:
    """An ISO-8601 stamp as a comparable epoch, or None.

    Naive stamps read as UTC rather than being refused: they are the ordinary
    output of a tool that did not think about zones, and treating them as
    unstamped would throw away real ordering.
    """
    if not ts:
        return None
    try:
        parsed = datetime.fromisoformat(str(ts).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def compare_clocks(a: Clock, b: Clock) -> Tuple[int, str]:
    """``(-1|0|1, reason)`` — is `a` older, the same, or newer than `b`?

    ``0`` means the two clocks are the SAME clock, which is what makes an
    operation idempotent: re-applying it is neither a win nor a loss, so nothing
    moves.
    """
    ia, ib = _instant(a.ts), _instant(b.ts)
    if ia is None and ib is None:
        return 0, "unstamped"
    # ONE side stamped: it wins, but the reason stays `unstamped` because the
    # date did not fully decide — a known instant beats an unknown one, and
    # calling that "newer" would claim we know something we do not. (P3's rule,
    # kept: an absent stamp is unknown, not older.)
    if ia is None:
        return -1, "unstamped"
    if ib is None:
        return 1, "unstamped"
    if ia > ib:
        return 1, "newer"
    if ia < ib:
        return -1, "newer"
    # same instant: an author that exists beats one that does not, and between
    # two that exist the smaller id wins. Arbitrary, stable, and declared.
    ka, kb = a.by or "", b.by or ""
    if ka == kb:
        return 0, "tie-author"
    if not ka:
        return -1, "tie-author"
    if not kb:
        return 1, "tie-author"
    return (1, "tie-author") if ka < kb else (-1, "tie-author")


def editorial_clock(clock: Clock) -> Clock:
    """The clock as an EDITORIAL stamp records it: at the second.

    Two precisions, one decision (E.D., 12 Oct 2026): the clock of an operation
    (``op.ts``, ``field_clocks``, tombstones) is to the millisecond, because it
    orders two hands; ``created_at`` / ``modified_at`` stay at the second
    (:func:`s3dgraphy.editorial.now_iso`). Every stamp the CRDT writes from an
    op's clock goes through here, and is compared at the second too — so two
    hands in one second settle the stamp by the declared ``tie-author``, not by
    arrival."""
    if not clock.stamped:
        return clock
    from .editorial import normalize_instant
    return Clock(ts=normalize_instant(clock.ts), by=clock.by)


def clock_order(a: Clock, b: Clock) -> int:
    """Just the ordering of two clocks (-1 / 0 / 1), without the reason."""
    return compare_clocks(a, b)[0]


def newer(a: Clock, b: Clock) -> Clock:
    order = clock_order(a, b)
    if order == 0:
        # the same instant may be spelt two ways ("…:00Z", "…:00.000Z": a clock
        # at the second and one at the millisecond): ONE spelling, whichever
        # side is asked, or two copies differ by bytes nobody wrote
        return a if (a.ts or "", a.by or "") >= (b.ts or "", b.by or "") else b
    return a if order > 0 else b


# ── reading a payload ────────────────────────────────────────────────────────

def node_stamp(payload: Dict[str, Any]) -> Clock:
    """The node's own clock: its last hand, or its creation if never edited.

    This is the DEFAULT clock of every field — which is what keeps light nodes
    light. A per-field clock is only introduced where two versions disagree.
    """
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    if data.get("modified_at"):
        return Clock(str(data["modified_at"]), data.get("modified_by"))
    if data.get("created_at"):
        return Clock(str(data["created_at"]), data.get("created_by"))
    return Clock()


def creation_stamp(payload: Dict[str, Any]) -> Clock:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    if data.get("created_at"):
        return Clock(str(data["created_at"]), data.get("created_by"))
    return Clock()


def field_clock(payload: Dict[str, Any], field_name: str) -> Clock:
    """The clock of ONE field. Its own when it has one — and the fallback is the
    hinge on which field-level merging actually turns.

    Two fallbacks, and the difference between them is what makes this work:

    * the node records NO field clocks → it is a node from a tool that does not
      keep them (or one nobody has edited since). The best we know about every
      field is the node's last hand, so that is what answers.
    * the node records SOME field clocks → the tool that wrote it records a clock
      for every field it writes. A field WITHOUT one has therefore not been
      touched since the node was made, and dating it by the node's last
      modification would let an edit somebody else made to a DIFFERENT field
      overwrite this one. So it falls back to the CREATION.

    That second rule is the contract this module asks of editors: *if you write a
    field, stamp it* (`api.stamp_field`, or send an `update_field`). Stamping
    some fields and not others would mis-date the unstamped ones.
    """
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    clocks = data.get(FIELD_CLOCKS_KEY)
    # the two fallbacks are editorial stamps, so they are read at the second
    # (`editorial_clock`) — as the CRDT writes them since 12 Oct 2026, and also
    # when an older tool wrote one with its milliseconds
    if isinstance(clocks, dict):
        if field_name in clocks:
            return Clock.from_dict(clocks[field_name])
        if clocks:
            born = creation_stamp(payload)
            if born.stamped and not _is_graph_name(payload, field_name):
                return editorial_clock(born)
    if _is_graph_name(payload, field_name):
        # MICRO-GN1: making the node of the graph is not naming the graph (it
        # is born «Graph», or with a copy of the header). Dated by its birth,
        # that word would beat a name somebody gave a moment before
        return Clock()
    return editorial_clock(node_stamp(payload))


def _is_graph_name(payload: Dict[str, Any], field_name: str) -> bool:
    return field_name == "name" and payload.get("node_type") == "graph"


def is_stale_copy(payload: Dict[str, Any], field_name: str) -> bool:
    """Does this side hold the field only because it copied it?

    True when the payload records field clocks but not for THIS field: the
    editor stamps what it writes, so an unstamped field is one this side never
    touched. It matters for the report, not for the result — losing a value you
    never edited is not a loss, and reporting it would fill the awareness feed
    with "your stale copy was replaced", which is how a feed stops being read.
    """
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    clocks = data.get(FIELD_CLOCKS_KEY)
    return bool(isinstance(clocks, dict) and clocks and field_name not in clocks)


def clock_source(payload: Dict[str, Any], field_name: str) -> str:
    """WHICH clock answered for a field — kept in the report because "your value
    lost to a per-field clock" and "…to the node's last-hand stamp" are different
    situations, and a reader can tell them apart only if we say."""
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    clocks = data.get(FIELD_CLOCKS_KEY)
    if isinstance(clocks, dict) and field_name in clocks:
        return "field_clock"
    if data.get("modified_at"):
        return "modified_at"
    if data.get("created_at"):
        return "created_at"
    return "none"


def tombstone(payload: Dict[str, Any]) -> Optional[Clock]:
    """The deletion mark, or None. Presence is decided in `is_removed`."""
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    raw = data.get(REMOVED_KEY)
    if not isinstance(raw, dict):
        return None
    return Clock.from_dict(raw)


def is_removed(payload: Dict[str, Any]) -> bool:
    """Is this node deleted AS OF ITS OWN STATE?

    A tombstone that is older than an edit on the same node is not a deletion
    any more — somebody wrote after somebody deleted, and the later hand wins.
    Deciding this here (rather than "has a removed key") is what makes the
    resurrection deliberate instead of accidental.
    """
    mark = tombstone(payload)
    if mark is None:
        return False
    # a field REMOVAL is an edit like any other: somebody acted on this node
    for name in known_fields(payload):
        if clock_order(field_clock(payload, name), mark) > 0:
            return False
    return True


def content_fields(payload: Dict[str, Any]) -> List[str]:
    """The addressable content fields of a payload, in a stable order.

    ``name`` / ``description`` at the top, then ``data.<key>`` for everything
    that is not metadata. `id` and `node_type` are NOT fields: they are the
    identity, and a CRDT that lets two peers race on identity has no identity.
    """
    out: List[str] = []
    for key in ("name", "description"):
        if key in payload:
            out.append(key)
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    for key in sorted(data):
        if key not in META_KEYS:
            out.append(f"data.{key}")
    return out


def field_tombstone(payload: Dict[str, Any], field_name: str) -> Optional[Clock]:
    """The removal mark of ONE field, or None (P4.1b).

    Same shape as the node's tombstone, one level down: the clock entry carries
    ``removed: true``. The KEY stays — that is the whole point. An emptied field
    that simply vanished would be indistinguishable, on the other side, from a
    field that was never there, and the merge would hand it back.
    """
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    clocks = data.get(FIELD_CLOCKS_KEY)
    if not isinstance(clocks, dict):
        return None
    raw = clocks.get(field_name)
    if isinstance(raw, dict) and raw.get(REMOVED_KEY):
        return Clock.from_dict(raw)
    return None


def known_fields(payload: Dict[str, Any]) -> List[str]:
    """Every field this side KNOWS ABOUT: the ones with a value, plus the ones
    it has deliberately emptied.

    The distinction `content_fields` cannot make: a removed field has no value,
    so it is invisible to a view — and it must still be visible to the merge, or
    the removal is forgotten the first time the two sides meet.
    """
    out = list(content_fields(payload))
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    clocks = data.get(FIELD_CLOCKS_KEY)
    if isinstance(clocks, dict):
        for name, raw in clocks.items():
            if isinstance(raw, dict) and raw.get(REMOVED_KEY) and name not in out:
                out.append(name)
    return out


#: Keys the em.json exporter lifts from the CLASS, not from an author (`symbol`,
#: `label`). They are the same on every node of a type, so they are never a
#: conflict — and they must not be reported as "somebody wrote this without
#: stamping it", because nobody wrote them at all.
DERIVED_KEYS = {"data.symbol", "data.label"}


def unstamped_fields(payload: Dict[str, Any]) -> List[str]:
    """Fields that carry a value and no clock, on a node that stamps its fields.

    The DIAGNOSTIC behind the P4.1b contract — "the act of writing a field IS the
    act of stamping it". On a node that records clocks, a field without one is
    dated at the node's CREATION by the reader (P4.1's fallback), which is right
    for a value the constructor set and never touched, and WRONG for one an edit
    path wrote without going through `set_field`: that write is silently
    back-dated, and the next merge loses it.

    Being honest about what this can and cannot see: it reads a state, so it
    cannot tell the two apart. The exact guard belongs where a write happens —
    the caller knows which field it just changed (EMStudio's store does this in
    dev). Here: everything that WOULD be dated at creation, so a human can look.
    Empty on a node from a tool that keeps no clocks — that is the lazy fallback,
    not a bug.
    """
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    clocks = data.get(FIELD_CLOCKS_KEY)
    if not isinstance(clocks, dict) or not clocks:
        return []
    return [name for name in content_fields(payload)
            if name not in clocks and name not in DERIVED_KEYS]


def get_field(payload: Dict[str, Any], field_name: str) -> Any:
    if field_name.startswith("data."):
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        return data.get(field_name[5:])
    return payload.get(field_name)


def set_field(payload: Dict[str, Any], field_name: str, value: Any) -> None:
    if field_name.startswith("data."):
        data = payload.setdefault("data", {})
        if value is None:
            data.pop(field_name[5:], None)
        else:
            data[field_name[5:]] = value
        return
    if value is None:
        payload.pop(field_name, None)
    else:
        payload[field_name] = value


def set_field_clock(payload: Dict[str, Any], field_name: str, clock: Clock,
                    *, removed: bool = False) -> None:
    """Record a field's clock — LAZILY, and only when it says something.

    An unstamped clock is not written: an empty record would claim knowledge of
    when a value was set, and the node stamp already answers that question for
    everything nobody fought over.

    `removed=True` writes the FIELD TOMBSTONE (P4.1b): same entry, plus the mark.
    One place for "when was this field last touched", whether the touch was a
    value or an emptying — so the merge has one thing to compare.
    """
    if not clock.stamped:
        return
    data = payload.setdefault("data", {})
    clocks = data.setdefault(FIELD_CLOCKS_KEY, {})
    entry = clock.as_dict()
    if removed:
        entry[REMOVED_KEY] = True
    clocks[field_name] = entry


def write_field(payload: Dict[str, Any], field_name: str, value: Any,
                clock: Clock) -> None:
    """Write a field AND its clock, in one act (P4.1b).

    The cure for "remember to stamp what you write" is not discipline, it is
    making the mistake impossible: there is one function, and it does both. A
    value written without its clock is back-dated to whenever the node was last
    saved, which quietly loses somebody's edit at the next merge.
    """
    set_field(payload, field_name, value)
    # writing a value UNDOES a previous emptying: the field is back, and the
    # clock says when — the same rule as a node coming back from a tombstone
    set_field_clock(payload, field_name, clock)


def clear_field(payload: Dict[str, Any], field_name: str, clock: Clock) -> None:
    """Empty a field: drop the value, keep the KEY as a tombstone (P4.1b).

    Emptying is an ACT, and it has to travel as one. Without the mark the other
    side sees a field it has and I do not, keeps its own (P4.1's rule: absence is
    not deletion) and hands the value back — which is right for a field I never
    had, and wrong for one I deliberately emptied. The two cases are only
    distinguishable if the deliberate one leaves something behind.
    """
    set_field(payload, field_name, None)
    set_field_clock(payload, field_name, clock, removed=True)


def canonical(value: Any) -> str:
    """The canonical JSON of a value — the same bytes `container.ts` produces.

    Used to tell "the same value" from "a different value" without caring how a
    dict was typed. Sorted keys and compact separators, exactly as
    `content_digest` does, because the two must agree about what equality is.
    """
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)


def tie_rank(value: Any, removed: bool = False) -> Tuple[int, bytes]:
    """Where a field's state stands when two states carry the SAME clock.

    The rule of ``tie-value``: the greater rank wins. An emptying ranks BELOW
    every value (at the same instant a value is kept rather than lost); values
    rank by the UTF-8 bytes of their :func:`canonical` JSON, which is code-point
    order. A twin in another language must compare code points too — not
    UTF-16 units, which order an emoji before ``"\\uffff"``."""
    if removed:
        return (0, b"")
    return (1, canonical(value).encode("utf-8"))


def _settle_tie(mine: Dict[str, Any], theirs: Dict[str, Any], name: str,
                v_mine: Any, v_theirs: Any, mine_gone: bool,
                theirs_gone: bool) -> Tuple[str, str]:
    """``(winning side, reason)`` for two different states of one field under
    the SAME clock (instant and author): ``tie-explicit``, else ``tie-value``."""
    explicit_mine = clock_source(mine, name) == "field_clock"
    explicit_theirs = clock_source(theirs, name) == "field_clock"
    if explicit_mine != explicit_theirs:
        return ("mine" if explicit_mine else "theirs"), "tie-explicit"
    return ("mine" if tie_rank(v_mine, mine_gone) > tie_rank(v_theirs, theirs_gone)
            else "theirs"), "tie-value"


# ── the report ───────────────────────────────────────────────────────────────

@dataclass
class FieldOutcome:
    """One field two people wrote, and how it was settled.

    In P3 this was a node-level "conflict". With per-field resolution it is an
    OUTCOME: usually nothing was lost (different fields), and when something was,
    this says exactly which field and whose value it was. In P4.3 the list
    becomes the awareness feed — "B overwrote your description" — rather than a
    queue of errors.
    """

    node_id: str
    field: str
    reason: str
    winner: Dict[str, Any] = field(default_factory=dict)
    loser: Dict[str, Any] = field(default_factory=dict)
    loser_value: Any = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "field": self.field,
            "reason": self.reason,
            "winner": dict(self.winner),
            "loser": dict(self.loser),
            "loser_value": self.loser_value,
        }


@dataclass
class MergeOutcome:
    """The merged payload plus what had to be decided to get there."""

    payload: Dict[str, Any]
    fields: List[FieldOutcome] = field(default_factory=list)
    removed: bool = False
    resurrected: bool = False


# ── the core: merge two versions of the same node ────────────────────────────

def merge_payloads(mine: Dict[str, Any], theirs: Dict[str, Any]) -> MergeOutcome:
    """OR-Set presence + LWW-per-field, deterministic and commutative.

    Deterministic: every decision is a clock comparison with an explicit
    tie-break, so the result does not depend on which side is called `mine`.
    Commutative: therefore merging A into B and B into A land on the same
    payload — which is the property the whole design rests on, and the one the
    tests measure with the canonical digest.
    """
    node_id = str(mine.get("id") or theirs.get("id") or "")
    merged: Dict[str, Any] = {
        "id": node_id,
        # identity is not a register: a type is decided when the node is made.
        # An EM type beats a CIDOC class (promotion is one-way, MICRO-PT73).
        # Otherwise, if the two disagree, the newer node stamp decides — and nothing else in
        # this module lets identity race. Under the same stamp the greater type
        # name decides, so that the answer does not depend on which side is mine.
        "node_type": _merge_type(mine, theirs),
    }
    outcome = MergeOutcome(payload=merged)

    # ── fields ───────────────────────────────────────────────────────────────
    # `known_fields`, not `content_fields`: a field somebody EMPTIED has no value
    # and must still take part, or the emptying is forgotten the first time the
    # two sides meet.
    names = list(dict.fromkeys(known_fields(mine) + known_fields(theirs)))
    winning_clocks: Dict[str, Clock] = {}
    for name in names:
        mine_knows = name in known_fields(mine)
        theirs_knows = name in known_fields(theirs)
        mine_gone = field_tombstone(mine, name) is not None
        theirs_gone = field_tombstone(theirs, name) is not None
        v_mine, v_theirs = get_field(mine, name), get_field(theirs, name)
        c_mine = field_clock(mine, name) if mine_knows else Clock()
        c_theirs = field_clock(theirs, name) if theirs_knows else Clock()

        def land(side_payload, value, clock, gone):
            """Put one side's state (a value, or an emptying) into the result."""
            if gone:
                clear_field(merged, name, clock)
            else:
                set_field(merged, name, value)
            winning_clocks[name] = clock

        # ONE side knows the field: its state lands, whatever that state is.
        # A removal is a state — it does not lose to an absence.
        if not mine_knows:
            land(theirs, v_theirs, c_theirs, theirs_gone)
            continue
        if not theirs_knows:
            land(mine, v_mine, c_mine, mine_gone)
            continue
        # both know it, and say the same thing
        if mine_gone and theirs_gone:
            clear_field(merged, name, newer(c_mine, c_theirs))
            winning_clocks[name] = newer(c_mine, c_theirs)
            continue
        if (not mine_gone and not theirs_gone
                and canonical(v_mine) == canonical(v_theirs)):
            # the same value said twice is not a decision — keep the newer clock
            # so a later merge knows how fresh this field is
            set_field(merged, name, v_mine)
            winning_clocks[name] = newer(c_mine, c_theirs)
            continue

        order, reason = compare_clocks(c_mine, c_theirs)
        if order == 0 and reason == "unstamped":
            # the date did not decide: the incoming state is kept, as it always
            # was, and the reason says the choice was not a judgement
            win_side = "theirs"
            if _is_graph_name(mine, name) and not mine_gone and not theirs_gone:
                # MICRO-GN1: two births of the node of one graph. A real name
                # over a placeholder, then the greater: the same in every copy
                from .graph_names import is_placeholder
                win_side = ("mine" if (not is_placeholder(v_mine), tie_rank(v_mine))
                            > (not is_placeholder(v_theirs), tie_rank(v_theirs)) else "theirs")
        elif order == 0:
            # the SAME clock on two different states: the state decides, so
            # that the result does not depend on which side is `mine`
            win_side, reason = _settle_tie(mine, theirs, name, v_mine, v_theirs,
                                           mine_gone, theirs_gone)
        elif order > 0:
            win_side = "mine"
        else:
            win_side = "theirs"
        win_clock = c_mine if win_side == "mine" else c_theirs
        lose_clock = c_theirs if win_side == "mine" else c_mine
        win_value = v_mine if win_side == "mine" else v_theirs
        lose_value = v_theirs if win_side == "mine" else v_mine
        win_gone = mine_gone if win_side == "mine" else theirs_gone
        lose_gone = theirs_gone if win_side == "mine" else mine_gone
        win_payload = mine if win_side == "mine" else theirs
        lose_payload = theirs if win_side == "mine" else mine

        land(win_payload, win_value, win_clock, win_gone)
        # a field that was emptied and is now written again (or the reverse) is a
        # RESURRECTION at field level — the same event the node has, one level
        # down, and it is reported rather than done quietly
        if lose_gone and not win_gone:
            reason = "resurrected"
        if is_stale_copy(lose_payload, name) and not is_stale_copy(win_payload, name):
            # the loser never wrote this field: nothing of theirs was lost
            continue
        outcome.fields.append(FieldOutcome(
            node_id=node_id, field=name, reason=reason,
            winner={"by": win_clock.by, "at": win_clock.ts,
                    "stamp": clock_source(win_payload, name), "side": win_side,
                    "removed": win_gone},
            loser={"by": lose_clock.by, "at": lose_clock.ts,
                   "stamp": clock_source(lose_payload, name),
                   "side": "theirs" if win_side == "mine" else "mine",
                   "removed": lose_gone},
            loser_value=lose_value,
        ))

    # field clocks that either side already carried must survive the merge, or a
    # third merge would fall back to the node stamp and could flip a field back
    for src in (mine, theirs):
        data = src.get("data") if isinstance(src.get("data"), dict) else {}
        for name, raw in (data.get(FIELD_CLOCKS_KEY) or {}).items():
            if name in winning_clocks and clock_order(
                    Clock.from_dict(raw), winning_clocks[name]) == 0:
                # …WITHOUT losing the removal mark: re-writing a plain clock over
                # a field tombstone would quietly bring the field back
                set_field_clock(merged, name, winning_clocks[name],
                                removed=field_tombstone(merged, name) is not None)

    # ── what the format does not name (MICRO-EXT1) ───────────────────────────
    # a key of an extension beside id/type/name/description/data: no clock
    # dates it, so it settles as an edge's declarations do, commutatively
    _merge_declared(merged, {k: v for k, v in _extra_keys(mine, _NODE_KEYS).items()})
    _merge_declared(merged, {k: v for k, v in _extra_keys(theirs, _NODE_KEYS).items()})

    # ── the stamps ───────────────────────────────────────────────────────────
    # created = the EARLIER creation (a thing is made once, by the first hand);
    # modified = the LATEST clock anywhere on the node, which is what "last hand"
    # means once fields have their own clocks.
    _merge_creation(merged, mine, theirs)
    last = Clock()
    for clock in list(winning_clocks.values()) + [node_stamp(mine), node_stamp(theirs)]:
        # at the second, like every stamp an op leaves (`_stamp_payload`)
        last = newer(last, editorial_clock(clock))
    if last.stamped:
        data = merged.setdefault("data", {})
        data["modified_at"] = last.ts
        if last.by:
            data["modified_by"] = last.by

    # ── presence (OR-Set) ────────────────────────────────────────────────────
    marks = [m for m in (tombstone(mine), tombstone(theirs)) if m is not None]
    if marks:
        mark = marks[0] if len(marks) == 1 else newer(marks[0], marks[1])
        beaten_by = None
        for name, clock in winning_clocks.items():
            if clock_order(clock, mark) > 0:
                beaten_by = (name, clock)
                break
        if beaten_by is None:
            merged.setdefault("data", {})[REMOVED_KEY] = mark.as_dict()
            outcome.removed = True
        else:
            # an edit later than the deletion: the node comes back, and the
            # deletion does NOT linger as a mark nobody can see the effect of
            merged.get("data", {}).pop(REMOVED_KEY, None)
            outcome.resurrected = True
            name, clock = beaten_by
            outcome.fields.append(FieldOutcome(
                node_id=node_id, field=name, reason="resurrected",
                winner={"by": clock.by, "at": clock.ts, "side": "edit"},
                loser={"by": mark.by, "at": mark.ts, "side": "delete"},
                loser_value=None,
            ))
    return outcome


#: The keys the format gives a node and an edge. Any other belongs to whoever
#: wrote it (an extension) and is kept: same sets as :mod:`s3dgraphy.foreign`.
_NODE_KEYS = frozenset({"id", "node_type", "name", "description", "data"})
_EDGE_KEYS = frozenset({"id", "edge_type", "source", "target", "attributes"})

#: Where an ``add_edge`` op carries the keys of its edge outside ``_EDGE_KEYS``
#: (an op's own keys — ts, author, room… — cannot be told from them otherwise).
EDGE_EXTRA_KEY = "extra"


def _extra_keys(raw: Any, known: Iterable[str]) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    return {k: raw[k] for k in sorted(raw) if k not in known}


def _is_ontology_class(node_type: Any) -> bool:
    """A type spelt ``<prefix>:<local>`` (``crm:E21_Person``) is the class of a
    CIDOC entity; an EM type never carries a colon. Pure on purpose: the room
    decides without the registry, and the TS twin does the same."""
    return isinstance(node_type, str) and ":" in node_type


def _merge_type(mine: Dict[str, Any], theirs: Dict[str, Any]) -> Any:
    a, b = mine.get("node_type"), theirs.get("node_type")
    if not a or not b:
        return a or b
    # MICRO-PT73 (E.D., 19 Dec 2026): promotion goes ONE way, CIDOC entity → EM
    # type, never back — so an EM type wins over a CIDOC class whatever the
    # clocks say (commutative by construction, no new field). A «demotion» is
    # made by removing and re-creating the node, never by a type edit.
    if _is_ontology_class(a) != _is_ontology_class(b):
        return b if _is_ontology_class(a) else a
    order = clock_order(node_stamp(theirs), node_stamp(mine))
    if order == 0:
        return max(str(a), str(b))
    return b if order > 0 else a


def _merge_creation(merged: Dict[str, Any], mine: Dict[str, Any],
                    theirs: Dict[str, Any]) -> None:
    def creation(payload: Dict[str, Any]) -> Clock:
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        if data.get("created_at"):
            return Clock(str(data["created_at"]), data.get("created_by"))
        return Clock()

    a, b = creation(mine), creation(theirs)
    if not a.stamped and not b.stamped:
        return
    if not b.stamped:
        first = a
    elif not a.stamped:
        first = b
    else:
        order = clock_order(a, b)
        # the earlier creation; under one clock, the one spelling `newer` picks
        first = newer(a, b) if order == 0 else (a if order < 0 else b)
    data = merged.setdefault("data", {})
    data["created_at"] = first.ts
    if first.by:
        data["created_by"] = first.by


# ── operations ───────────────────────────────────────────────────────────────

@dataclass
class OpResult:
    """What an operation did — `applied=False` is a normal answer, not an error.

    An op refused because the state is already newer is the CRDT working: it is
    how a late arrival stops being a regression. Saying so (rather than
    returning nothing) is what lets a caller distinguish "converged" from
    "dropped on the floor".
    """

    applied: bool
    reason: str = ""
    node_id: Optional[str] = None
    fields: List[FieldOutcome] = field(default_factory=list)
    #: dev28 · where the language of a node BORN by this op came from:
    #: ``op`` (the op carried it — the rule), ``study_fallback`` (an old op
    #: without it: the section's study language, the reading of ``ad0bd61``,
    #: kept only as a fallback and counted), ``none`` (an old op and no study
    #: language either). None for anything that is not a text being born.
    language: Optional[str] = None
    #: MICRO-GN1 · a refusal a program must tell from the others, by name
    #: (:data:`GRAPH_ID_FIXED`); ``reason`` stays the sentence for a person.
    code: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        out = {"applied": self.applied, "reason": self.reason,
               "node_id": self.node_id,
               "fields": [f.as_dict() for f in self.fields]}
        if self.code is not None:
            out["code"] = self.code
        if self.language is not None:
            out["language"] = self.language
        return out


#: MICRO-GN1 · the code of the refusal to change a ``graph_id`` in a room.
GRAPH_ID_FIXED = "graph_id_fixed"


def _graph_id_refusal(field_name: str) -> str:
    return (f"'{field_name}' cannot change inside a room: the graph_id is the address "
            f"by which the operations find their graph. To give the graph another "
            f"name, write the name of its graph node")


#: dev28 · the three answers of :attr:`OpResult.language`.
LANGUAGE_FROM_OP = "op"
LANGUAGE_FROM_STUDY = "study_fallback"
LANGUAGE_NONE = "none"


def is_text_node(payload: Any) -> bool:
    """Whether a node payload carries a text whose language ``data.lang`` is:
    every type but :data:`s3dgraphy.language.NOT_TEXT_LANGUAGE_TYPES`. A payload
    that names no type is a text (the strict side: nothing is exempted by
    omission)."""
    from .language import NOT_TEXT_LANGUAGE_TYPES
    if not isinstance(payload, dict):
        return False
    kind = payload.get("node_type") or payload.get("type")
    return kind not in NOT_TEXT_LANGUAGE_TYPES


def op_language(op: Dict[str, Any]) -> Optional[str]:
    """The ``data.lang`` an ``add_node`` op carries, when it is a tag."""
    from .language import is_language_tag
    payload = op.get("node") or op.get("data") or {}
    lang = (payload.get("data") or {}).get("lang") if isinstance(payload, dict) else None
    return lang.strip() if is_language_tag(lang) else None


def language_fallbacks(results: Sequence["OpResult"]) -> Dict[str, int]:
    """How many nodes were born by OLD ops — without ``data.lang`` — and where
    their language came from: ``{"study_fallback": n, "none": m}``. The number a
    relay or a merge says aloud, because those languages may differ between two
    copies of the same room."""
    out = {LANGUAGE_FROM_STUDY: 0, LANGUAGE_NONE: 0}
    for r in results:
        if r.language in out:
            out[r.language] += 1
    return out


def op_clock(op: Dict[str, Any]) -> Clock:
    return Clock(ts=(str(op["ts"]) if op.get("ts") else None),
                 by=(str(op["author"]) if op.get("author") else None))


#: MICRO-PT78 · the OP-LEVEL marker of a promotion: an ``add_node`` that turns
#: a CIDOC entity into an EM type says the class it came from here (never in
#: the node's data). The relay copies an op as it is, so every copy sees it.
PROMOTED_FROM = "promoted_from"


def type_conflicts(ops: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The nodes two hands promoted to two DIFFERENT EM types (MICRO-PT78, E.D.
    19 Dec 2026, question 2 of the PT73 report): a conflict to resolve BY HAND.

    Between two EM types the merge keeps the rule of before (the node stamp
    decides), so two copies may keep two types; this does not choose, it says.
    Read from the operations a copy has seen (the room's register): every
    ``add_node`` carrying :data:`PROMOTED_FROM` and an EM type is a promotion.
    A conflict is resolved when a later ``add_node`` WITHOUT the marker (a
    deliberate choice of the type) is newer than every promotion of the node.
    Idempotent and independent of the order of the ops.

    Returns ``{node_id: {types: [sorted EM types], by: [authors], from: class}}``."""
    proms: Dict[str, List[Tuple[Clock, str, Optional[str], str]]] = {}
    retypes: Dict[str, List[Clock]] = {}
    for op in ops:
        if not isinstance(op, dict) or op.get("op") != "add_node":
            continue
        node = op.get("node") or op.get("data") or {}
        nid = str(op.get("id") or node.get("id") or "")
        ntype = node.get("node_type")
        if not nid or not ntype or _is_ontology_class(ntype):
            continue
        clock = op_clock(op)
        if op.get(PROMOTED_FROM):
            proms.setdefault(nid, []).append((clock, str(ntype), clock.by, str(op[PROMOTED_FROM])))
        else:
            retypes.setdefault(nid, []).append(clock)
    out: Dict[str, Dict[str, Any]] = {}
    for nid, items in sorted(proms.items()):
        types = sorted({t for _, t, _, _ in items})
        if len(types) < 2:
            continue
        latest = items[0][0]
        for c, _, _, _ in items[1:]:
            if clock_order(c, latest) > 0:
                latest = c
        if any(clock_order(c, latest) > 0 for c in retypes.get(nid, [])):
            continue
        out[nid] = {"types": types,
                    "by": sorted({b for _, _, b, _ in items if b}),
                    "from": sorted({f for _, _, _, f in items})[0]}
    return out


def make_op(kind: str, *, ts: Optional[str] = None, author: Optional[str] = None,
            **fields: Any) -> Dict[str, Any]:
    """Build an operation. `kind` must be one of :data:`OPS`."""
    if kind not in OPS:
        raise ValueError(f"unknown operation '{kind}' (known: {', '.join(OPS)})")
    op: Dict[str, Any] = {"op": kind}
    op.update(fields)
    if kind == "add_node":
        # dev28 (E.D., 1 Oct 2026, decision 12): the language a node is born in
        # travels IN THE OP, and it is the producer's to put there. Read from
        # each copy's study at arrival, two copies of one room could write two
        # languages for the same node; written once by whoever creates the
        # node, every copy writes the same. `und` says «not known» without
        # guessing.
        payload = op.get("node") or op.get("data") or {}
        declared = (payload.get("data") or {}).get("lang") if isinstance(payload, dict) else None
        # ABSENT is refused here; a value that is not a tag goes on to the CRDT,
        # which refuses it with its own reason (dev27) — one refusal per defect
        if is_text_node(payload) and declared in (None, ""):
            raise ValueError(
                f"add_node of '{payload.get('id') or op.get('id')}': a node with "
                f"a text is born with data.lang in the op (a BCP 47 tag; 'und' "
                f"when nobody knows) — the producer decides it once, so that "
                f"every copy writes the same")
    if ts:
        op["ts"] = ts
    if author:
        op["author"] = author
    return op


# ── V1 · one vocabulary on every wire ─────────────────────────────────────────
#
# Measured on 4 Oct 2026: EMtools sent the room `update_node` (the Sidecar's
# verb) and the room refused it — «unknown operation 'update_node'» — so a
# description written in Blender never arrived. The cause was not the server: a
# client built its operations by hand, in the vocabulary of its own store.
# Decision of E.D.: **the Sidecar and the room speak the same operations**,
# :data:`OPS`. A store keeps its own verbs INSIDE (its undo, its listeners:
# :data:`LOCAL_VERBS`); at the door every client translates with
# :func:`ops_for_local_change` and checks with :func:`validate_op`. EMStudio's
# ``hub.ts`` ``opsForLocalChange`` is the twin of this function, tested on the
# same cases (``tests/test_op_vocabulary.py`` writes them; EMStudio's
# ``tools/ops_golden.py`` + ``scripts/check-ops.mjs`` compare).

#: The verbs of a local store — EMStudio's DocumentStore, EMtools' graph. They
#: never travel: :func:`ops_for_local_change` turns each into :data:`OPS`.
#: ``update_node`` stays only as the store's internal (undo) operation.
LOCAL_VERBS = ("update_node", "add_node", "delete_node", "add_edge", "delete_edge")

#: The fields an ``update_field`` may address (the rest of a node is structure).
def is_addressable_field(name: str) -> bool:
    return name in ("name", "description") or (name.startswith("data.") and len(name) > 5)


def validate_op(op: Any) -> Optional[str]:
    """Why ``op`` is not an operation a wire carries, or ``None`` when it is.

    The SHAPE only — whether the node is there, or the clock newer, is the
    section's to say (:func:`apply_op_to_section`). A refusal is a sentence a
    person can read in the Log, never a silent drop."""
    if not isinstance(op, dict):
        return "an operation is an object"
    kind = str(op.get("op") or "")
    if kind not in OPS:
        if kind in LOCAL_VERBS:
            return (f"unknown operation '{kind}' (a store's own verb: translate it with "
                    f"ops_for_local_change; known: {', '.join(OPS)})")
        return f"unknown operation '{kind}' (known: {', '.join(OPS)})"
    if kind == "add_node":
        payload = op.get("node") or op.get("data")
        if not isinstance(payload, dict):
            return "add_node without a node"
        if not (op.get("id") or payload.get("id")):
            return "add_node without an id"
        return None
    if kind == "update_field":
        if not (op.get("node_id") or op.get("id")):
            return "update_field without a node_id"
        name = str(op.get("field") or "")
        if name == "graph_id":
            return _graph_id_refusal(name)
        if not is_addressable_field(name):
            return f"'{name}' is not an addressable field"
        if "value" not in op and op.get("remove") is not True:
            return f"update_field of '{name}' without a value (an emptying says remove: true)"
        return None
    if kind == "remove_node":
        return None if (op.get("id") or op.get("node_id")) else "remove_node without an id"
    if kind == "add_edge":
        missing = [k for k in ("source", "target", "edge_type") if not op.get(k)]
        return f"add_edge without {', '.join(missing)}" if missing else None
    # remove_edge
    if op.get("id") or all(op.get(k) for k in ("source", "target", "edge_type")):
        return None
    return "remove_edge without an id or its source, edge_type and target"


def _flatten_patch(patch: Dict[str, Any]) -> List[Tuple[str, Any]]:
    """A store's ``patch`` as (field, value) pairs, in the patch's order:
    ``name``/``description`` as they are, ``data`` one ``data.<key>`` per key.
    Any other key is kept as it is, so :func:`validate_op` names it."""
    out: List[Tuple[str, Any]] = []
    for k, v in patch.items():
        if k == "data" and isinstance(v, dict):
            out.extend((f"data.{dk}", dv) for dk, dv in v.items())
        else:
            out.append((str(k), v))
    return out


def _node_stamp_of(node: Dict[str, Any]) -> Optional[str]:
    data = node.get("data") if isinstance(node.get("data"), dict) else {}
    return data.get("modified_at") or data.get("created_at") or None


def ops_for_local_change(local: Dict[str, Any], *, study_language: Optional[str] = None
                         ) -> List[Dict[str, Any]]:
    """The wire operations (:data:`OPS`) for one change of a local store.

    Accepts a store's verb (:data:`LOCAL_VERBS`) or an operation already in
    :data:`OPS` (returned as is, copied): every client calls this at the door,
    whatever its store speaks, and nothing else builds an operation by hand.

    * ``update_node`` → ONE ``update_field`` per field. The fields come as
      ``fields: [{field, value, ts, by?, removed?}]`` (EMStudio: the store
      stamped them) or as ``patch: {description: …, data: {…}}`` (EMtools). A
      field emptied (``removed``, or a ``None`` in the patch) travels as
      ``remove: true`` — emptying is an act. The clock is the field's ``ts``,
      else the change's ``ts``; never invented here.
    * ``add_node`` → ``add_node`` with ``id`` and ``node``; a text node with no
      ``data.lang`` is born with the study's language, else ``und`` (dev28,
      decision 12: the producer decides it once).
    * ``delete_node`` → ``remove_node``.
    * ``add_edge`` / ``delete_edge`` → ``add_edge`` / ``remove_edge`` with the
      endpoints FLAT (``source``, ``target``, ``edge_type``): the Sidecar's
      nested ``edge: {…}`` reached the room without endpoints. Declared
      attributes travel, the clock keys never (the relay stamps them).

    Raises ``ValueError`` (the sentence of :func:`validate_op`) for a verb
    nobody speaks, and for a result that is not a valid operation."""
    if not isinstance(local, dict):
        raise ValueError("an operation is an object")
    kind = str(local.get("op") or "")
    ts = local.get("ts") or None
    out: List[Dict[str, Any]] = []
    if kind in ("update_field", "remove_node", "remove_edge") or (
            kind == "add_edge" and "edge" not in local):
        # already a wire operation: copied, never re-shaped
        out = [{k: v for k, v in local.items() if k != "type"}]
    elif kind == "update_node":
        node_id = str(local.get("node_id") or local.get("id") or "")
        if isinstance(local.get("fields"), list):
            pairs = [(str(f.get("field") or ""), f.get("value"), f.get("ts") or ts,
                      f.get("removed") is True) for f in local["fields"] if isinstance(f, dict)]
        else:
            pairs = [(name, value, ts, value is None)
                     for name, value in _flatten_patch(dict(local.get("patch") or {}))]
        for name, value, clock_ts, removed in pairs:
            op: Dict[str, Any] = {"op": "update_field", "node_id": node_id, "field": name}
            if clock_ts:
                op["ts"] = clock_ts
            if removed:
                op["remove"] = True
            else:
                op["value"] = value
            out.append(op)
    elif kind == "add_node":
        # the store's verb and the wire's share the name: one shape out of both
        node = dict(local.get("node") or local.get("data") or {})
        data = dict(node.get("data") or {})
        if is_text_node(node) and not (isinstance(data.get("lang"), str) and data["lang"].strip()):
            data["lang"] = study_language or "und"
            node["data"] = data
        op = {"op": "add_node", "id": str(node.get("id") or local.get("id") or ""), "node": node}
        stamp = ts or _node_stamp_of(node)
        if stamp:
            op["ts"] = stamp
        # MICRO-PT78 · a promotion says it is one, on the op (type_conflicts)
        if local.get(PROMOTED_FROM):
            op[PROMOTED_FROM] = str(local[PROMOTED_FROM])
        out.append(op)
    elif kind == "delete_node":
        out.append({"op": "remove_node", "id": str(local.get("node_id") or local.get("id") or "")})
        if ts:
            out[-1]["ts"] = ts
    elif kind in ("add_edge", "delete_edge"):
        e = dict(local.get("edge") or {})
        op = {"op": "add_edge" if kind == "add_edge" else "remove_edge",
              "id": str(e.get("id") or local.get("id") or ""),
              "source": e.get("source"), "target": e.get("target"),
              "edge_type": e.get("edge_type")}
        if kind == "add_edge":
            attrs = _declared_edge_attributes(e.get("attributes"))
            if attrs:
                op["attributes"] = attrs
            extra = _extra_keys(e, _EDGE_KEYS)
            if extra:
                op[EDGE_EXTRA_KEY] = extra
        if ts:
            op["ts"] = ts
        out.append(op)
    else:
        raise ValueError(validate_op(local) or f"unknown operation '{kind}'")
    for op in out:
        why = validate_op(op)
        if why:
            raise ValueError(why)
    return out


def local_change_for_op(op: Dict[str, Any]) -> Dict[str, Any]:
    """The reverse door, for a store that speaks ``update_node{patch}``: one
    wire operation as the store's own change. ``update_field`` of
    ``data.<key>`` becomes ``patch: {data: {key: value}}``; an emptying puts
    ``None``. The clock (``ts``, ``author``) travels beside, untouched — the
    arriving edit must keep the hand that made it."""
    why = validate_op(op)
    if why:
        raise ValueError(why)
    kind = op["op"]
    clock = {"ts": op.get("ts"), "author": op.get("author")}
    if kind == "update_field":
        name = str(op["field"])
        value = None if op.get("remove") is True else op.get("value")
        patch: Dict[str, Any] = ({"data": {name[5:]: value}} if name.startswith("data.")
                                 else {name: value})
        return {"op": "update_node", "node_id": str(op.get("node_id") or op.get("id")),
                "patch": patch, "field": name, "removed": op.get("remove") is True, **clock}
    if kind == "add_node":
        node = dict(op.get("node") or op.get("data") or {})
        node.setdefault("id", op.get("id"))
        return {"op": "add_node", "node": node, **clock}
    if kind == "remove_node":
        return {"op": "delete_node", "node_id": str(op.get("id") or op.get("node_id")), **clock}
    edge = {k: op.get(k) for k in ("id", "source", "target", "edge_type")}
    if not edge["id"]:
        edge["id"] = f"{edge['source']}__{edge['edge_type']}__{edge['target']}"
    if kind == "add_edge":
        if op.get("attributes"):
            edge["attributes"] = dict(op["attributes"])
        for k, v in _extra_keys(op.get(EDGE_EXTRA_KEY), _EDGE_KEYS).items():
            edge[k] = v
        return {"op": "add_edge", "edge": edge, **clock}
    return {"op": "delete_edge", "edge": edge, **clock}


#: What a refusal is called, for the sentence a person reads. ``stale`` and
#: ``idempotent`` are not refusals: the state already knew (P4.1).
NOT_NEWS = ("stale", "idempotent", "already removed, not older")


def graph_holding(study: Optional[Dict[str, Any]], node_id: str, *,
                  besides: Optional[Dict[str, Any]] = None,
                  besides_id: Optional[str] = None) -> Optional[str]:
    """The id of the graph of ``study`` (a container, ``{"graphs": {...}}``)
    that holds ``node_id``, leaving out the section ``besides`` (or the member
    called ``besides_id``); None when no other graph has it. The shelf and the DTC corpus are members of the
    container and are looked at too: an edge into them from a graph is the same
    mistake."""
    if not study or not node_id:
        return None
    for gid, sec in (study.get("graphs") or {}).items():
        if sec is besides or not isinstance(sec, dict):
            continue
        if besides_id is not None and besides_id in (gid, sec.get("graph_id")):
            continue
        for node in sec.get("nodes") or []:
            if str(node.get("id")) == node_id:
                return str(sec.get("graph_id") or gid)
    return None


def edge_outside_graph(has_node, source: Any, target: Any,
                       elsewhere=None) -> Optional[str]:
    """Why an edge between ``source`` and ``target`` cannot stand in this graph,
    or None. ONE rule, ONE sentence, for the two places that meet an edge: the
    CRDT that takes an ``add_edge`` (:func:`apply_op_to_section`) and the reader
    that builds a graph from a section (``importer.emjson_importer``).

    **The rule: an end that is a node of ANOTHER graph of the study refuses the
    edge.** An edge lives in the section of one graph and joins two nodes of it;
    a rapporto between graphs of one study (I-4, graph + UUID) is a LINK of
    the graph of its source, not an edge — :mod:`s3dgraphy.links`.
    Until 5 Oct 2026 the CRDT took such an edge and the reader then dropped it:
    a room accepted what its own file threw away.

    ``has_node(id)`` answers whether an id is a node of this graph (a removed
    node, with its tombstone, still is). ``elsewhere(id)`` names the other graph
    that holds it, or None.

    **An end that is in no graph at all is NOT this rule**, and the two places
    treat it as before: the CRDT takes the edge, because its node may simply not
    have arrived yet — refusing it would make the result depend on the order
    the operations come in (:func:`apply_ops_to_section`: «convergence does NOT
    depend on it», ``tests/fixtures/crdt-parity.json`` applies them reversed);
    the reader, which has the whole file, drops it with its own warning."""
    for end in (source, target):
        node_id = str(end or "")
        if has_node(node_id) or elsewhere is None:
            continue
        other = elsewhere(node_id)
        if other:
            return (f"the node '{node_id}' is in the graph '{other}', not in "
                    f"this one: an edge joins two nodes of the same graph, and "
                    f"a rapporto between graphs is a link (graph + node), "
                    f"not an edge")
    return None


def refusal_is_news(reason: str) -> bool:
    """Whether an ``op_result`` with ``applied: false`` must reach the person
    (Log and status bar): yes, unless the state simply already knew."""
    return bool(reason) and reason not in NOT_NEWS


#: CATENA (2026-10-05) · the attributes an ``add_edge`` op may DECLARE about the
#: relation — today ``inherited: True`` on an heir's ``has_property``
#: (connections 1.6.23, :mod:`s3dgraphy.ownership`). The clock's keys are never
#: the op's to set: ``created_at``/``created_by`` come from the op's clock and
#: ``removed`` from a ``remove_edge``. Same rule in EMStudio ``crdt.ts``.
_EDGE_CLOCK_KEYS = frozenset({REMOVED_KEY, "created_at", "created_by"})


def _declared_edge_attributes(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    return {k: raw[k] for k in sorted(raw) if k not in _EDGE_CLOCK_KEYS}


def _json_key(v: Any) -> str:
    # the string JSON.stringify gives for the values a declaration holds
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def _merge_declared(attrs: Dict[str, Any], declared: Dict[str, Any]) -> bool:
    """Fold declarations into an existing edge, commutatively: a key nobody
    declared is taken; two values of one key settle on the greater JSON (a
    declaration is not a field edit, so no clock decides). True if it learned."""
    learned = False
    for k, v in declared.items():
        if k not in attrs or _json_key(v) > _json_key(attrs[k]):
            attrs[k] = v
            learned = True
    return learned


def apply_op_to_section(section: Dict[str, Any], op: Dict[str, Any], *,
                        study: Optional[Dict[str, Any]] = None) -> OpResult:
    """Apply ONE operation to an em.json graph section. Pure and testable.

    ``study`` is the container the section belongs to, when the caller has it
    (a room does): with it an ``add_edge`` towards a node of another graph is
    refused (:func:`edge_outside_graph`). Without it the section is all there
    is, and the edge is taken as before.

    The section is the record; the operation is the vocabulary the merge reasons
    in. There is deliberately no persistent op-log here (that is the relay's job
    in P4.2): an op is a message, and what it leaves behind is state.

    Every operation is **idempotent**: applying it twice changes nothing, because
    the second application compares equal clocks and a tie is not a win.
    """
    kind = str(op.get("op") or "")
    if kind not in OPS:
        return OpResult(False, f"unknown operation '{kind}'")
    clock = op_clock(op)
    nodes: List[Dict[str, Any]] = section.setdefault("nodes", [])
    edges: List[Dict[str, Any]] = section.setdefault("edges", [])
    by_id = {str(n.get("id")): n for n in nodes}

    if kind == "add_node":
        payload = dict(op.get("node") or op.get("data") or {})
        node_id = str(op.get("id") or payload.get("id") or "")
        if not node_id:
            return OpResult(False, "add_node without an id")
        payload["id"] = node_id
        refused = _refused_language(payload.get("data"))
        if refused:
            return OpResult(False, refused, node_id)
        auth, refused = _op_auth(op)
        if refused:
            return OpResult(False, refused, node_id)
        _stamp_payload(payload, clock, creation=True, auth=auth)
        existing = by_id.get(node_id)
        if existing is None:
            # dev28, decision 12: the language is IN THE OP (make_op requires it
            # of a producer). An op without it is an OLD op — from a producer
            # before dev28 — and only for those the section's study language is
            # read, as dev27 (ad0bd61) did; that is said in the result and
            # counted (language_fallbacks), because two copies with two study
            # languages write two languages for it. Never invented beyond that.
            language = None
            if is_text_node(payload):
                if op_language(op) is not None:
                    language = LANGUAGE_FROM_OP
                else:
                    from .language import stamp_birth_language
                    language = (LANGUAGE_FROM_STUDY
                                if stamp_birth_language(payload, _section_language(section))
                                else LANGUAGE_NONE)
            nodes.append(payload)
            if payload.get("node_type") == "graph":
                _header_follows(section)
            return OpResult(True, "added", node_id, language=language)
        # MICRO-COL3 point 5 (PT136, question 3): a STABLE id born again after
        # its removal (rm_id_for, the placement's id). The tombstone is at the
        # millisecond, the stamps the payload carries at the second: a birth
        # in the same second as the removal read as older than it and stayed
        # dead here while it lived on the screen that made it. The birth is
        # compared with the tomb at the SAME precision — the op's clock — so
        # the fields this op brings without a clock of their own take it
        # (a newer EMStudio clocks them itself, `bornAfter`: nothing to add).
        # The tie rule is the one of every resurrection here: the birth must
        # be LATER than the tomb (`clock_order > 0`); the same clock, the
        # removal stands.
        mark = tombstone(existing)
        if mark is not None and clock.stamped and clock_order(clock, mark) > 0:
            # on copies: the op is a message, and it is not rewritten here
            pdata = dict(payload.get("data")) if isinstance(payload.get("data"), dict) else {}
            own = dict(pdata.get(FIELD_CLOCKS_KEY)) if isinstance(pdata.get(FIELD_CLOCKS_KEY), dict) else {}
            pdata[FIELD_CLOCKS_KEY] = own
            payload["data"] = pdata
            fields = content_fields(payload)
            if payload.get("node_type") == "graph":
                # MICRO-GN1: born again is not named again (`field_clock`); a
                # node that brings its name alone comes back by its description
                fields = [f for f in fields if f != "name"]
                if not fields:
                    payload["description"], fields = "", ["description"]
            for name in fields:
                if name not in own:
                    set_field_clock(payload, name, clock)
        # already there: the same id is the same node, so this is a merge, not a
        # duplicate — which is exactly what makes `add` idempotent in an OR-Set
        outcome = merge_payloads(existing, payload)
        _replace(nodes, node_id, outcome.payload)
        if payload.get("node_type") == "graph":
            _header_follows(section)
        return OpResult(True, "merged", node_id, outcome.fields)

    if kind == "update_field":
        node_id = str(op.get("node_id") or op.get("id") or "")
        name = str(op.get("field") or "")
        existing = by_id.get(node_id)
        if name == "graph_id" or (
                name == "data.graph_id" and (existing or {}).get("node_type") == "graph"
                and (op.get("remove") is True or op.get("value") != section.get("graph_id"))):
            return OpResult(False, _graph_id_refusal(name), node_id, code=GRAPH_ID_FIXED)
        if existing is None:
            return OpResult(False, f"node '{node_id}' is not here", node_id)
        if not name or (name != "name" and name != "description"
                        and not name.startswith("data.")):
            return OpResult(False, f"'{name}' is not an addressable field", node_id)
        _auth, refused = _op_auth(op)
        if refused:
            return OpResult(False, refused, node_id)
        if (name[5:] in _LANGUAGE_KEYS and name.startswith("data.")
                and op.get("remove") is not True):
            refused = _refused_language({name[5:]: op.get("value")})
            if refused:
                return OpResult(False, refused, node_id)
        current = field_clock(existing, name)
        order, reason = compare_clocks(clock, current)
        gone = field_tombstone(existing, name) is not None
        wants_gone = op.get("remove") is True
        same_value = (gone == wants_gone
                      and canonical(get_field(existing, name)) == canonical(op.get("value")))
        explicit = clock_source(existing, name) == "field_clock"
        if order == 0 and same_value and reason == "tie-author" and (
                not explicit or (newer(clock, current) is clock and clock.ts != current.ts)):
            # the same value under the same clock: no content moves, but the
            # field takes its OWN clock — against the node-stamp fallback it is
            # still a write, and without the record an emptying under the same
            # clock would win or lose by arrival (measured, 45 pairs in 20000);
            # or the same instant spelt otherwise ("…:00Z" and "…:00.000Z"),
            # where `newer` picks the one spelling
            set_field_clock(existing, name, clock, removed=gone)
        if order < 0 or (order == 0 and same_value):
            # the state is newer (or this is the same op again): nothing moves…
            # but the last-hand stamp sees this op like every other. The stamp is
            # at the second and the field at the millisecond, so a stale op can
            # still TIE the stamp — and if only applied ops counted, who is
            # the last hand of that second would depend on the arrival (measured,
            # 348 pairs in 20000). Counted always, the stamp is the max of all.
            _stamp_payload(existing, clock, creation=False, auth=_op_auth(op)[0])
            return OpResult(False, "stale" if order < 0 else "idempotent", node_id)
        if order == 0 and not same_value and reason == "unstamped":
            # no clocks anywhere: the arriving value is taken, and declared
            pass
        if order == 0 and reason == "tie-author":
            # the SAME clock (instant and author) on a different state. Against
            # a node-stamp fallback the op's own clock wins (`tie-explicit`);
            # against the field's own clock the state decides (`tie-value`),
            # never the arrival — measured on 12 Oct 2026, a burst of renames in
            # one millisecond left the room on the last and EMStudio on the first
            if not explicit:
                reason = "tie-explicit"
            elif tie_rank(op.get("value"), wants_gone) < tie_rank(get_field(existing, name), gone):
                # the value stays; the node's last-hand stamp still sees this
                # instant, so its spelling does not depend on which op won
                _stamp_payload(existing, clock, creation=False, auth=_op_auth(op)[0])
                return OpResult(False, "tie-value", node_id, [FieldOutcome(
                    node_id=node_id, field=name, reason="tie-value",
                    winner={"by": current.by, "at": current.ts, "side": "state",
                            "removed": gone},
                    loser={"by": clock.by, "at": clock.ts, "side": "op",
                           "removed": wants_gone},
                    loser_value=None if wants_gone else op.get("value"))])
            else:
                reason = "tie-value"
        loser_value = get_field(existing, name)
        if _is_graph_name(existing, name):
            # what the graph was CALLED, which may be in the header alone
            from .graph_names import graph_name
            loser_value = graph_name(section)
        # ONE act, the same one `api.set_field` performs: a value with its clock,
        # or an emptying with its tombstone. `remove: true` (or a null value with
        # `remove`) is how an operation says "empty this field".
        if op.get("remove") is True:
            clear_field(existing, name, clock)
        else:
            write_field(existing, name, op.get("value"), clock)
        if _is_graph_name(existing, name):
            _header_follows(section, op.get("value"))
        _stamp_payload(existing, clock, creation=False, auth=_op_auth(op)[0])
        return OpResult(True, "set", node_id, [FieldOutcome(
            node_id=node_id, field=name, reason=reason,
            winner={"by": clock.by, "at": clock.ts, "side": "op"},
            loser={"by": current.by, "at": current.ts, "side": "state"},
            loser_value=loser_value)])

    if kind == "remove_node":
        node_id = str(op.get("id") or op.get("node_id") or "")
        existing = by_id.get(node_id)
        if existing is None:
            # a tombstone for something we never had is still information — but
            # inventing a node to hold it would be worse than losing it, so it is
            # refused and said. (A relay replays the add first; P4.2.)
            return OpResult(False, f"node '{node_id}' is not here", node_id)
        mark = tombstone(existing)
        if mark is not None and clock_order(clock, mark) <= 0:
            return OpResult(False, "already removed, not older", node_id)
        existing.setdefault("data", {})[REMOVED_KEY] = clock.as_dict()
        return OpResult(True, "removed", node_id)

    if kind == "add_edge":
        edge = {
            "id": str(op.get("id") or ""),
            "edge_type": op.get("edge_type"),
            "source": op.get("source"),
            "target": op.get("target"),
        }
        if not edge["id"]:
            edge["id"] = f"{edge['source']}__{edge['edge_type']}__{edge['target']}"
        outside = edge_outside_graph(
            lambda i: i in by_id, edge["source"], edge["target"],
            (lambda i: graph_holding(study, i, besides=section))
            if study is not None else None)
        if outside:
            return OpResult(False, outside)
        declared = _declared_edge_attributes(op.get("attributes"))
        extra = _extra_keys(op.get(EDGE_EXTRA_KEY), _EDGE_KEYS)
        triple = (edge["source"], edge["edge_type"], edge["target"])
        for existing in edges:
            if (existing.get("source"), existing.get("edge_type"),
                    existing.get("target")) == triple:
                attrs = existing.setdefault("attributes", {})
                learned = _merge_declared(attrs, declared)
                learned = _merge_declared(existing, extra) or learned
                # the relation was created by its OLDEST add, whichever arrives
                # first: without this two adds converge only in one order
                # (a stamp, so at the second: `editorial_clock`)
                born = editorial_clock(Clock(ts=attrs.get("created_at"),
                                             by=attrs.get("created_by")))
                stamp = editorial_clock(clock)
                if stamp.stamped and (not born.stamped or clock_order(stamp, born) < 0):
                    attrs.update({"created_at": stamp.ts, "created_by": stamp.by})
                    learned = True
                mark = Clock.from_dict(attrs.get(REMOVED_KEY))
                if mark.stamped and clock_order(clock, mark) > 0:
                    # an add later than the deletion brings the relation back
                    attrs.pop(REMOVED_KEY, None)
                    return OpResult(True, "resurrected")
                if not attrs:
                    existing.pop("attributes", None)
                return (OpResult(True, "declared") if learned
                        else OpResult(False, "idempotent"))
        attrs = dict(declared)
        if clock.stamped:
            stamp = editorial_clock(clock)
            attrs.update({"created_at": stamp.ts, "created_by": stamp.by})
        if attrs:
            edge["attributes"] = attrs
        edge.update(extra)
        edges.append(edge)
        return OpResult(True, "added")

    # remove_edge
    if not clock.stamped:
        # (#47) unstamped, the removal would leave an EMPTY mark that
        # `live_edges` does not read as removed: the relation stays live and
        # the op would still be reported applied. Whoever applies a removal
        # stamps it first (the node does on arrival, `room_base.advance` for a
        # client's base). Same rule in EMStudio ``crdt.ts``.
        return OpResult(False, "remove_edge without a clock (ts): a removal is "
                               "stamped before it is applied")
    edge_id = str(op.get("id") or "")
    triple = (op.get("source"), op.get("edge_type"), op.get("target"))
    for existing in edges:
        same = (str(existing.get("id")) == edge_id
                or (existing.get("source"), existing.get("edge_type"),
                    existing.get("target")) == triple)
        if not same:
            continue
        attrs = existing.setdefault("attributes", {})
        mark = Clock.from_dict(attrs.get(REMOVED_KEY))
        if mark.stamped and clock_order(clock, mark) <= 0:
            return OpResult(False, "already removed, not older")
        attrs[REMOVED_KEY] = clock.as_dict()
        return OpResult(True, "removed")
    return OpResult(False, "no such relation")


def _header_follows(section: Dict[str, Any], unstamped: Any = None) -> None:
    """MICRO-GN1: the header's ``name`` after an operation on the graph node.
    ``unstamped``: the name an operation without a clock has just written,
    which no clock can answer for."""
    from .graph_names import follow_node, text_of, written_name
    if written_name(section) is not None:
        follow_node(section)
    elif text_of(unstamped):
        section["name"] = text_of(unstamped)


def _refused_language(data: Any) -> Optional[str]:
    """Why a language in ``data`` cannot be written, or None. A node's language
    (``data.lang``) — and a translation's language of departure
    (``data.from_lang``) — is a BCP 47 tag (language.py): an invalid one is not
    stored, and the operation says so; an empty or absent one is simply no
    declaration."""
    if not isinstance(data, dict):
        return None
    from .language import is_language_tag
    for key in _LANGUAGE_KEYS:
        value = data.get(key)
        if value in (None, "") or is_language_tag(value):
            continue
        return (f"data.{key} {value!r} is not a language tag (BCP 47: 'it', "
                f"'en-GB', 'und'): nothing was written")
    return None


def _section_language(section: Dict[str, Any]) -> Optional[str]:
    """The study's working language as an em.json graph section declares it:
    the graph-self node's ``data.language``, else the section's own
    ``data.language`` (the legacy spelling :func:`s3dgraphy.language.
    working_language` falls back to). None when undeclared or not a tag."""
    from .language import STUDY_LANG_KEY, is_language_tag
    for node in section.get("nodes") or []:
        # em.json spells it node_type; a hand-built section may say type
        if isinstance(node, dict) and (node.get("node_type") or node.get("type")) == "graph":
            value = (node.get("data") or {}).get(STUDY_LANG_KEY)
            if is_language_tag(value):
                return value.strip()
    value = (section.get("data") or {}).get(STUDY_LANG_KEY) \
        if isinstance(section.get("data"), dict) else None
    return value.strip() if is_language_tag(value) else None


#: the data keys that hold a language tag
_LANGUAGE_KEYS = ("lang", "from_lang")


def _replace(nodes: List[Dict[str, Any]], node_id: str,
             payload: Dict[str, Any]) -> None:
    for i, node in enumerate(nodes):
        if str(node.get("id")) == node_id:
            nodes[i] = payload
            return
    nodes.append(payload)


def _stamp_payload(payload: Dict[str, Any], clock: Clock, *, creation: bool,
                   auth: Optional[Dict[str, str]] = None) -> None:
    """Give a payload the op's clock — never the merging session's.

    The rule AUDIT1 set for work that arrives from elsewhere: the hand that made
    it stays the hand that made it. An op carries its own author, and that is
    what gets recorded — and, since dev27, how that author had entered (the
    op's ``auth``: ``created_auth`` / ``modified_auth``, beside the hand).
    """
    if not clock.stamped:
        return
    # the op's clock is to the millisecond; the stamps it leaves stay at the
    # second (E.D., 12 Oct 2026), compared as written — at the second
    clock = editorial_clock(clock)
    data = payload.setdefault("data", {})
    if creation and not data.get("created_at"):
        data["created_at"] = clock.ts
        if clock.by:
            data["created_by"] = clock.by
            if auth:
                data["created_auth"] = dict(auth)
    current = editorial_clock(node_stamp(payload))
    if newer(clock, current) is clock:
        data["modified_at"] = clock.ts
        if clock.by:
            data["modified_by"] = clock.by
            if auth:
                data["modified_auth"] = dict(auth)
            else:
                data.pop("modified_auth", None)
        else:
            # a later hand nobody named: the previous hand is not the last any
            # more, and leaving it beside this instant made a clock nobody had
            # — one that depended on the order (measured, 12 Oct 2026)
            data.pop("modified_by", None)
            data.pop("modified_auth", None)


def _op_auth(op: Dict[str, Any]):
    """``(auth, refusal)``: the op's access mode normalised, or why not."""
    from .editorial import normalize_auth
    try:
        return normalize_auth(op.get("auth")), None
    except ValueError as exc:
        return None, str(exc)


# ── dev28 · the access mode of a signature, stamped by the relay ─────────────

#: what :func:`stamp_auth` did to an op's access mode
AUTH_STAMPED = "stamped"      # the client said nothing: the token's mode written
AUTH_KEPT = "kept"            # the client said what the token says
AUTH_CORRECTED = "corrected"  # the client said something else: the token's wins


def stamp_auth(op: Dict[str, Any], auth: Any) -> Tuple[Dict[str, Any], str]:
    """The op as a relay forwards it: its access mode is ``auth``, the one the
    relay reads from the sender's token — never the one the client declared.

    E.D. (1 Oct 2026, decision 13): the access mode is stamped by the server's
    relay from the token, like the author. Every place an op can carry a mode
    is overwritten: ``op["auth"]`` (which the CRDT turns into
    ``created_auth`` / ``modified_auth``), the ``*_auth`` a node payload brings
    in its ``data``, and an ``update_field`` that writes one of them
    (``data.validated_auth`` beside a signature). ``auth=None`` (a token that
    says nothing) removes what the client declared.

    Returns ``(new_op, outcome)``, the op untouched, ``outcome`` one of
    :data:`AUTH_STAMPED`, :data:`AUTH_KEPT`, :data:`AUTH_CORRECTED` — the
    relay counts the corrections. An ``auth`` that is not a mode raises
    ``ValueError`` (a token the relay cannot read is the relay's defect).
    """
    from copy import deepcopy
    from .editorial import AUTH_FIELDS, normalize_auth
    mode = normalize_auth(auth)
    out = deepcopy(op)
    declared: List[Any] = []

    def _norm(value: Any) -> Any:
        try:
            return normalize_auth(value)
        except ValueError:
            return {"invalid": value}

    if "auth" in out:
        declared.append(_norm(out.get("auth")))
    if mode is None:
        out.pop("auth", None)
    else:
        out["auth"] = dict(mode)
    payload = out.get("node") if isinstance(out.get("node"), dict) else (
        out.get("data") if out.get("op") == "add_node" and isinstance(out.get("data"), dict)
        else None)
    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        for key in AUTH_FIELDS:
            if key in payload["data"]:
                declared.append(_norm(payload["data"][key]))
                if mode is None:
                    payload["data"].pop(key)
                else:
                    payload["data"][key] = dict(mode)
    if out.get("op") == "update_field" and str(out.get("field") or "") in {
            f"data.{k}" for k in AUTH_FIELDS}:
        declared.append(_norm(out.get("value")))
        out["value"] = dict(mode) if mode is not None else None
    declared = [d for d in declared if d is not None]
    if not declared:
        return out, AUTH_STAMPED
    return out, (AUTH_KEPT if all(d == mode for d in declared) else AUTH_CORRECTED)


def apply_ops_to_section(section: Dict[str, Any],
                         ops: Sequence[Dict[str, Any]]) -> List[OpResult]:
    """Apply an op-log in the order given. Convergence does NOT depend on it."""
    return [apply_op_to_section(section, op) for op in ops]


# ── views ────────────────────────────────────────────────────────────────────

def live_nodes(section: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The nodes a VIEW should show: everything not tombstoned.

    The split that makes tombstones work: a view hides them, the merge sees
    them. Dropping them at read time instead would lose the deletion the moment
    somebody saved, and delete-vs-edit would go back to being a coin toss.
    """
    return [n for n in (section.get("nodes") or []) if not is_removed(n)]


def live_edges(section: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for edge in section.get("edges") or []:
        mark = Clock.from_dict((edge.get("attributes") or {}).get(REMOVED_KEY))
        if not mark.stamped:
            out.append(edge)
    return out


# ── compaction (P4.2) ────────────────────────────────────────────────────────

@dataclass
class CompactionReport:
    """What a compaction removed. Numbers, because "it got smaller" is not a
    claim anybody can check."""

    nodes_dropped: int = 0
    edges_dropped: int = 0
    field_clocks_dropped: int = 0
    field_tombstones_dropped: int = 0

    def total(self) -> int:
        return (self.nodes_dropped + self.edges_dropped
                + self.field_clocks_dropped + self.field_tombstones_dropped)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "nodes_dropped": self.nodes_dropped,
            "edges_dropped": self.edges_dropped,
            "field_clocks_dropped": self.field_clocks_dropped,
            "field_tombstones_dropped": self.field_tombstones_dropped,
            "total": self.total(),
        }


def compact_section(section: Dict[str, Any], before: Clock) -> CompactionReport:
    """Drop the bookkeeping everybody has already seen (the GC of P4.1/P4.1b).

    Tombstones and field clocks are the memory that makes convergence possible;
    they are also the part that only grows. Compaction removes the entries OLDER
    than `before` — a node whose deletion nobody can still contradict is simply
    gone, and a field clock nobody can still lose to is not needed to defend the
    value.

    **THE PRECONDITION, and it is the whole safety argument**: `before` must be a
    point every participant has passed, so that no operation older than it can
    still arrive. The caller is the one who can know that (StratiGraph Server takes the
    minimum watermark across connected clients); this function trusts it, and a
    caller who passes a `before` that is too recent will let a late operation win
    against a fallback instead of against the real clock. That is why the
    parameter is an instant and not a flag: the honest version of "clean up" is
    "clean up what happened before this, which I can justify".
    Observably, nothing changes: the compacted state has the same live nodes,
    the same live fields and the same values.
    """
    report = CompactionReport()
    if not before.stamped:
        return report

    # MICRO-GN1: without its clock the name of the graph node no longer answers
    # for the graph, so the header (behind, in a file of an older program)
    # takes it first
    _header_follows(section)
    nodes: List[Dict[str, Any]] = section.get("nodes") or []
    # «fonte rimossa» (E.D. 2026-10-09, s3dgraphy.property_source): a removed
    # node that a LIVE edge still reaches is a trace somebody reads — a chain
    # of reasoning leaning on a removed source. Dropping it would leave that
    # edge dangling, so it is kept whatever its age.
    still_read = set()
    for edge in section.get("edges") or []:
        attrs = edge.get("attributes") if isinstance(edge.get("attributes"), dict) else {}
        if not Clock.from_dict(attrs.get(REMOVED_KEY)).stamped:
            still_read.add(edge.get("source"))
            still_read.add(edge.get("target"))
    kept_nodes: List[Dict[str, Any]] = []
    for node in nodes:
        mark = tombstone(node)
        # a node whose deletion is settled disappears for good — it was already
        # invisible, so nothing on screen changes
        if mark is not None and is_removed(node) and clock_order(mark, before) < 0 \
                and node.get("id") not in still_read:
            report.nodes_dropped += 1
            continue
        kept_nodes.append(node)
        data = node.get("data") if isinstance(node.get("data"), dict) else None
        if not data:
            continue
        clocks = data.get(FIELD_CLOCKS_KEY)
        if not isinstance(clocks, dict):
            continue
        for name in list(clocks):
            entry = clocks[name]
            if not isinstance(entry, dict):
                continue
            if clock_order(Clock.from_dict(entry), before) >= 0:
                continue
            if entry.get(REMOVED_KEY):
                report.field_tombstones_dropped += 1
            else:
                report.field_clocks_dropped += 1
            del clocks[name]
        if not clocks:
            del data[FIELD_CLOCKS_KEY]
    section["nodes"] = kept_nodes

    edges: List[Dict[str, Any]] = section.get("edges") or []
    kept_edges = []
    for edge in edges:
        attrs = edge.get("attributes") if isinstance(edge.get("attributes"), dict) else {}
        mark = Clock.from_dict(attrs.get(REMOVED_KEY))
        if mark.stamped and clock_order(mark, before) < 0:
            report.edges_dropped += 1
            continue
        kept_edges.append(edge)
    section["edges"] = kept_edges
    return report


def compact_container_doc(doc: Dict[str, Any], before: Clock) -> CompactionReport:
    """Compact every member of a container document, in place."""
    report = CompactionReport()
    for section in (doc.get("graphs") or {}).values():
        if not isinstance(section, dict):
            continue
        part = compact_section(section, before)
        report.nodes_dropped += part.nodes_dropped
        report.edges_dropped += part.edges_dropped
        report.field_clocks_dropped += part.field_clocks_dropped
        report.field_tombstones_dropped += part.field_tombstones_dropped
    return report
