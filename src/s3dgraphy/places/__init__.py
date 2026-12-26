"""Where the files of a study live (MICRO-LF1, E.D. 26 Dec 2026).

The policy (E.D., 26 Dec 2026, 11:52 and 11:55, «Dove vivono i file di uno
studio»): the same bytes are worth the same wherever they are — the identity
is the fingerprint (sha256). What changes is the ROLE of the place: the place
of work (one per study), another place, an archive, a reference. A file is
SAFE when it is in at least two places, one of them off the computer.

* :mod:`.tree` — the standard folder tree has a version (point 1);
* :mod:`.roles` — the roles of the places, declared or deduced (point 2);
* :mod:`.count` — in how many places each file is (point 3);
* :mod:`.relink` — first the fingerprint, then the path (point 4);
* :mod:`.room_export` — from a room to a folder (point 5);
* :mod:`.manifest` — the list of a fixed version (point 6).

Logic only: no interface. The tools (EMStudio, EM Tools, StratiField) call it.
"""
