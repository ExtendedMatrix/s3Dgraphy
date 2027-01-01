"""NDF2 · an EMStudio announces itself on the local network, and Blender finds it.

For the knock (EMStudio PT191, EM Tools EMT-BUSSA): Blender on another computer
sees the EMStudio windows open on the network, asks to attach, and the two
screens show the same three words (:mod:`s3dgraphy.tools.knock_words`). It
lives here, next to :mod:`~s3dgraphy.tools.node_finder`, because it serves two
tools at once (MICRO-NDF2, 1 Jan 2027).

**Its own service type**, :data:`SERVICE_EMSTUDIO` (``_emstudio._tcp``), apart
from the nodes' ``_stratigraph._tcp``: an EMStudio never appears among the
nodes, and a node never among the EMStudios.

**What the announcement says, and nothing more**: the name of the computer
(the instance name), its address, the port, and ``version=`` in the TXT
record. No person's name, no title of the work.

**How it announces** (:func:`announce_emstudio`): with the tools the computer
already has, as ``stratigraph-server/scripts/personal_node.py`` does —
``dns-sd -R`` on macOS, ``avahi-publish`` on Linux — and elsewhere (Windows,
as a rule) with a small responder written with the standard library, the same
mDNS of NDF1. The announcement starts and stops with its caller
(:meth:`Announcement.stop`, or a ``with`` block), and it stops also when the
caller's process dies: the tool runs under a small shell that watches a pipe
from the caller and stops the tool when the pipe closes, whatever the way the
caller ended; the responder is a thread of the caller.

**How it finds** (:func:`find_emstudios`): the same three ways as the node
finder (``dns-sd``, ``avahi-browse``, a standard-library mDNS question), and
every row says ``name``, ``host``, ``address``, ``port``, ``version``.
"""

from __future__ import annotations

import atexit
import re
import shutil
import socket
import struct
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import node_finder as _nf

#: the DNS-SD service type an open EMStudio announces (not a node's)
SERVICE_EMSTUDIO = "_emstudio._tcp"

#: the longest instance name DNS-SD allows (one label, in bytes)
_MAX_INSTANCE = 63
#: how long the records of the standard-library responder live in caches
_TTL_HOST, _TTL_OTHER = 20, 20
#: the shell that keeps a tool alive as long as its caller: it starts the tool,
#: waits for the end of its standard input (the caller closed it, or died), and
#: stops the tool
_WATCH = ('"$@" >/dev/null 2>&1 & c=$!; '
          'trap \'kill $c 2>/dev/null; exit 0\' TERM INT HUP; '
          'read _ignored; kill $c 2>/dev/null; wait $c 2>/dev/null; exit 0')


# --------------------------------------------------------------------- names
def computer_name() -> str:
    """The name of this computer, as people read it: on macOS the «Computer
    Name» of the Sharing settings (``scutil --get ComputerName``), elsewhere the
    host name without the domain."""
    if shutil.which("scutil"):
        try:
            done = subprocess.run(["scutil", "--get", "ComputerName"], capture_output=True,
                                  text=True, timeout=2)
            name = (done.stdout or "").strip()
            if name:
                return instance_name(name)
        except Exception:  # noqa: BLE001 — fall back to the host name
            pass
    return instance_name(socket.gethostname().split(".")[0] or "EMStudio")


def instance_name(name: str) -> str:
    """A name that fits one DNS-SD label: no control characters, no dots at the
    ends, at most 63 bytes of UTF-8 (cut on a whole character)."""
    clean = re.sub(r"[\x00-\x1f\x7f]", " ", str(name or "")).strip().strip(".").strip()
    clean = clean or "EMStudio"
    while len(clean.encode("utf-8")) > _MAX_INSTANCE:
        clean = clean[:-1]
    return clean.rstrip() or "EMStudio"


def _host_label(name: str) -> str:
    """A host label for the standard-library responder: letters, digits, hyphens."""
    label = re.sub(r"[^A-Za-z0-9-]+", "-", name).strip("-")[:_MAX_INSTANCE]
    return label or "emstudio"


def _version_txt(version: str) -> str:
    v = re.sub(r"[^\w.+-]", "", str(version or ""))[:40]
    return f"version={v}"


# -------------------------------------------------------------- announcement
class Announcement:
    """An EMStudio on the air. ``how`` says the way (``dns-sd``,
    ``avahi-publish``, ``mdns``, or ``none`` with a ``note``); :meth:`stop`
    ends it (also at the end of a ``with`` block and when the process exits)."""

    def __init__(self, how: str, name: str, port: int, version: str, *,
                 proc: Optional[subprocess.Popen] = None,
                 responder: Optional["_Responder"] = None, note: str = "") -> None:
        self.how, self.name, self.port, self.version, self.note = how, name, port, version, note
        self._proc, self._responder = proc, responder
        self._stopped = how == "none"
        if not self._stopped:
            atexit.register(self.stop)

    @property
    def alive(self) -> bool:
        if self._stopped:
            return False
        if self._proc is not None:
            return self._proc.poll() is None
        return bool(self._responder and self._responder.is_alive())

    def stop(self, timeout: float = 3.0) -> None:
        if self._stopped:
            return
        self._stopped = True
        if self._proc is not None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.close()          # the shell reads the end, stops the tool
                self._proc.wait(timeout)
            except Exception:  # noqa: BLE001 — the shell did not go: stop it
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout)
                except Exception:  # noqa: BLE001
                    pass
        if self._responder is not None:
            self._responder.stop()
        try:
            atexit.unregister(self.stop)
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self) -> "Announcement":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.stop()

    def __repr__(self) -> str:
        return (f"Announcement(how={self.how!r}, name={self.name!r}, port={self.port}, "
                f"alive={self.alive})")


def announce_command(tool: str, name: str, port: int, version: str) -> List[str]:
    """The command line of the tool that announces (what runs under the shell)."""
    if tool == "dns-sd":
        return ["dns-sd", "-R", name, SERVICE_EMSTUDIO, "local.", str(int(port)),
                _version_txt(version)]
    if tool == "avahi-publish":
        return ["avahi-publish", "-s", name, SERVICE_EMSTUDIO, str(int(port)),
                _version_txt(version)]
    raise ValueError(f"no announcing tool called {tool!r}")


def announce_emstudio(name: str, port: int, *, version: str = "", tool: Optional[str] = None,
                      address: Optional[str] = None) -> Announcement:
    """Announce an open EMStudio as ``name`` (the computer's name: see
    :func:`computer_name`) on ``port``, with ``version``.

    ``tool`` chooses the way (``dns-sd``, ``avahi-publish``, ``mdns``); by
    default the first that this computer has, in the order ``dns-sd``,
    ``avahi-publish``, ``mdns``. ``address`` is the IPv4 the ``mdns`` way gives
    for this computer (default: the one that reaches the local network).
    Nothing raises for a missing network: the answer is ``how == "none"`` and a
    ``note``."""
    name = instance_name(name)
    port = int(port)
    if not 0 < port < 65536:
        raise ValueError(f"port {port} out of range")
    version = str(version or "")
    tool = tool or ("dns-sd" if shutil.which("dns-sd")
                    else "avahi-publish" if shutil.which("avahi-publish") else "mdns")
    if tool in ("dns-sd", "avahi-publish"):
        try:
            proc = spawn_watched(announce_command(tool, name, port, version))
        except Exception as exc:  # noqa: BLE001
            return Announcement("none", name, port, version, note=f"{tool}: {exc}")
        return Announcement(tool, name, port, version, proc=proc)
    if tool == "mdns":
        try:
            responder = _Responder(name, port, version, address or lan_address())
            responder.start()
        except Exception as exc:  # noqa: BLE001 — no multicast here: say it
            return Announcement("none", name, port, version, note=f"mdns: {exc}")
        return Announcement("mdns", name, port, version, responder=responder)
    raise ValueError(f"no announcing way called {tool!r}")


def spawn_watched(cmd: List[str]) -> subprocess.Popen:
    """Run ``cmd`` under a small shell that stops it when our end of a pipe
    closes: at :meth:`Announcement.stop`, at exit, and when this process dies
    in any way (even ``kill -9``), because then the system closes the pipe."""
    sh = shutil.which("sh") or "/bin/sh"
    return subprocess.Popen([sh, "-c", _WATCH, "sh", *cmd], stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def lan_address() -> str:
    """The IPv4 of this computer on the local network (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("224.0.0.251", 5353))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


# ----------------------------------------------- the standard-library responder
_T_ANY = 255


def parse_questions(data: bytes) -> Tuple[int, List[Tuple[Tuple[str, ...], int]]]:
    """The id and the questions ``(labels, type)`` of a DNS query, read with the
    same bounds as :func:`~s3dgraphy.tools.node_finder.parse_mdns`; an answer
    has no questions for us. Raises ``MalformedPacket``."""
    if not 12 <= len(data) <= _nf._MAX_PACKET:
        raise _nf.MalformedPacket("packet size")
    qid, flags, qd, _an, _ns, _ar = struct.unpack("!HHHHHH", data[:12])
    if flags & 0x8000:
        return qid, []
    if qd > _nf._MAX_RECORDS:
        raise _nf.MalformedPacket("too many questions")
    pos, out = 12, []
    for _ in range(qd):
        name, pos = _nf._read_name(data, pos)
        if pos + 4 > len(data):
            raise _nf.MalformedPacket("question runs past the packet")
        qtype, _qclass = struct.unpack("!HH", data[pos:pos + 4])
        pos += 4
        out.append((name, qtype))
    return qid, out


def _rr(labels: Tuple[str, ...], rtype: int, ttl: int, rdata: bytes, flush: bool) -> bytes:
    cls = 0x8001 if flush else 0x0001
    return _nf._encode_name(labels) + struct.pack("!HHIH", rtype, cls, ttl, len(rdata)) + rdata


class _Records:
    """The four records of one EMStudio: PTR, SRV, TXT, A."""

    def __init__(self, name: str, port: int, version: str, address: str) -> None:
        self.service = _nf._labels(SERVICE_EMSTUDIO) + ("local",)
        self.instance = (name,) + self.service
        self.host = (_host_label(name), "local")
        self.port, self.address = port, address
        txt = _version_txt(version).encode("utf-8")
        self.txt = bytes([len(txt)]) + txt

    def wanted(self, questions: List[Tuple[Tuple[str, ...], int]]) -> List[int]:
        """Which of our records the questions ask for."""
        low = lambda t: tuple(x.lower() for x in t)  # noqa: E731
        out: List[int] = []
        for name, qtype in questions:
            key = low(name)
            if key == low(self.service) and qtype in (_nf._T_PTR, _T_ANY):
                out += [_nf._T_PTR, _nf._T_SRV, _nf._T_TXT, _nf._T_A]
            elif key == low(self.instance) and qtype in (_nf._T_SRV, _nf._T_TXT, _T_ANY):
                out += [qtype] if qtype != _T_ANY else [_nf._T_SRV, _nf._T_TXT]
                out.append(_nf._T_A)
            elif key == low(self.host) and qtype in (_nf._T_A, _T_ANY):
                out.append(_nf._T_A)
        return list(dict.fromkeys(out))

    def packet(self, types: List[int], *, qid: int = 0, ttl_scale: int = 1,
               questions: Optional[List[Tuple[Tuple[str, ...], int]]] = None,
               legacy: bool = False) -> bytes:
        """An answer with ``types``; ``ttl_scale=0`` is the goodbye. A legacy
        unicast answer repeats the id and the questions and keeps TTLs short
        (RFC 6762 §6.7)."""
        rrs = []
        for t in types:
            ttl = (_TTL_HOST if t in (_nf._T_SRV, _nf._T_A) else _TTL_OTHER) * ttl_scale
            if legacy:
                ttl = min(ttl, 10)
            if t == _nf._T_PTR:
                rrs.append(_rr(self.service, t, ttl, _nf._encode_name(self.instance), False))
            elif t == _nf._T_SRV:
                rrs.append(_rr(self.instance, t, ttl,
                               struct.pack("!HHH", 0, 0, self.port) + _nf._encode_name(self.host),
                               not legacy))
            elif t == _nf._T_TXT:
                rrs.append(_rr(self.instance, t, ttl, self.txt, not legacy))
            elif t == _nf._T_A:
                rrs.append(_rr(self.host, t, ttl, socket.inet_aton(self.address), not legacy))
        qs = questions if legacy and questions else []
        head = struct.pack("!HHHHHH", qid if legacy else 0, 0x8400, len(qs), len(rrs), 0, 0)
        body = b"".join(_nf._encode_name(n) + struct.pack("!HH", t, 1) for n, t in qs)
        return head + body + b"".join(rrs)


class _Responder(threading.Thread):
    """Answers the mDNS questions about one EMStudio, in a daemon thread of the
    caller: it dies with the process. Announces at start, says goodbye at stop."""

    def __init__(self, name: str, port: int, version: str, address: str, *,
                 transport: Optional[Any] = None) -> None:
        super().__init__(name=f"emstudio-mdns-{name}", daemon=True)
        self.records = _Records(name, port, version, address)
        self.net = transport or _MulticastSocket(address)
        self._halt = threading.Event()

    def _send(self, packet: bytes, to: Optional[Tuple[str, int]] = None) -> None:
        try:
            self.net.send(packet, to)
        except OSError:
            pass

    def run(self) -> None:
        full = [_nf._T_PTR, _nf._T_SRV, _nf._T_TXT, _nf._T_A]
        self._send(self.records.packet(full))
        next_announce = time.monotonic() + 1.0
        announced = 1
        while not self._halt.is_set():
            if announced < 2 and time.monotonic() >= next_announce:
                self._send(self.records.packet(full))
                announced += 1
            try:
                got = self.net.recv(0.25)
            except OSError:
                if self._halt.is_set():
                    break
                continue
            if not got:
                continue
            data, addr = got
            for packet, to in self.answer(data, addr):
                self._send(packet, to)

    def answer(self, data: bytes, addr: Tuple[str, int]) -> List[Tuple[bytes, Optional[Tuple[str, int]]]]:
        """What to send for one packet from ``addr``: nothing, a multicast
        answer (``to`` None), or a legacy unicast answer to ``addr`` (a
        question from a port other than 5353, as :func:`browse_mdns` asks)."""
        try:
            qid, questions = parse_questions(data)
        except (_nf.MalformedPacket, struct.error, IndexError, ValueError):
            return []                                           # dropped whole
        types = self.records.wanted(questions)
        if not types:
            return []
        if addr[1] != _nf.MDNS_PORT:
            mine = [q for q in questions if self.records.wanted([q])]
            return [(self.records.packet(types, qid=qid, questions=mine, legacy=True),
                     (addr[0], addr[1]))]
        return [(self.records.packet(types), None)]

    def stop(self) -> None:
        if self._halt.is_set():
            return
        self._halt.set()
        self._send(self.records.packet([_nf._T_PTR, _nf._T_SRV, _nf._T_TXT, _nf._T_A],
                                       ttl_scale=0))
        self.join(2.0)
        try:
            self.net.close()
        except Exception:  # noqa: BLE001
            pass


class _MulticastSocket:
    """The mDNS port, shared with the system's own responder (SO_REUSEADDR and,
    where it exists, SO_REUSEPORT), member of 224.0.0.251."""

    def __init__(self, address: str) -> None:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        s.bind(("", _nf.MDNS_PORT))
        iface = socket.inet_aton(address if address and not address.startswith("127.") else "0.0.0.0")
        s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                     socket.inet_aton(_nf.MDNS_GROUP) + iface)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        s.settimeout(0.25)
        self.sock = s

    def send(self, packet: bytes, to: Optional[Tuple[str, int]] = None) -> None:
        self.sock.sendto(packet, to or (_nf.MDNS_GROUP, _nf.MDNS_PORT))

    def recv(self, wait: float) -> Optional[Tuple[bytes, Tuple[str, int]]]:
        try:
            data, addr = self.sock.recvfrom(_nf._MAX_PACKET + 1)
        except socket.timeout:
            return None
        return data, addr[:2]

    def close(self) -> None:
        self.sock.close()


# -------------------------------------------------------------------- finding
def _txt_version(txt: Any) -> str:
    items = txt if isinstance(txt, list) else re.findall(r'"?([A-Za-z][\w-]*=[^"\s]*)"?', txt or "")
    for item in items:
        key, _, value = str(item).partition("=")
        if key.strip().lower() == "version":
            return value.strip()[:40]
    return ""


def _address_of(host: str, timeout: float) -> str:
    """The IPv4 of ``host`` (a ``.local`` name), within ``timeout``; empty if silent."""
    pool = ThreadPoolExecutor(max_workers=1)
    job = pool.submit(lambda: socket.getaddrinfo(host.rstrip("."), None, socket.AF_INET,
                                                 socket.SOCK_STREAM))
    try:
        addrs = [i[4][0] for i in job.result(timeout=timeout)]
        lan = [a for a in addrs if not a.startswith("127.")]
        return (lan or addrs or [""])[0]
    except Exception:  # noqa: BLE001
        return ""
    finally:
        pool.shutdown(wait=False)


def _row(name: str, host: str, port: Any, txt: Any, address: str = "") -> Dict[str, Any]:
    try:
        port_n = int(port)
    except (TypeError, ValueError):
        port_n = 0
    return {"name": name, "host": host.rstrip("."), "address": address, "port": port_n,
            "version": _txt_version(txt)}


def find_emstudios(timeout: float = 3.0, *, tool: Optional[str] = None,
                   runner: Optional[Callable[..., Any]] = None,
                   resolver: Optional[Callable[[str, float], str]] = None,
                   transport: Optional[Any] = None) -> Dict[str, Any]:
    """The EMStudios open on the local network.

    → ``{how, found: [{name, host, address, port, version}], note}``, where
    ``name`` is the computer's name. ``how`` is ``dns-sd``, ``avahi-browse`` or
    ``mdns`` (the standard-library question of NDF1). ``tool``, ``runner`` and
    ``resolver`` (host → IPv4) and ``transport`` (the ``mdns`` way, as in
    :func:`~s3dgraphy.tools.node_finder.browse_mdns`) replace what this
    computer has (tests). Nothing
    raises: a failure is a ``note``."""
    run = runner or subprocess.run
    resolve = resolver or _address_of
    tool = tool or ("avahi-browse" if shutil.which("avahi-browse")
                    else "dns-sd" if shutil.which("dns-sd") else "mdns")
    if tool == "mdns":
        got = _nf.browse_mdns(timeout, service=SERVICE_EMSTUDIO, raw=True, transport=transport)
        found = [_row(f["name"], f["host"], f["port"], f.get("txt"), f.get("address", ""))
                 for f in got["found"]]
        return {"how": "mdns", "found": found, "note": got["note"]}
    if tool == "avahi-browse":
        try:
            done = run(["avahi-browse", "-rpt", SERVICE_EMSTUDIO], capture_output=True,
                       text=True, timeout=timeout)
            found, seen = [], set()
            for f in _nf.parse_avahi(done.stdout):
                if f["name"] in seen:
                    continue
                seen.add(f["name"])
                found.append(_row(f["name"], f["host"], f["port"], f.get("txt", ""),
                                  f.get("address", "")))
            return {"how": "avahi-browse", "found": found, "note": ""}
        except Exception as exc:  # noqa: BLE001
            return {"how": "avahi-browse", "found": [], "note": str(exc)}
    if tool == "dns-sd":
        try:
            done = run(["dns-sd", "-B", SERVICE_EMSTUDIO, "local."], capture_output=True,
                       text=True, timeout=timeout)
            text = done.stdout
        except subprocess.TimeoutExpired as exc:          # dns-sd browses until killed
            text = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        except Exception as exc:  # noqa: BLE001
            return {"how": "dns-sd", "found": [], "note": str(exc)}
        names: List[str] = []
        for inst in _nf.parse_dns_sd(text or "", service=SERVICE_EMSTUDIO):
            if inst["name"] not in names:
                names.append(inst["name"])

        def one(name: str) -> Optional[Dict[str, Any]]:
            # ``dns-sd -L`` answers at once and then waits until killed
            got = _nf.resolve_dns_sd_raw(name, service=SERVICE_EMSTUDIO,
                                         timeout=min(timeout, 1.5), runner=runner)
            if not got:
                return None
            host, port, txt = got
            return _row(name, host, port, txt, resolve(host, timeout))

        if not names:
            return {"how": "dns-sd", "found": [], "note": ""}
        with ThreadPoolExecutor(max_workers=min(8, len(names))) as pool:
            rows = list(pool.map(one, names))
        return {"how": "dns-sd", "found": [r for r in rows if r], "note": ""}
    return {"how": "none", "found": [], "note": f"no finding way called {tool!r}"}
