# Repairing an em.json

*MICRO-RIP1 «il riparatore», decision of E.D., 25 December 2026.*

Until now a damaged em.json either opened or was refused: nothing repaired it.
The format is s3Dgraphy's, so the repairer lives here — the logic, without an
interface — and serves EMStudio, EM Tools, Heriverse and the node alike.
Module: `s3dgraphy.repair`.

**The principle.** Repairing is not inventing. The repairer saves what can be
read, says what it lost, and adds no unit, relation, date or number the file
does not carry. The original is never touched: the result is a new document.

## Diagnosis

```python
from s3dgraphy.repair import diagnose

findings = diagnose(data, name="Basilica.em.json")   # bytes, text or a dict
for f in findings:
    print(f.code, f.severity, f.where.label(), f.message, f.cure, f.choices)
```

`diagnose(source, *, name=None) -> list[Finding]` never raises. Each
`Finding` has:

| field | what it says |
|---|---|
| `code` | stable, from the table below |
| `key` | this fault: the code and its place (`graph.order_cycle@<graph>:<node>`); what a caller uses to pass a choice |
| `severity` | `does_not_open` · `opens_with_losses` · `to_review` |
| `message` | one sentence in English, for an archaeologist |
| `where` | `Where(offset, line, column, graph_id, item_id, path)` — line and column in the file, or the graph and the id in the document |
| `cure` | the safe cure, applied by `repair` without asking (None when there is none) |
| `choices` | the cures that need somebody's decision |

`name` is the file's name, when there is one: a OneDrive conflict copy is told
by its name only.

## Repair

```python
from s3dgraphy.repair import repair

result = repair(data, choices={"graph.order_cycle@g1:us3": "drop:e4"},
                reference=older_data, name="Basilica.em.json")
if result.data is not None:
    open("Basilica-repaired.em.json", "wb").write(result.data)
```

`repair(source, *, choices=None, reference=None, name=None, at=None) -> RepairResult`
never raises. `RepairResult`:

| field | what it holds |
|---|---|
| `document` | the new document (a dict), or None when nothing could be read |
| `data` | its bytes — the **original bytes, untouched**, when nothing had to be done (`changed` False) |
| `changed` | whether anything was done |
| `findings` | the diagnosis of the input |
| `actions` | what was done (`Action`: code, message, where, `choice`, `source` = `file` or `reference`) |
| `lost` | what is **not** in the graphs of the new document, by name (`Loss`); `kept` true: the file still holds it, in its `set_aside` section |
| `remnants` | what could not be placed, kept as it was: the raw characters of the file (`text`) or a JSON value it read (`value`) |
| `pending` | the faults still there in the new document |
| `invalid_signatures` | the signatures that no longer match what they sign (declared, never recomputed) |
| `opens` | the new document opens (no `does_not_open` left) |

Everything has `as_dict()`, ready for JSON.

**Two levels.** The *safe* cures change no content: they read what the reader
cannot read (a byte-order mark, a cut file, a zip archive), or set aside,
intact, what cannot stand in a graph (a node without id, an edge to nowhere):
it goes to the file's own `set_aside` section, as the reader does, and is
listed in the remnants too. They are always applied. The cures *to confirm* change content:
they are applied only when the caller passes a choice for the fault, under its
`key` (this fault) or its `code` (every fault of that kind). A cycle in the
stratigraphic order and two different nodes with one id are never cured
unless somebody chooses: they are an archaeologist's decisions. A type the
library does not know is kept and said: it may come from a newer version.

**What the file keeps set aside** (MICRO-EXT2). `set_aside` is a section of the
em.json outside its graphs, for what cannot stand in one. The repairer lists
every item, says why it cannot go back or what changed, and proposes the cure
as a choice; without a choice nothing moves, not even when the missing end is
there again. `reinstate` puts the item back in its graph; `link` turns an edge
whose ends are now in two graphs into a link between them; `untyped` keeps a
node, or an edge, without a type as an untyped node or a generic connection;
`new_id` puts an item whose id is missing or taken in the graph under a new id,
always the same for the same item; `drop` takes it out of the file, into the
remnants. Nodes go first, so an edge that waits for one can follow in the same
repair.

**A cut file** keeps every *complete* record before the cut. Only the spine of
the document — the document, its header, the graphs, a graph, its lists of
nodes, edges and links, its layout — is closed where the file stops; a node,
an edge, a header value is either whole or not there. The record the cut fell
in, and everything after it, goes to the remnants as the characters it was.

**With a good copy beside it** (`reference=`, an earlier revision of the same
file): the parts the damaged file cannot give are taken from it, each one an
`Action` with `source == "reference"`. Only what came *after* the cut is taken
— the records of the reference that follow the last record the damaged file
still has; those before it were read, so their absence is the newer version's.
Where both versions can be read and differ, the damaged one wins: it is the
more recent. A file of which nothing can be read (empty, zeros) becomes the
reference, as it was. The `version` block is never taken from the reference:
it describes another revision; but when the cut took the damaged file's own
block, the count goes on from the reference's (see the trace).

**The trace.** The act is recorded with what the model already has: the
project's version (`container.ProjectVersion`). When the repaired content is
not the content the file's version signed, the new document is a new version
— `number + 1`, `id` the digest of the repaired content, `was_revision_of` the
old id, `modified_at` the instant of the repair (`at`, now by default). The
old id is not recomputed: it is listed in `invalid_signatures`. A file with no
version block gets none: no «version 1» is opened for a file that has had
others. Nothing is written in `node.data`; a node a choice changed that
carries `validated_by` is listed in `invalid_signatures` too.
The new file keeps the indentation and the escaping of the original.

**The version lost in the cut** (MICRO-RIP4). The `version` block is at the
end of the file, so a cut file almost always loses it. With a good copy
beside it that has a version, the repaired document takes the copy's number
and goes on: `number` = the copy's + 1, `was_revision_of` = the copy's id
(an `Action` `repair.version` with `source == "reference"`). It is a true
genealogy that skips the versions between the two, if there were any, and
the action says so. Without a copy, or with a copy without a version, the
loss is said (`Loss` `repair.version`) and the next save starts the count
again.

**A repaired file says it** (MICRO-RIP4). Every repair that changes the file
appends one short entry to `header.repairs`, also in a file without a
`version` block:

```json
"repairs": [
  {"at": "2026-12-26T09:00:00Z", "tool": "s3dgraphy.repair",
   "version": "1.6.0.dev243", "ways": ["safe", "reference"],
   "lost": 1, "recovered": 12, "set_aside": 1,
   "note": "Repaired with s3dgraphy 1.6.0.dev243 (safe cures, a good copy): 1 piece lost, 12 recovered from the good copy, 1 set aside."}
]
```

- `ways` — `safe` (a safe cure was applied or something was set aside),
  `choices` (a cure the caller chose), `reference` (parts taken from a good
  copy), in this order;
- `lost` — the entries of `RepairResult.lost`, those the file still keeps
  aside included (the sentence of `note` counts them apart); `recovered` — the parts taken
  from the good copy (`Action.source == "reference"`, the version aside);
  `set_aside` — the remnants;
- no person's name: the repairer does not know who ran it, and the note is
  about the file.

Not `header.note` (a person's free note, which a tool must not overwrite) nor
`header.derived_from` (where the content came from, which a repair does not
change): both stay as they were. The header is not content
(`container.content_digest` does not read it), so the note makes no version
and repairing a repaired file that needs nothing adds nothing. The container
keeps every header key it does not own, so `parse_container` /
`build_container` (and `load_container_file` / `save_container_file`) keep the
note, also for a legacy single-graph file. A container whose header was
missing or empty gets the reader's default (`format` em.json, `version` 1.0)
to hold it. `repair.cure.repair_note(result, at=…)` builds the entry.

## Command line

```
python -m s3dgraphy.repair file.em.json                 # the diagnosis
python -m s3dgraphy.repair file.em.json --out new.em.json
python -m s3dgraphy.repair file.em.json --out new.em.json \
       --reference yesterday.em.json --choose graph.order_cycle@g1:us3=drop:e4
```

`--out` applies the safe cures (and the `--choose` ones) and writes the new
file; it refuses to write on the original (also through another path or a
link) and on an existing file without `--force`. Beside the new file it writes
`new.em.json.repair.json`: findings, actions, losses, remnants, pending faults.
Exit status: 0 nothing to say, 1 faults found or repaired, 2 the file (or the
result) still does not open, or the command was refused.

## The codes

The severity, and what s3Dgraphy's reader does today with each fault, as
measured on the fixtures (`tests/fixtures/repair`, one file per fault).

<!-- codes:start -->
| Code | Severity | The fault | What the reader does today | Safe cure | Choices |
| --- | --- | --- | --- | --- | --- |
| `file.empty` | does_not_open | The file is empty | refuses (JSON error) | none; with a reference, the reference is the document | — |
| `file.zeros` | does_not_open | The file holds only zero bytes | refuses (JSON error) | none; with a reference, the reference is the document | — |
| `file.zero_tail` | does_not_open | The file ends with a run of zero bytes | refuses (JSON error) | drop the zero bytes, then read what is left | — |
| `file.zip` | does_not_open | The file is a zip archive, not JSON | refuses (UTF-8 error) | read the one JSON file inside | `member:<name>` |
| `file.bom` | does_not_open | The file starts with a byte-order mark or is UTF-16/UTF-32 | refuses (JSON error) | decode it; the characters do not change | — |
| `file.encoding` | does_not_open | Some bytes are not UTF-8 | refuses (UTF-8 error) | each unreadable byte becomes U+FFFD and is listed as lost | `cp1252` |
| `file.conflict_markers` | does_not_open | Git conflict markers are in the file | refuses (JSON error) | none | `ours`, `theirs` |
| `file.control_characters` | does_not_open | A text value holds a raw control character (a tab, a line break) | refuses (JSON error) | read it; the character is written escaped | — |
| `file.truncated` | does_not_open | The file stops in the middle | refuses (JSON error) | keep every complete record before the cut; the cut record goes to the remnants | — |
| `file.syntax_error` | does_not_open | The file is broken in the middle | refuses (JSON error) | keep every complete record before the break; the rest goes to the remnants | — |
| `file.trailing_data` | does_not_open | Something follows the end of the document | refuses (JSON error: extra data) | keep the document; what follows goes to the remnants | — |
| `file.nan` | does_not_open | A number is NaN or Infinity | opens (Python reads it); strict JSON readers refuse | none | `null` |
| `file.duplicate_keys` | opens_with_losses | The same key appears twice in one object | opens; the last value wins, the first is dropped without a word | when the file must be rewritten, the last wins (as every reader does) and the other goes to the remnants | `first`, `last` |
| `file.onedrive_conflict_copy` | to_review | The file name looks like a OneDrive conflict copy | opens | none: compare it with the other copy | — |
| `file.not_a_document` | does_not_open | The JSON is not an object | refuses | none; it goes to the remnants | — |
| `container.header_format` | does_not_open | The header does not say em.json (or its version is unreadable) | refuses | none | `declare` |
| `container.unknown_version` | does_not_open | The em.json major version is not one this library reads | refuses | none: open it with a newer tool | — |
| `container.newer_schema` | to_review | The schema version is newer than this library | opens; fields it does not know are ignored | none | — |
| `container.wrong_block` | does_not_open | A block of the file is of the wrong kind | refuses or skips the block | a list of graphs or of records keyed by id becomes the right kind; an unreadable block goes to the remnants | — |
| `container.missing_graph_id` | does_not_open | The graph has no graph_id | refuses | none | `use:<graph id>` |
| `container.duplicate_graph_id` | opens_with_losses | Two graphs of the container have the same graph_id | opens; the later graph replaces the earlier without a word | none | `member_key`, `keep:<member key>` |
| `container.missing_active_graph` | to_review | The active graph is not in the container | opens the first graph, with a warning | none | `use:<graph id>` |
| `container.version_mismatch` | to_review | The version id does not match the content | opens | none: the next save makes a new version | — |
| `graph.node_without_id` | opens_with_losses | A node has no id | sets it aside in the file, outside the graph, with a warning | the node goes to the file's `set_aside` section | — |
| `graph.node_without_type` | opens_with_losses | A node has no node_type | sets it aside in the file, outside the graph, with a warning | the node goes to the file's `set_aside` section | `untyped` |
| `graph.duplicate_node` | to_review | The same node is written twice, identical | opens; the copy is ignored | drop the identical copy | — |
| `graph.node_id_conflict` | opens_with_losses | Two different nodes have the same id | opens; the first is kept, the second set aside in the file, with a warning | none: an archaeologist decides | `keep_first`, `keep_last` |
| `graph.unknown_node_type` | to_review | A node type this library does not know | opens; kept as written (it may come from a newer version) | none | — |
| `graph.edge_without_type` | opens_with_losses | An edge has no edge_type | sets it aside in the file, outside the graph, with a warning | the edge goes to the file's `set_aside` section | — |
| `graph.unknown_edge_type` | to_review | An edge type this library does not know | opens; kept as written (it may come from a newer version) | none | — |
| `graph.dangling_edge` | opens_with_losses | An edge points to a node that is not in its graph | sets it aside in the file, outside the graph, with a warning | the edge goes to the file's `set_aside` section | — |
| `graph.dangling_link` | opens_with_losses | A link between graphs starts from a node that is not in its graph, or is not a link | sets it aside in the file, outside the graph, with a warning | the link goes to the file's `set_aside` section | — |
| `graph.duplicate_edge` | to_review | The same edge is written twice, identical | opens; the copy is refused, with a warning | drop the identical copy | — |
| `graph.edge_id_conflict` | opens_with_losses | Two different edges have the same id | opens; the second is set aside in the file, with a warning | none | `keep_first`, `keep_last` |
| `graph.duplicate_relation` | to_review | The same relation is written twice under two ids | opens; both are kept | none | `keep_first` |
| `graph.order_cycle` | to_review | The stratigraphic order goes round in a circle | opens; the chronology warns | none: an archaeologist decides | `drop:<edge id>` |
| `graph.epoch_reversed` | to_review | An epoch ends before it starts | opens | none | `swap` |
| `graph.set_aside_node` | to_review | The file keeps a node set aside, outside the graph | opens; the node stays in the file, in no graph | none: it never goes back by itself | `reinstate`, `untyped`, `new_id`, `drop` |
| `graph.set_aside_edge` | to_review | The file keeps an edge set aside, outside the graph | opens; the edge stays in the file, in no graph | none: it never goes back by itself | `reinstate`, `untyped`, `link`, `new_id`, `drop` |
| `graph.set_aside_link` | to_review | The file keeps a link between graphs set aside | opens; the link stays in the file, in no graph | none: it never goes back by itself | `reinstate`, `drop` |
| `repair.reference_unreadable` | to_review | The reference revision cannot be read either | - | none: nothing is taken from it | — |
| `repair.internal` | to_review | The repairer met something it could not examine | - | none | — |
<!-- codes:end -->

Actions that are not faults: `repair.from_reference` (a part taken from the
reference), `repair.version` (the new version).

## Measured

Copies of three real files (Sacello, Basilica Iulia, the Great Temple of
Sarmizegetusa) cut at 200 points each: always an outcome, never an exception,
nothing in the result that was not in the original, repairing twice gives the
same bytes (`tests/test_repair.py::test_real_files_cut_in_200_places`, with
`S3DGRAPHY_REPAIR_REAL_FILES`). On the largest (Basilica Iulia, 4.7 MB, 2993
nodes, 11 631 edges) a diagnosis takes about 0.2 s and a repair of a cut copy
at most 0.6 s.
