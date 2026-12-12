"""The NAME of a person from their ORCID iD — MICRO-PT50 (E.D., 12 Dec 2026).

The dashboard of a study (EMStudio, «who wrote in the graph») shows the stamps
of the editors, which are ORCID iDs. The graph names an ORCID when one of its
authors carries it; the others stayed bare iDs. E.D. (on the report of
MICRO-PT47): resolve the name with the authority resolver, OFFLINE-FIRST, with
a cache, once; when nobody answers, the ORCID stays.

The same posture as :mod:`s3dgraphy.authorities.resolver`:

* **offline first** — the answer is read from the LOCAL authority directory
  (:func:`~s3dgraphy.authorities.resolver.local_authorities_dir`, file
  ``orcid_names.json``), never from the package: a person's name taken from
  their public record is held for our own work, not redistributed;
* **online only when asked** (``online=True``) — the public ORCID registry
  (``https://pub.orcid.org/v3.0/<iD>/person``, no token, the PUBLIC part of
  the record only); a name found is written to the cache, so it is asked once;
  a record with no public name, a refusal or no network gives ``None`` (and is
  remembered for this process only, so it is asked again another day);
* **nothing is written in the graph**: the name is a reading for an interface,
  the stamp stays the ORCID.

``fetch`` replaces the network in the tests.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from .resolver import local_authorities_dir

#: The file of the cache, in the local authority directory.
CACHE_FILE = "orcid_names.json"
#: The public API of the ORCID registry (no token: public data only).
ORCID_PUBLIC_API = "https://pub.orcid.org/v3.0"

#: iDs asked online without an answer, in this process (not on disk)
_MISSES: Dict[str, float] = {}


def _cache_path(cache_dir: Optional[Path] = None) -> Path:
    return Path(cache_dir) / CACHE_FILE if cache_dir else local_authorities_dir() / CACHE_FILE


def _read_cache(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _get_json(url: str, timeout: float) -> Optional[Dict[str, Any]]:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                   "User-Agent": "s3dgraphy-authorities"})
        with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 — a fixed https host
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 — refused, not JSON, no network: no answer
        return None


def name_from_person(person: Any) -> Optional[str]:
    """The display name of an ORCID ``/person`` record: the credit name when
    the person gave one, else given names and family name; ``None`` when the
    record shows no public name."""
    name = (person or {}).get("name") if isinstance(person, dict) else None
    if not isinstance(name, dict):
        return None

    def val(k: str) -> str:
        v = name.get(k)
        return str(v.get("value") or "").strip() if isinstance(v, dict) else ""

    credit = val("credit-name")
    if credit:
        return credit
    full = " ".join(x for x in (val("given-names"), val("family-name")) if x)
    return full or None


def orcid_name(orcid: Any, *, online: bool = False, timeout: float = 4.0,
               cache_dir: Optional[Path] = None,
               fetch: Optional[Callable[[str, float], Optional[Dict[str, Any]]]] = None
               ) -> Dict[str, Any]:
    """``{"orcid", "name", "source"}`` for an ORCID iD (bare or as a URL).

    ``source`` is ``"cache"`` (the local directory answered), ``"orcid"`` (the
    public registry answered now, and the cache keeps it) or ``None`` (no name:
    not in the cache and ``online`` off, or the registry did not answer).
    An iD that is not one gives ``{"orcid": None, ...}``."""
    from ..editorial import normalize_orcid  # noqa: PLC0415
    try:
        oid = normalize_orcid(orcid)
    except Exception:  # noqa: BLE001 — not an ORCID iD
        oid = None
    if not oid:
        return {"orcid": None, "name": None, "source": None}
    path = _cache_path(cache_dir)
    hit = _read_cache(path).get(oid)
    if isinstance(hit, dict) and isinstance(hit.get("name"), str) and hit["name"].strip():
        return {"orcid": oid, "name": hit["name"], "source": "cache"}
    if not online or oid in _MISSES:
        return {"orcid": oid, "name": None, "source": None}
    person = (fetch or _get_json)(f"{ORCID_PUBLIC_API}/{oid}/person", timeout)
    name = name_from_person(person)
    if not name:
        _MISSES[oid] = time.time()
        return {"orcid": oid, "name": None, "source": None}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = _read_cache(path)
        data[oid] = {"name": name, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                     "source": "pub.orcid.org"}
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                        encoding="utf-8")
    except OSError:
        pass   # a cache that cannot be written: the name is still the answer
    return {"orcid": oid, "name": name, "source": "orcid"}
