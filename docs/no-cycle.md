# The guardian of cycles in time

*MICRO-RIP4, point 5 (E.D., 26 December 2026).*

`s3dgraphy.temporal.no_cycle` answers one question, for whoever writes with a
**gesture** — EMStudio, EM Tools, the node, a script, an AI proposal before it
is accepted: *would this relation close a cycle in time, and by which road?*
It is a pure function: it reads the graph and writes nothing. It blocks
nobody by itself, and nobody who **imports** is blocked: a file opens with
its cycle, and `diagnostics.detect_stratigraphic_cycles` and the repairer
(`graph.order_cycle`, see [repair](repair.md)) say it. So does the
validation: `api.time_records` gives each contradiction already in the graph,
bonds included, with its chain and its cures (see [data quality](data-quality.rst)).

It is the twin of EMStudio's `frontend/src/no-cycle.ts` (MICRO-PT124): the
same rule, the same roads. `tests/fixtures/no-cycle-parity.json` holds the
cases both answer alike (written by `tests/fixtures/make_no_cycle_parity.py`);
on 26 December 2026 the two gave the same 989 answers out of 989.

## Which relations count

Read off the connections datamodel, never a list written in the code:

- an **order** is every name of `ConnectionsDatamodel.ordering_edges()` —
  `is_after`, `cuts`, `overlies`, `fills`, `abuts`, their reverses
  (`is_before`, `is_cut_by`, `is_overlain_by`, `is_filled_by`,
  `is_abutted_by`) read the other way round, and the older spellings;
- a **contemporaneity** is `has_same_time` and every name of
  `same_time_edges()` (`bonded_to`, `equals` and their other names).

Everything else orders nothing in time (`is_part_of`, `changed_from`,
`contrasts_with`, epochs, paradata). Edges that touch an epoch are left out:
an epoch is a lane. An edge whose `attributes.removed` is true is not read.

## What is a cycle

A closed road with at least one order on it: A after B after … after A; A
contemporary with B while A already comes after … after B; a unit with
itself. A relation is refused when it would **close** such a road.

On a graph that already holds a cycle (a file, an import, work done offline)
the knot is left alone: a relation between two units already tied in the
same contradictory knot creates nothing new and passes; a relation that
widens the knot or makes another one is refused, and so is a road through a
relation of the same call.

## API

```python
from s3dgraphy.temporal import would_close_cycle, check_relations, CycleIndex

r = would_close_cycle(graph, "US50", "US20", "is_after")
if r:
    r.kind            # "order" | "same" | "self"
    r.newer, r.older  # the units the relation would make newer / older
    r.road            # the Steps already there: older … newer (an order)
    r.direct          # the one relation that contradicts, if the road is one order
    r.sentence()      # "US50 cannot come after US20: US20 already comes after US50 — …"
    r.as_dict()

# several relations of one gesture, in order: the first refusal or None
check_relations(graph, [("A", "B", "is_after"), ("B", "C", "cuts")])

# many questions on one state of the graph: build the index once
ix = CycleIndex.of(graph)
ix.knots()                 # how many contradictory knots are already there
check_relations(ix, [...])
```

`graph` is a `Graph`, an em.json graph section (`{"nodes": [...], "edges":
[...]}`) or document, or a `CycleIndex`. A relation is a tuple `(source,
target[, edge_type])` or a mapping with those keys; `edge_type` defaults to
`is_after`. A `Step` is `frm`, `to`, `rel` (`"after"`: `frm` comes after `to`;
`"same"`: contemporary) and the `edge` that says so (`id` when it has one,
`source`, `target`, `edge_type`). The road found is a shortest one
(breadth-first), the same no-cycle.ts finds.
