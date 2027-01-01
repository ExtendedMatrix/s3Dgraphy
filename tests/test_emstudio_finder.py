"""NDF2 · an EMStudio announces itself and Blender finds it. The network is
replaced by fakes; the watcher is tried with a real child process that dies
with ``kill -9``; the live proof between two processes runs with
EM_LIVE_MDNS=1 (it needs the local network)."""
import os
import shutil
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from s3dgraphy.tools import emstudio_finder as E
from s3dgraphy.tools import node_finder as N

SRC = str(Path(E.__file__).resolve().parents[2])

#: measured 1 Jan 2027 on this Mac: `dns-sd -R "iMac di prova NDF2" _emstudio._tcp
#: local. 47013 version=1.6.0-prova`, then `dns-sd -B` and `dns-sd -L`
DNS_SD_B = """Browsing for _emstudio._tcp.local.
DATE: ---Fri 01 Jan 2027---
14:31:45.482  ...STARTING...
Timestamp     A/R    Flags  if Domain               Service Type         Instance Name
14:31:45.483  Add        3   1 local.               _emstudio._tcp.      iMac di prova NDF2
14:31:45.483  Add        3  29 local.               _emstudio._tcp.      iMac di prova NDF2
14:31:45.483  Add        2  14 local.               _emstudio._tcp.      iMac di prova NDF2
"""
DNS_SD_L = """Lookup iMac di prova NDF2._emstudio._tcp.local.
DATE: ---Fri 01 Jan 2027---
14:31:47.493  ...STARTING...
14:31:47.494  iMac\\032di\\032prova\\032NDF2._emstudio._tcp.local. can be reached at MacBook-Pro-di-Emanuel.local.:47013 (interface 14) Flags: 1
 version=1.6.0-prova
"""
NODE_B = """Browsing for _stratigraph._tcp.local.
Timestamp     A/R    Flags  if Domain               Service Type         Instance Name
11:02:03.456  Add        2  14 local.               _stratigraph._tcp.   StratiGraph lab (fcn)
"""


class Done:
    def __init__(self, stdout):
        self.stdout = stdout


def dns_sd_runner(calls):
    def run(cmd, **kw):
        calls.append(cmd)
        if cmd[:2] == ["dns-sd", "-B"]:
            return Done(DNS_SD_B if cmd[2] == E.SERVICE_EMSTUDIO else NODE_B)
        if cmd[:2] == ["dns-sd", "-L"]:
            return Done(DNS_SD_L if cmd[3] == E.SERVICE_EMSTUDIO else "")
        raise AssertionError(cmd)
    return run


def test_its_own_service_type():
    assert E.SERVICE_EMSTUDIO == "_emstudio._tcp" != N.SERVICE


def test_find_with_dns_sd_once_per_name():
    calls = []
    got = E.find_emstudios(1, tool="dns-sd", runner=dns_sd_runner(calls),
                           resolver=lambda host, t: "192.168.1.214")
    assert got == {"how": "dns-sd", "note": "", "found": [
        {"name": "iMac di prova NDF2", "host": "MacBook-Pro-di-Emanuel.local",
         "address": "192.168.1.214", "port": 47013, "version": "1.6.0-prova"}]}
    assert calls[0] == ["dns-sd", "-B", "_emstudio._tcp", "local."]
    assert sum(1 for c in calls if c[1] == "-L") == 1          # three interfaces, one name


def test_find_with_avahi():
    line = ("=;eth0;IPv4;iMac di Simone;_emstudio._tcp;local;imac-simone.local;192.168.1.20;"
            "47100;\"version=1.6.0\"\n")
    got = E.find_emstudios(1, tool="avahi-browse", runner=lambda cmd, **kw: Done(line * 2))
    assert got["found"] == [{"name": "iMac di Simone", "host": "imac-simone.local",
                             "address": "192.168.1.20", "port": 47100, "version": "1.6.0"}]


def test_an_emstudio_never_among_the_nodes():
    """Both answers on the air: the node finder sees the node, the EMStudio
    finder the EMStudio."""
    calls = []
    nodes = N.parse_dns_sd(DNS_SD_B + NODE_B.split("\n", 2)[2])
    assert [n["name"] for n in nodes] == ["StratiGraph lab (fcn)"]
    studios = N.parse_dns_sd(DNS_SD_B + NODE_B, service=E.SERVICE_EMSTUDIO)
    assert {s["name"] for s in studios} == {"iMac di prova NDF2"}
    got = E.find_emstudios(1, tool="dns-sd", runner=dns_sd_runner(calls),
                           resolver=lambda h, t: "")
    assert [f["name"] for f in got["found"]] == ["iMac di prova NDF2"]


# ------------------------------------------------------- what the air carries
def test_the_announcement_says_only_name_port_version():
    for tool in ("dns-sd", "avahi-publish"):
        cmd = E.announce_command(tool, "iMac di Simone", 47100, "1.6.0")
        assert cmd[-1] == "version=1.6.0"
        assert "iMac di Simone" in cmd and "_emstudio._tcp" in cmd and "47100" in cmd
        assert not [c for c in cmd if "=" in c and not c.startswith("version=")]
    rec = E._Records("iMac di Simone", 47100, "1.6.0", "192.168.1.20")
    records = N.parse_mdns(rec.packet([12, 33, 16, 1]))
    txt = [r["data"] for r in records if r["type"] == 16]
    assert txt == [["version=1.6.0"]]


def test_names_fit_one_label():
    assert E.instance_name("  iMac di Simone.  ") == "iMac di Simone"
    assert E.instance_name("") == "EMStudio"
    long = "è" * 60                                   # 120 bytes
    cut = E.instance_name(long)
    assert len(cut.encode("utf-8")) <= 63 and cut == "è" * 31
    assert E.instance_name("a\nb\x00c") == "a b c"
    assert E._host_label("iMac di Simone") == "iMac-di-Simone"
    assert E._version_txt("1.6.0 dev; rm") == "version=1.6.0devrm"


def test_responder_answers_the_question_of_browse_mdns():
    """A legacy unicast question (from a port of our own, as NDF1 asks) gets
    PTR, SRV, TXT and A back to that port, with the id and the question."""
    resp = E._Responder("iMac di Simone", 47100, "1.6.0", "192.168.1.20", transport=object())
    svc = ("_emstudio", "_tcp", "local")
    query = N.mdns_query([(svc, 12)], qid=0x1234)
    out = resp.answer(query, ("192.168.1.9", 50123))
    assert len(out) == 1
    packet, to = out[0]
    assert to == ("192.168.1.9", 50123)
    assert packet[:2] == b"\x12\x34"
    records = N.parse_mdns(packet)
    by_type = {r["type"]: r for r in records}
    assert by_type[12]["data"] == ("iMac di Simone",) + svc
    assert by_type[33]["data"] == {"port": 47100, "target": ("iMac-di-Simone", "local")}
    assert by_type[16]["data"] == ["version=1.6.0"]
    assert by_type[1]["data"] == "192.168.1.20"
    # a question from port 5353 is answered to the group
    assert resp.answer(query, ("192.168.1.9", 5353))[0][1] is None
    # a node's question is not ours; garbage is dropped
    assert resp.answer(N.mdns_query([(("_stratigraph", "_tcp", "local"), 12)]), ("x", 5)) == []
    assert resp.answer(b"\x00" * 5, ("x", 5)) == []
    assert resp.answer(b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00\xc0\x0c", ("x", 5)) == []


class Air:
    """browse_mdns on one side, our responder on the other."""

    def __init__(self, responder):
        self.responder, self.inbox = responder, []

    def send(self, packet):
        for answer, _to in self.responder.answer(packet, ("192.168.1.9", 50123)):
            self.inbox.append(answer)

    def recv(self, wait):
        if self.inbox:
            return self.inbox.pop(0)
        time.sleep(min(wait, 0.01))
        return None


def test_browse_finds_the_standard_library_responder():
    resp = E._Responder("iMac di Simone", 47100, "1.6.0", "192.168.1.20", transport=object())
    got = E.find_emstudios(0.2, tool="mdns", transport=Air(resp))
    assert got == {"how": "mdns", "note": "", "found": [
        {"name": "iMac di Simone", "host": "iMac-di-Simone.local", "address": "192.168.1.20",
         "port": 47100, "version": "1.6.0"}]}
    # the node finder, asking for nodes, hears nothing from an EMStudio
    assert N.browse_mdns(0.2, transport=Air(resp))["found"] == []


def test_hostile_questions_never_raise():
    import random
    resp = E._Responder("x", 1, "1", "10.0.0.1", transport=object())
    good = N.mdns_query([(("_emstudio", "_tcp", "local"), 12)], qid=7)
    rnd = random.Random(2027)
    for _ in range(1000):
        b = bytearray(good)
        for _ in range(rnd.randint(1, 6)):
            b[rnd.randrange(len(b))] = rnd.randrange(256)
        resp.answer(bytes(b), ("10.0.0.2", 40000))          # no exception


def test_goodbye_has_ttl_zero():
    rec = E._Records("x", 1, "1", "10.0.0.1")
    packet = rec.packet([12, 33, 16, 1], ttl_scale=0)
    # every TTL field is zero: read them after each record header
    import struct
    pos, zero = 12, []
    for _ in range(4):
        _name, pos = N._read_name(packet, pos)
        _t, _c, ttl, rdlen = struct.unpack("!HHIH", packet[pos:pos + 10])
        zero.append(ttl)
        pos += 10 + rdlen
    assert zero == [0, 0, 0, 0]


def test_no_announcing_way_says_so():
    with pytest.raises(ValueError):
        E.announce_emstudio("x", 0)
    with pytest.raises(ValueError):
        E.announce_emstudio("x", 80, tool="telegraph")


# ------------------------------------------------------- it dies with its caller
@pytest.mark.skipif(os.name == "nt" or not shutil.which("sh") or not shutil.which("pgrep"),
                    reason="the watcher is for macOS and Linux")
def test_the_announcer_dies_with_a_killed_caller():
    marker = "7.%d" % (os.getpid() % 100000)              # a sleep nobody else runs
    child = subprocess.Popen([sys.executable, "-c", textwrap.dedent(f"""
        import sys, time
        sys.path.insert(0, {SRC!r})
        from s3dgraphy.tools import emstudio_finder as E
        E.spawn_watched(["sleep", "{marker}00"])
        print("up", flush=True)
        time.sleep(60)
    """)], stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == "up"
        time.sleep(0.3)
        alive = subprocess.run(["pgrep", "-f", f"sleep {marker}00"], capture_output=True)
        assert alive.returncode == 0
        child.send_signal(signal.SIGKILL)
        child.wait(5)
        for _ in range(30):
            gone = subprocess.run(["pgrep", "-f", f"sleep {marker}00"], capture_output=True)
            if gone.returncode != 0:
                break
            time.sleep(0.1)
        assert gone.returncode != 0, "the announcer outlived its caller"
    finally:
        if child.poll() is None:
            child.kill()


@pytest.mark.skipif(os.name == "nt" or not shutil.which("sh"),
                    reason="the watcher is for macOS and Linux")
def test_stop_ends_the_watched_tool():
    proc = E.spawn_watched(["sleep", "30"])
    a = E.Announcement("dns-sd", "x", 1, "1", proc=proc)
    assert a.alive
    t = time.monotonic()
    a.stop()
    assert not a.alive and proc.poll() is not None and time.monotonic() - t < 3


# ------------------------------------------------------------ the live proof
LIVE = os.environ.get("EM_LIVE_MDNS") == "1"

ANNOUNCE = """
import sys, time
sys.path.insert(0, {src!r})
from s3dgraphy.tools import emstudio_finder as E
a = E.announce_emstudio({name!r}, {port}, version="1.6.0-prova", tool={tool!r})
print(a.how, flush=True)
time.sleep(30)
"""


@pytest.mark.skipif(not LIVE, reason="EM_LIVE_MDNS=1: two processes on the local network")
@pytest.mark.parametrize("announce_with,find_with", [("dns-sd", "dns-sd"), ("dns-sd", "mdns"),
                                                     ("mdns", "mdns"), ("mdns", "dns-sd")])
def test_live_two_processes(announce_with, find_with):
    if "dns-sd" in (announce_with, find_with) and not shutil.which("dns-sd"):
        pytest.skip("no dns-sd here")
    name, port = f"NDF2 live {announce_with} {os.getpid()}", 47000 + os.getpid() % 900
    child = subprocess.Popen([sys.executable, "-c", ANNOUNCE.format(
        src=SRC, name=name, port=port, tool=announce_with)], stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == announce_with
        time.sleep(1.5)
        got = E.find_emstudios(3, tool=find_with)
        mine = [f for f in got["found"] if f["name"] == name]
        assert mine and mine[0]["port"] == port and mine[0]["version"] == "1.6.0-prova"
        assert mine[0]["address"]
    finally:
        child.kill()
        child.wait(5)
