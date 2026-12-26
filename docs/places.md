# Where the files of a study live

*MICRO-LF1, decisions of E.D., 26 December 2026 (11:31, 11:52, 11:55).
Module: `s3dgraphy.places`. Logic only: the tools (EMStudio, EM Tools,
StratiField) draw the interface.*

## The policy in four lines

- **The same bytes are worth the same wherever they are.** There are no
  "originals" and "copies": the identity of a file is its fingerprint
  (sha256). A disk can break and the server survive, or the reverse.
- What changes is the **role of the place**: the place of *work* (one per
  study, where new versions are born), *another place* (redundancy, or work
  without a network), an *archive* (long-term, never modified), a *reference*
  (somewhere else, not ours to answer for).
- A file is looked for **by fingerprint first, then by path**. A broken path
  with a known fingerprint is *proposed*, never corrected on its own.
- A file is **safe** when it is in **at least two places, one of them off the
  computer**. Two folders on one disk are one place. A version that can be
  remade from its master does not raise the warning. OneDrive counts as off
  the computer, but is said **synced**: it protects from a broken disk, not
  from a deletion.

## 1 · The standard tree has a version — `places.tree`

The versions are data, `src/s3dgraphy/JSON_config/em_project_tree_versions.json`:

| version | date | folders |
|---|---|---|
| `1` | 4 Oct 2026 (C1) | `EM/ EM/DosCo EM/proxies RB SB RM` |
| `2` (current) | 27 Oct 2026 (V4) | the same + `GIS`; variants in `<part>/versions/` |

A new version is a new entry, with `previous` and `moved` (where the folders
of the version before it went). A study declares the version it follows:

```json
"header": {"project_tree": {"version": "2"}}
```

Without a declaration it follows the current one; a version this library does
not know is said (`known: false`) and the current one is used to look.

```python
from s3dgraphy.places import tree
tree.declared_version(container)        # {'version': '2', 'declared': False, 'known': True}
tree.recognise("/…/Basilica Iuilia General")["mapping"]
# {'EM': '06_EM', 'EM/DosCo': '06_EM/DosCo', 'RB': '05_RB', 'SB': '07_SB', 'RM': None, …}
tree.distance(root)                     # missing, renamed (numbered), extra folders, score
tree.translate("EM/DosCo/D.01.jpg", "1", "3")   # across versions, both ways
tree.actual_path("RB/x.glb", root)      # '05_RB/x.glb' in a numbered tree
tree.create(parent, "Scavo", vid="2")   # through project_tree.create_project
```

The numbered forms (`06_EM`, `05_RB`, `07_SB`) are recognised; a plain name
wins over a numbered one, two numbered candidates are reported as ambiguous.
`project_tree.find_project_root` and `search_bases` now find a numbered
project, so the one resolver (`resources.locate`) looks in `06_EM`, `05_RB` …

## 2 · The roles of the places — `places.roles`

Declared once per study, in the em.json header (nothing is written on the
nodes):

```json
"places": {
  "work": "room",
  "places": [
    {"id": "room", "kind": "room", "node": "https://node.example", "room": "templu"},
    {"id": "folder", "kind": "folder", "where": "."},
    {"id": "lacie", "kind": "volume", "volume": "uuid:…", "label": "LaCie"}
  ],
  "exceptions": [{"resource": "res_lod0", "work": "lacie", "why": "the 120 GB master"}]
}
```

`declare(container, places, work=…, exceptions=…)` refuses a second place of
work and an exception naming an undeclared place, writing nothing.
`study_places(study, em_json=…, opened_from=…)` reads the declaration, or
**deduces** the roles and says so (`declared: false`, `reason`):

- opened from a room → that room is the place of work;
- most resources pointing first at one room's store (the study was brought
  into it with `room_import`) → that room, and the folder is another place;
- otherwise the folder.

`residency` alone says `resident` both for a copy on the disk and for one in
a room's store. `residency_detail(resource)` reads each address and says what
the written residency means there — `on_disk` (with `synced` when the folder
is OneDrive/iCloud/Dropbox), `in_room_store`, `in_synced_cloud`, `in_bucket`,
`archived`, `elsewhere` — without rewriting anything.

## 3 · In how many places each file is — `places.count`

```python
r = file_places(container, em_json=path)          # check="size" by default
r["summary"]["sentence"]
# '22 files in one place only, 2 in none; 488 of 512 safe (two places, one off
#  the computer), 488 of them only through a synchronised cloud; 346 remakeable
#  versions not counted'                            (Templu Mare v17)
```

One row per fingerprint (the same bytes named by several resources are one
file), with every place: `id`, `kind`, `role`, `how` (`bytes`: hashed now, or a
room's store answering for the sha256; `size`: a stat; `present`; `declared`:
only an address), `verified_at`, `off_computer`, `synced`.

- Two paths on the same volume are one place; a volume is identified by its
  UUID (macOS `diskutil`) or its device, never by its mount path — an external
  disk is the same place under `/Volumes/LaCie` and `/Volumes/LaCie 1`.
- A folder synchronised by OneDrive is disk **and** cloud. A placeholder (the
  bytes only in the cloud) is never read and counts only in the cloud.
- Web pages and somebody else's shares are references: listed, never counted.
- Classes: `master`, `survey`, `document`, `other`, `remakeable` (tier
  `distribution`, a file in `versions/`, a `<model>@<use>` name).
- `node_has(node, room, hex)` asks a room's store; without it the store
  address is `declared`.

## 4 · First the fingerprint, then the path — `places.relink`

```python
got = propose_relinks(container, "/…/EM/old_versions/TempluMare_v14.em.json")
got["summary"]["sentence"]
# '0 of 882 paths found from old_versions/; 882 of the 882 missing are found
#  from ../ (one folder up)'
```

Proposal kinds: `changed` (the path is there with other bytes: a new version,
never an overwrite), `moved` / `renamed` (the bytes found elsewhere by
sha256), `rebase` (a group found from a folder above, each file then
recognised: `exact`, `size`, `name`, `differs`), `path_only`.
`apply_relinks(container, proposals, accept=[ids], confirmed=True)` writes
only what a person accepted, never a `changed` one.

## 5 · From a room to a folder — `places.room_export`

The twin of `room_import`:

```python
room_export(node, room, "/…/Scavo", mode="keep", token=…)        # the room stays the place of work
room_export(node, room, "/…/Scavo", mode="standalone", token=…)  # the folder becomes it
```

- the graph and every file of the room's store land in the standard tree,
  back where they were before going up (the path `room_import` kept as a
  second address) or in the folder of their kind;
- paths are relative to `EM/`;
- each file is downloaded to `.part`, its sha256 checked, then renamed; a file
  already there with the same bytes is not downloaded, one with other bytes is
  never overwritten (the new one lands as `<stem>.<hex8><ext>`);
- a journal (`.em_room_export.json`) resumes a cut run;
- a file under a running embargo stays in the room and is named in the report;
- `keep`: the room's address first, the folder's second, `header.places` work
  = room; `standalone`: the folder's first, the room's second, work = folder,
  with `header.places.origin` = node, room, cursor, version, date.

## 6 · The list of a fixed version — `places.manifest`

```python
pin = pin_version(container)
man = fixed_version_manifest(container, em_json=path, pin=pin)
write(man, folder)                 # em-fixed-version.json + SHA256SUMS
verify_fixed_version(man, root)    # later: ok / missing / size / changed
zenodo_deposit_form(man)           # only the form of a deposit: no network call
```

Every cited file found here with its path (relative to the project), sha256
and md5 read now, size, class, resources and places; `withheld` (embargo) and
`not_here`; a file whose bytes are not its stamp's is listed as it is, with
`changed_since_stamp`.

## Measured (26 Dec 2026, read only, E.D.'s Mac)

| study | what | time |
|---|---|---|
| Templu Mare v17 (999 resources) | `file_places`, size check | 0.2 s |
| Templu Mare v17 | `file_places`, bytes check | 3.7 s |
| Templu Mare v17 | `propose_relinks` (130 changed found) | 0.8 s |
| Templu Mare v14 in `old_versions/` | `propose_relinks` (882 rebase) | 0.8 s |
| Templu Mare v17 | `fixed_version_manifest` (643 files, 10.0 GB) | 17.6 s |
| Basilica (`06_EM`) | `fixed_version_manifest` (2 files, 5.5 GB) | 7.8 s |
