# The name of a graph

The name of a graph is the name of its **graph node** (`GraphNode`, `node_type: "graph"`). The node travels in a room
like every other, with the author and the instant of each change. The `name` in the header of the section
(`graph.name`, `graphs.<id>.name`) is its mirror: it is still written, equal to the node once somebody has named the
graph, so that an older program finds the name where it was.

```python
from s3dgraphy import api

api.graph_name(graph)                                   # the one reading; "" when there is none
done = api.set_graph_name(graph, "Basilica Iulia", author="0000-0002-1825-0097")
send_to_the_room(done["ops"])                           # as they are, in order
api.set_graph_name(graph, done["before"], author=...)   # undo: a new act, which reaches everybody
```

Both take a `Graph` or an em.json graph section. `graph.name = …` also changes the node, but gives no operation: in a
room use `set_graph_name`.

**Which name answers.** (1) The name written on the graph node, the one with its own clock
(`data.field_clocks.name`). (2) Else the header. (3) Else the node's name, unless it is a placeholder («Graph»,
«Proposition set»). A name a node was born with is not an act and never covers the header. When a file has a header
different from the written name (an older program took the operation and left the header behind), the node answers and
the opening says both names.

**A graph without a graph node** receives `<graph_id>_graphroot` at its first rename, born with the name the graph had.
Opening a file changes nothing.

**Two renames at once** settle like any field of a node: the later clock, then the smaller author.

**The `graph_id` does not change inside a room**: it is the address by which operations find their graph. An
`update_field` on `graph_id` (or on `data.graph_id` of the graph node) is refused with `code: "graph_id_fixed"`.

The cases a twin in another language must answer the same are in `tests/fixtures/graph-name-parity.json`.
