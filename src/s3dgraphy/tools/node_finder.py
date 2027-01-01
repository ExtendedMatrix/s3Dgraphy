"""N1 · find a StratiGraph node: this computer, the local network, the saved
ones, one typed by hand — and say in one sentence what to do.

Shared by EMStudio (through its bridge) and EM Tools, so the panel «Choose the
node» answers the same in both (decided by E.D., 4 Oct 2026).

**The local network without a new dependency** (measured 4 Oct 2026): Blender's
Python and the bridge's have no ``zeroconf``; macOS ships ``dns-sd`` and Linux
desktops ``avahi-browse``. :func:`browse_lan` asks whichever is there for
``_stratigraph._tcp`` and says which it used; with neither, it says that the
network cannot be browsed from here and the panel falls back to «this
computer» and the saved list — never a discovery pretending to have browsed.
A node announces itself only when its owner opened it to the network
(:data:`SERVICE`, ``stratigraph-server/scripts/personal_node.py --lan``).

**Windows** (MICRO-NDF1, 1 Jan 2027): there usually neither tool is installed,
so :func:`browse_mdns` asks the network itself, with the standard library
only (one multicast question to 224.0.0.251:5353, PTR → SRV/TXT/A, answered
to our own port as RFC 6762 §6.7 allows), and says ``how: "mdns"``. It reads
hostile answers without leaving: lengths are bounded, a compression pointer
must point backwards, and a malformed packet is dropped whole.

**The kind of node** (MICRO-NDF1): every row says ``kind`` (personal · field ·
institutional · node), ``parent`` and ``manager``, read from the node's card
``GET {base}/v1/node`` (``parent`` and ``managed_by``, stratigraph-server
MICRO-angolo-1); empty strings when the card is silent. Every node is probed
at once, and each probe stays within its ``timeout``.
"""

from __future__ import annotations

import json
import random
import re
import select
import shutil
import socket
import struct
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

#: the DNS-SD service type a StratiGraph node announces
SERVICE = "_stratigraph._tcp"

#: where a node on THIS computer answers: the personal node, the dev stack
#: (server port and Caddy), in this order
LOCAL_CANDIDATES = ("http://127.0.0.1:8777", "http://localhost:8000",
                    "https://em.localhost:8443/em")

SENTENCES = {
    "field": {"it": "In questa rete c'è un nodo da campo: {name}. Foto e modelli 3D da lì viaggiano svelti.",
              "en": "There is a field node on this network: {name}. Photos and 3D models travel fast from there."},
    "local": {"it": "Sul tuo computer c'è un nodo acceso: usalo per lavorare offline.",
              "en": "There is a node running on your computer: use it to work offline."},
    "lan": {"it": "C'è un nodo nella rete locale: entra in una sua stanza per lavorare con gli altri.",
            "en": "There is a node on the local network: enter one of its rooms to work with the others."},
    "saved": {"it": "Un nodo salvato risponde: puoi entrare nelle sue stanze.",
              "en": "A saved node answers: you can enter its rooms."},
    "none": {"it": "Nessun nodo trovato: lavora sul computer, potrai portare il progetto in una stanza più tardi.",
             "en": "No node found: work on this computer, you can bring the project into a room later."},
    "personal": {"it": "Nodo personale: i file restano nelle tue cartelle; tienile su un disco salvato.",
                 "en": "Personal node: the files stay in your folders; keep them on a backed-up disk."},
    "real_node": {"it": "Lavori con altri o vuoi il nodo sempre acceso: installalo su un mini-PC del laboratorio.",
                  "en": "Working with others, or want the node always on: install it on a mini-PC of the lab."},
}


def _get_json(url: str, timeout: float) -> Optional[Dict[str, Any]]:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}),
                                    timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 — not there, not JSON, refused: no answer
        return None


#: the kinds a node declares on its card (stratigraph-server ``app/node_kind.py``);
#: ``node`` is «not declared», and also what an unreachable node is called here
KINDS = ("personal", "field", "institutional", "node")

#: what is kept of a free text read from a node's card
_CARD_TEXT_MAX = 200


def _card_text(value: Any) -> str:
    return value.strip()[:_CARD_TEXT_MAX] if isinstance(value, str) else ""


def _both(a: Callable[[], Any], b: Callable[[], Any]) -> Tuple[Any, Any]:
    """Run two calls at once (two HTTP questions to the same node)."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        fa, fb = pool.submit(a), pool.submit(b)
        return fa.result(), fb.result()


def probe(base: str, *, timeout: float = 2.0,
          fetch: Optional[Callable[[str, float], Optional[Dict[str, Any]]]] = None) -> Dict[str, Any]:
    """What a node at ``base`` says of itself: reachable, version, profile, the
    ways in (``/v1/auth-config``) and its kind, parent and manager (``/v1/node``).
    All of it within ``timeout``: the calls share one deadline, and the last two
    leave together. ``fetch`` replaces the network (tests)."""
    get = fetch or _get_json
    base = base.rstrip("/")
    deadline = time.monotonic() + timeout

    def ask(path: str) -> Optional[Dict[str, Any]]:
        left = deadline - time.monotonic()
        if left < 0.05:
            return None
        answer = get(f"{base}{path}", left)
        return answer if isinstance(answer, dict) else None

    health = ask("/health") or ask("/v1/health")
    out: Dict[str, Any] = {"url": base, "reachable": bool(health and health.get("ok", True)),
                           "kind": "node", "parent": "", "manager": ""}
    if not out["reachable"]:
        return out
    out["version"] = str(health.get("version") or "")
    out["s3dgraphy"] = str(health.get("s3dgraphy") or "")
    out["profile"] = str(health.get("profile") or ("dev" if health.get("auth") in ("dev", "none")
                                                   else "node"))
    out["rooms"] = health.get("rooms")
    auth, card = _both(lambda: ask("/v1/auth-config"), lambda: ask("/v1/node"))
    auth, card = auth or {}, card or {}
    ways = []
    if auth.get("enforcing"):
        ways.append("node_password")
        if auth.get("orcid_idp_ready"):
            ways.append("orcid")
    else:
        ways.append("open")                       # dev / personal: no identity asked
    out["ways_in"] = ways
    kind = card.get("kind") or health.get("kind") or \
        ("personal" if out["profile"] == "personal" else "node")
    out["kind"] = kind if kind in KINDS else "node"
    out["parent"] = _card_text(card.get("parent"))
    out["manager"] = _card_text(card.get("managed_by") or card.get("manager"))
    out["title"] = _card_text(card.get("name"))
    return out


def parse_dns_sd(text: str, service: str = SERVICE) -> List[Dict[str, str]]:
    """The instances of ``dns-sd -B _stratigraph._tcp`` output (macOS);
    ``service`` is another type to read (``_emstudio._tcp``, MICRO-NDF2)."""
    out = []
    for line in text.splitlines():
        m = re.match(r"^\S+\s+Add\s+\S+\s+\S+\s+(\S+)\.\s+" + re.escape(service) + r"\.\s+(.+)$",
                     line.strip())
        if m:
            out.append({"domain": m.group(1), "name": m.group(2).strip()})
    return out


def parse_avahi(text: str) -> List[Dict[str, str]]:
    """The resolved lines of ``avahi-browse -rpt _stratigraph._tcp`` (Linux):
    ``=;iface;proto;name;type;domain;host;address;port;txt``."""
    out = []
    for line in text.splitlines():
        parts = line.split(";")
        if len(parts) >= 9 and parts[0] == "=":
            out.append({"name": parts[3], "host": parts[6], "address": parts[7], "port": parts[8],
                        "txt": parts[9] if len(parts) > 9 else ""})
    return out


def url_of(host: str, port: str, txt: str = "") -> str:
    """The node's address from what DNS-SD gives: host, port and the TXT keys
    ``scheme`` (default ``http``) and ``path`` (default none). The personal node
    announces ``path=/``; the dev stack behind Caddy announces ``scheme=https
    path=/em`` (``fcn-up.sh``), because that port answers https and the API
    lives under ``/em`` — ``http://host:8443`` would be a node that never answers."""
    keys = dict(m.groups() for m in re.finditer(r'"?([A-Za-z][\w-]*)=([^"\s]*)"?', txt or ""))
    scheme = keys.get("scheme") if keys.get("scheme") in ("http", "https") else "http"
    path = (keys.get("path") or "").rstrip("/")
    if path and not path.startswith("/"):
        path = "/" + path
    return f"{scheme}://{host.rstrip('.')}:{port}{path}"


# ---------------------------------------------------------------- mDNS, by hand
#: where mDNS questions go (RFC 6762)
MDNS_GROUP, MDNS_PORT = "224.0.0.251", 5353
_T_A, _T_PTR, _T_TXT, _T_SRV = 1, 12, 16, 33
#: bounds on what a packet may make us read
_MAX_PACKET = 9000
_MAX_RECORDS = 64
_MAX_NAME = 255
_MAX_TXT_KEYS = 32
_MAX_INSTANCES = 32


class MalformedPacket(ValueError):
    """A DNS packet that cannot be read within the bounds; dropped whole."""


def _labels(name: str) -> Tuple[str, ...]:
    return tuple(x for x in name.rstrip(".").split(".") if x)


def _encode_name(labels: Iterable[str]) -> bytes:
    out = b""
    for label in labels:
        raw = label.encode("utf-8")
        if not 0 < len(raw) <= 63:
            raise ValueError(f"label of {len(raw)} bytes")
        out += bytes([len(raw)]) + raw
    if len(out) + 1 > _MAX_NAME:
        raise ValueError("name too long")
    return out + b"\x00"


def mdns_query(questions: Iterable[Tuple[Tuple[str, ...], int]], qid: int = 0) -> bytes:
    """A DNS question packet: ``questions`` are ``(labels, type)``, class IN."""
    qs = list(questions)
    body = b"".join(_encode_name(n) + struct.pack("!HH", t, 1) for n, t in qs)
    return struct.pack("!HHHHHH", qid & 0xFFFF, 0, len(qs), 0, 0, 0) + body


def _read_name(data: bytes, pos: int) -> Tuple[Tuple[str, ...], int]:
    """The labels at ``pos`` and where the name ends. A compression pointer must
    point before the label it replaces, so no chain of pointers can loop."""
    labels: List[str] = []
    total, end, floor = 0, None, pos
    while True:
        if pos >= len(data):
            raise MalformedPacket("name runs past the packet")
        n = data[pos]
        if n == 0:
            return tuple(labels), (end if end is not None else pos + 1)
        if n & 0xC0 == 0xC0:
            if pos + 1 >= len(data):
                raise MalformedPacket("cut pointer")
            target = ((n & 0x3F) << 8) | data[pos + 1]
            if target >= floor:
                raise MalformedPacket("pointer that does not point backwards")
            if end is None:
                end = pos + 2
            pos = floor = target
            continue
        if n & 0xC0:
            raise MalformedPacket("unknown label type")
        if pos + 1 + n > len(data):
            raise MalformedPacket("label runs past the packet")
        total += n + 1
        if total > _MAX_NAME:
            raise MalformedPacket("name too long")
        labels.append(data[pos + 1:pos + 1 + n].decode("utf-8", "replace"))
        pos += 1 + n


def parse_mdns(data: bytes) -> List[Dict[str, Any]]:
    """The resource records of a DNS answer (answers, authority, additional):
    ``{name, type, data}``, where ``data`` is labels (PTR), ``{port, target}``
    (SRV), a list of ``key=value`` strings (TXT) or a dotted address (A).
    Raises :class:`MalformedPacket`; other record types are skipped."""
    if not 12 <= len(data) <= _MAX_PACKET:
        raise MalformedPacket("packet size")
    _id, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", data[:12])
    if not flags & 0x8000:
        return []                                   # a question, not an answer
    if qd > _MAX_RECORDS or an + ns + ar > _MAX_RECORDS:
        raise MalformedPacket("too many records")
    pos = 12
    for _ in range(qd):
        _name, pos = _read_name(data, pos)
        pos += 4
    out: List[Dict[str, Any]] = []
    for _ in range(an + ns + ar):
        name, pos = _read_name(data, pos)
        if pos + 10 > len(data):
            raise MalformedPacket("record header runs past the packet")
        rtype, _rclass, _ttl, rdlen = struct.unpack("!HHIH", data[pos:pos + 10])
        pos += 10
        rd_end = pos + rdlen
        if rd_end > len(data):
            raise MalformedPacket("record data runs past the packet")
        if rtype == _T_PTR:
            target, _ = _read_name(data, pos)
            out.append({"name": name, "type": rtype, "data": target})
        elif rtype == _T_SRV:
            if rdlen < 7:
                raise MalformedPacket("short SRV")
            _prio, _weight, port = struct.unpack("!HHH", data[pos:pos + 6])
            target, _ = _read_name(data, pos + 6)
            out.append({"name": name, "type": rtype, "data": {"port": port, "target": target}})
        elif rtype == _T_TXT:
            keys, i = [], pos
            while i < rd_end and len(keys) < _MAX_TXT_KEYS:
                n = data[i]
                if i + 1 + n > rd_end:
                    raise MalformedPacket("TXT string runs past its record")
                if n:
                    keys.append(data[i + 1:i + 1 + n].decode("utf-8", "replace"))
                i += 1 + n
            out.append({"name": name, "type": rtype, "data": keys})
        elif rtype == _T_A and rdlen == 4:
            out.append({"name": name, "type": rtype, "data": socket.inet_ntoa(data[pos:rd_end])})
        pos = rd_end
    return out


class _UdpMdns:
    """One UDP socket on a port of our own: questions go to the mDNS group and
    the answers come back to us (legacy unicast, RFC 6762 §6.7) — no need to
    share port 5353 with the system's own responder."""

    def __init__(self) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        self.sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        self.sock.bind(("", 0))
        self.sock.setblocking(False)

    def send(self, packet: bytes) -> None:
        self.sock.sendto(packet, (MDNS_GROUP, MDNS_PORT))

    def recv(self, wait: float) -> Optional[bytes]:
        ready, _, _ = select.select([self.sock], [], [], max(0.0, wait))
        if not ready:
            return None
        data, _addr = self.sock.recvfrom(_MAX_PACKET + 1)
        return data

    def close(self) -> None:
        self.sock.close()


def browse_mdns(timeout: float = 3.0, *, transport: Optional[Any] = None,
                service: str = SERVICE, raw: bool = False) -> Dict[str, Any]:
    """The nodes that announce ``service``, asked with the standard library.

    → ``{how: "mdns", found: [{name, url, address?}], note}``. The window lasts
    ``timeout`` seconds; an instance whose SRV did not come with the PTR is
    asked again (SRV, TXT), its host's address once more (A). ``transport``
    replaces the network (tests): ``send(bytes)``, ``recv(wait) -> bytes|None``.
    Nothing raises out of here: a failure is a ``note``. With ``raw`` every
    row also says ``host``, ``port`` and ``txt`` (the list of ``key=value``)."""
    svc = _labels(service) + ("local",)
    svc_key = tuple(x.lower() for x in svc)
    instances: Dict[Tuple[str, ...], Dict[str, Any]] = {}   # full labels → what we know
    addresses: Dict[Tuple[str, ...], str] = {}
    asked: set = set()
    note = ""
    net = None
    try:
        net = transport or _UdpMdns()
        qid = random.randint(1, 0xFFFF)
        net.send(mdns_query([(svc, _T_PTR)], qid))
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            try:
                packet = net.recv(min(left, 0.25))
            except OSError:
                break
            if packet is None:
                continue
            try:
                records = parse_mdns(packet)
            except (MalformedPacket, struct.error, IndexError, ValueError):
                continue                                       # dropped whole
            for r in records:
                key = tuple(x.lower() for x in r["name"])
                if r["type"] == _T_PTR and key == svc_key:
                    target = r["data"]
                    if (len(target) > len(svc) and tuple(x.lower() for x in target[-len(svc):]) == svc_key
                            and len(instances) < _MAX_INSTANCES):
                        instances.setdefault(tuple(x.lower() for x in target),
                                             {"labels": target})
                elif r["type"] in (_T_SRV, _T_TXT) and key[-len(svc):] == svc_key and len(key) > len(svc):
                    if key not in instances and len(instances) < _MAX_INSTANCES:
                        instances[key] = {"labels": r["name"]}   # SRV without PTR: still ours
                    if key in instances:
                        instances[key]["srv" if r["type"] == _T_SRV else "txt"] = r["data"]
                elif r["type"] == _T_A and len(addresses) < _MAX_INSTANCES:
                    addresses.setdefault(key, r["data"])
            ask = []
            for key, inst in instances.items():
                if "srv" not in inst and ("srv", key) not in asked:
                    asked.add(("srv", key))
                    ask += [(inst["labels"], _T_SRV), (inst["labels"], _T_TXT)]
                srv = inst.get("srv")
                if srv:
                    host = tuple(x.lower() for x in srv["target"])
                    if host not in addresses and ("a", host) not in asked and srv["target"]:
                        asked.add(("a", host))
                        ask.append((srv["target"], _T_A))
            if ask:
                try:
                    net.send(mdns_query(ask[:8], qid))
                except (OSError, ValueError):
                    pass
    except Exception as exc:  # noqa: BLE001 — no network, no multicast: say it
        note = f"mDNS: {exc}"
    finally:
        if net is not None and transport is None:
            try:
                net.close()
            except Exception:  # noqa: BLE001
                pass
    found = []
    for key, inst in instances.items():
        srv = inst.get("srv")
        if not srv or not srv["target"]:
            continue
        host = ".".join(srv["target"])
        row = {"name": inst["labels"][0],
               "url": url_of(host, str(srv["port"]), " ".join(inst.get("txt") or []))}
        addr = addresses.get(tuple(x.lower() for x in srv["target"]))
        if addr:
            row["address"] = addr
        if raw:
            row.update(host=host, port=srv["port"], txt=list(inst.get("txt") or []))
        found.append(row)
    return {"how": "mdns", "found": found, "note": note}


def browse_lan(timeout: float = 3.0, *, tool: Optional[str] = None,
               runner: Optional[Callable[..., Any]] = None) -> Dict[str, Any]:
    """The nodes that announce themselves on the local network.

    → ``{how, found: [{name, url?}], note}``: ``how`` is ``dns-sd``,
    ``avahi-browse`` or, when this computer has neither (Windows, as a rule),
    ``mdns`` — the question asked by :func:`browse_mdns`. ``tool`` and
    ``runner`` replace what this computer has (tests)."""
    run = runner or subprocess.run
    tool = tool or ("avahi-browse" if shutil.which("avahi-browse")
                    else "dns-sd" if shutil.which("dns-sd") else "mdns")
    if tool == "mdns":
        return browse_mdns(timeout)
    if tool == "avahi-browse":
        try:
            done = run(["avahi-browse", "-rpt", SERVICE], capture_output=True, text=True,
                       timeout=timeout)
            found = [{"name": f["name"], "url": url_of(f["host"], f["port"], f.get("txt", ""))}
                     for f in parse_avahi(done.stdout)]
            return {"how": "avahi-browse", "found": found, "note": ""}
        except Exception as exc:  # noqa: BLE001
            return {"how": "avahi-browse", "found": [], "note": str(exc)}
    if tool == "dns-sd":
        try:
            done = run(["dns-sd", "-B", SERVICE, "local."], capture_output=True, text=True,
                       timeout=timeout)
            text = done.stdout
        except subprocess.TimeoutExpired as exc:          # dns-sd browses until killed
            text = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        except Exception as exc:  # noqa: BLE001
            return {"how": "dns-sd", "found": [], "note": str(exc)}
        found, names = [], []
        for inst in parse_dns_sd(text):          # one line per interface: once per name
            if inst["name"] not in names:
                names.append(inst["name"])
        for name in names:
            inst = {"name": name}
            url = resolve_dns_sd(inst["name"], timeout=timeout, runner=runner)
            found.append({"name": inst["name"], **({"url": url} if url else {})})
        return {"how": "dns-sd", "found": found, "note": ""}
    return {"how": "none", "found": [],
            "note": "this computer has neither dns-sd nor avahi-browse: the local "
                    "network cannot be browsed from here (type the address)"}


def resolve_dns_sd_raw(name: str, *, service: str = SERVICE, timeout: float = 3.0,
                       runner: Optional[Callable[..., Any]] = None) -> Optional[Tuple[str, str, str]]:
    """``dns-sd -L <name> <service>`` → ``(host, port, txt)``, or None. The TXT
    record is the line after «can be reached at» (MICRO-NDF2: shared with the
    EMStudio finder)."""
    run = runner or subprocess.run
    try:
        done = run(["dns-sd", "-L", name, service, "local."], capture_output=True, text=True,
                   timeout=timeout)
        text = done.stdout
    except subprocess.TimeoutExpired as exc:
        text = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
    except Exception:  # noqa: BLE001
        return None
    m = re.search(r"can be reached at (\S+?)\.?:(\d+)[^\n]*\n?([^\n]*)", text or "")
    if not m:
        return None
    txt = m.group(3) if "=" in m.group(3) and "can be reached" not in m.group(3) else ""
    return m.group(1), m.group(2), txt


def resolve_dns_sd(name: str, *, timeout: float = 3.0,
                   runner: Optional[Callable[..., Any]] = None) -> Optional[str]:
    """``dns-sd -L <name>`` → ``<scheme>://<host>:<port><path>`` (:func:`url_of`;
    the TXT record is the line after «can be reached at»), or None."""
    got = resolve_dns_sd_raw(name, timeout=timeout, runner=runner)
    return url_of(*got) if got else None


def _with_card_keys(row: Dict[str, Any]) -> Dict[str, Any]:
    """Every row says its kind, parent and manager, even from a prober of its own."""
    row.setdefault("kind", "node")
    row.setdefault("parent", "")
    row.setdefault("manager", "")
    return row


def find_nodes(*, saved: Iterable[str] = (), typed: str = "", lan: bool = True,
               timeout: float = 2.0, prober: Optional[Callable[[str], Dict[str, Any]]] = None,
               browser: Optional[Callable[[], Dict[str, Any]]] = None,
               lang: str = "it") -> Dict[str, Any]:
    """«Choose the node»: four groups, each node probed, and the sentence.

    → ``{local: [...], lan: [...], saved: [...], typed: [...], lan_how, lan_note,
    suggestion, suggestion_key}``; each node ``{url, reachable, version,
    profile, ways_in, kind, parent, manager, …}``.

    Every node is probed at once (and the network browsed meanwhile): six
    saved nodes that are off cost one ``timeout``, not six (MICRO-NDF1,
    measured 24.1 s in a row with ``timeout=2``)."""
    look = prober or (lambda u: probe(u, timeout=timeout))
    lang = lang if lang in ("it", "en") else "en"
    saved = [u for u in saved if u]
    first = list(LOCAL_CANDIDATES) + [u for u in saved] + ([typed] if typed.strip() else [])
    with ThreadPoolExecutor(max_workers=min(16, len(first) + 1)) as pool:
        lan_job = pool.submit(browser or (lambda: browse_lan(timeout + 1))) if lan else None
        jobs = [pool.submit(look, u) for u in first]
        probed = [_with_card_keys(j.result()) for j in jobs]
        lan_answer = lan_job.result() if lan_job else {"how": "off", "found": [], "note": ""}
    by_url = dict(zip(first, probed))
    local = [p for p in probed[:len(LOCAL_CANDIDATES)] if p["reachable"]]
    seen = {p["url"] for p in local}
    wanted = []
    for f in lan_answer["found"]:
        if f.get("url") and f["url"] not in seen and f["url"] not in [w["url"] for w in wanted]:
            wanted.append(f)
    if wanted:
        with ThreadPoolExecutor(max_workers=min(16, len(wanted))) as pool:
            lan_probed = list(pool.map(look, [f["url"] for f in wanted]))
    else:
        lan_probed = []
    lan_nodes = []
    for f, p in zip(wanted, lan_probed):
        p = _with_card_keys(dict(p))
        p["name"] = f["name"]
        lan_nodes.append(p)
        seen.add(f["url"])
    saved_nodes = [by_url[u] for u in saved if u.rstrip("/") not in seen]
    typed_nodes = [by_url[typed]] if typed.strip() else []
    field_near = [p for p in lan_nodes if p["reachable"] and p.get("kind") == "field"]
    if local:
        key = "personal" if any(p.get("profile") == "personal" for p in local) else "local"
    elif field_near:
        key = "field"
    elif any(p["reachable"] for p in lan_nodes):
        key = "lan"
    elif any(p["reachable"] for p in saved_nodes + typed_nodes):
        key = "saved"
    else:
        key = "none"
    sentence = SENTENCES[key][lang]
    if key == "field":
        sentence = sentence.format(name=field_near[0].get("title") or field_near[0].get("name")
                                   or field_near[0]["url"])
    return {"local": local, "lan": lan_nodes, "saved": saved_nodes, "typed": typed_nodes,
            "lan_how": lan_answer["how"], "lan_note": lan_answer["note"],
            "suggestion_key": key, "suggestion": sentence,
            "real_node": SENTENCES["real_node"][lang]}
