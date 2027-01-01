"""N1 · find the node: this computer, the local network, saved, typed — and one
sentence. The network is replaced by fakes; one test probes a real HTTP server."""
import http.server
import json
import subprocess
import threading

from s3dgraphy.tools import node_finder as N

DNS_SD_B = """Browsing for _stratigraph._tcp.local.
DATE: ---Sun 04 Oct 2026---
11:02:03.123  ...STARTING...
Timestamp     A/R    Flags  if Domain               Service Type         Instance Name
11:02:03.456  Add        2  14 local.               _stratigraph._tcp.   StratiGraph lab (fcn)
"""
DNS_SD_L = """Lookup StratiGraph lab (fcn)._stratigraph._tcp.local.
11:02:04.001  StratiGraph\\032lab\\032(fcn)._stratigraph._tcp.local. can be reached at fcn.local.:8777 (interface 14)
"""


def test_parse_dns_sd_and_avahi():
    assert N.parse_dns_sd(DNS_SD_B) == [{"domain": "local", "name": "StratiGraph lab (fcn)"}]
    avahi = "=;eth0;IPv4;StratiGraph lab;_stratigraph._tcp;local;fcn.local;192.168.1.9;8777;\n"
    assert N.parse_avahi(avahi) == [{"name": "StratiGraph lab", "host": "fcn.local",
                                     "address": "192.168.1.9", "port": "8777", "txt": ""}]


#: measured 4 Oct 2026 on this Mac: `dns-sd -R probe-fcn-test _stratigraph._tcp
#: local. 8443 path=/em scheme=https`, then `dns-sd -L` — the TXT is the next line
DNS_SD_L_FCN = """Lookup probe-fcn-test._stratigraph._tcp.local.
DATE: ---Sun 04 Oct 2026---
13:14:54.518  ...STARTING...
13:14:54.519  probe-fcn-test._stratigraph._tcp.local. can be reached at MacBook-Pro-di-Emanuel.local.:8443 (interface 14) Flags: 1
 path=/em scheme=https
13:14:54.519  probe-fcn-test._stratigraph._tcp.local. can be reached at MacBook-Pro-di-Emanuel.local.:8443 (interface 14)
 path=/em scheme=https
"""


def test_the_dev_stack_announced_by_fcn_up_resolves_to_its_https_door():
    def runner(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1, output=DNS_SD_L_FCN)
    assert N.resolve_dns_sd("probe-fcn-test", runner=runner) == \
        "https://MacBook-Pro-di-Emanuel.local:8443/em"
    avahi = ('=;eth0;IPv4;StratiGraph fcn;_stratigraph._tcp;local;fcn.local;192.168.1.9;8443;'
             '"scheme=https" "path=/em"\n')
    got = N.browse_lan(1, tool="avahi-browse",
                       runner=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, avahi, ""))
    assert got["found"] == [{"name": "StratiGraph fcn", "url": "https://fcn.local:8443/em"}]


def test_the_personal_node_path_slash_stays_a_bare_address():
    assert N.url_of("fcn.local.", "8777", "path=/") == "http://fcn.local:8777"
    assert N.url_of("fcn.local", "8777", "") == "http://fcn.local:8777"
    assert N.url_of("h.local", "1", "scheme=gopher path=em") == "http://h.local:1/em"


def test_browse_lan_with_dns_sd_resolves_the_url():
    def runner(cmd, **kw):
        out = DNS_SD_B if "-B" in cmd else DNS_SD_L
        raise subprocess.TimeoutExpired(cmd, 1, output=out)     # dns-sd browses until killed
    got = N.browse_lan(1, tool="dns-sd", runner=runner)
    assert got["how"] == "dns-sd"
    assert got["found"] == [{"name": "StratiGraph lab (fcn)", "url": "http://fcn.local:8777"}]


def test_without_dns_sd_and_avahi_the_question_is_asked_by_hand():
    import shutil
    real, real_mdns = shutil.which, N.browse_mdns
    try:
        shutil.which = lambda name: None
        N.browse_mdns = lambda timeout: {"how": "mdns", "found": [], "note": "asked"}
        got = N.browse_lan(1)
    finally:
        shutil.which, N.browse_mdns = real, real_mdns
    assert got == {"how": "mdns", "found": [], "note": "asked"}


def test_the_suggestion_follows_what_was_found():
    off = lambda u: {"url": u, "reachable": False}                       # noqa: E731
    none = N.find_nodes(prober=off, browser=lambda: {"how": "dns-sd", "found": [], "note": ""})
    assert none["suggestion_key"] == "none" and "lavora sul computer" in none["suggestion"]
    personal = lambda u: ({"url": u, "reachable": True, "profile": "personal"}  # noqa: E731
                          if u.endswith(":8777") else {"url": u, "reachable": False})
    got = N.find_nodes(prober=personal, browser=lambda: {"how": "dns-sd", "found": [], "note": ""})
    assert got["suggestion_key"] == "personal" and "disco salvato" in got["suggestion"]
    assert [p["url"] for p in got["local"]] == ["http://127.0.0.1:8777"]
    lan = N.find_nodes(prober=lambda u: {"url": u, "reachable": "fcn" in u},
                       browser=lambda: {"how": "dns-sd", "note": "",
                                        "found": [{"name": "lab", "url": "http://fcn.local:8777"}]},
                       lang="en")
    assert lan["suggestion_key"] == "lan" and lan["lan"][0]["name"] == "lab"
    assert "mini-PC" in lan["real_node"]


def test_probe_reads_health_and_the_ways_in_of_a_real_server():
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            body = {"/health": {"ok": True, "version": "1.6.0.dev1", "profile": "personal",
                                "s3dgraphy": "1.6.0.dev35", "rooms": 2},
                    "/v1/auth-config": {"enforcing": False}}.get(self.path)
            self.send_response(200 if body else 404)
            self.end_headers()
            if body:
                self.wfile.write(json.dumps(body).encode())
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        got = N.probe(f"http://127.0.0.1:{srv.server_port}")
    finally:
        srv.shutdown()
    assert got["reachable"] and got["profile"] == "personal" and got["ways_in"] == ["open"]
    assert N.probe("http://127.0.0.1:9")["reachable"] is False


# ------------------------------------------------------------ MICRO-NDF1
import random
import time

import pytest

#: recorded 1 Jan 2027 on this Mac, with the dev stack announced by fcn-up.sh:
#: the question browse_mdns sends, and the one answer mDNSResponder gave
#: (PTR, SRV, TXT, AAAA, A — all in one packet, to our own port)
MDNS_Q_0101 = bytes.fromhex(
    "4814000000010000000000000c5f7374726174696772617068045f746370056c6f63616c00000c0001")
MDNS_A_0101 = bytes.fromhex(
    "4814840000010001000000040c5f7374726174696772617068045f746370056c6f63616c00000c0001"
    "c00c000c00010000000a002724537472617469477261706820284d6163426f6f6b2d50726f2d6469"
    "2d456d616e75656c29c00cc035002100010000000a001f0000000020fb164d6163426f6f6b2d5072"
    "6f2d64692d456d616e75656cc01ec035001000010000000a001608706174683d2f656d0c73636865"
    "6d653d6874747073c06e001c00010000000a0010fe80000000000000188db28441329d82c06e0001"
    "00010000000a0004c0a801d6")
#: the same node, same minute, through dns-sd (one Add line per interface)
DNS_SD_B_0101 = """Browsing for _stratigraph._tcp.local.
DATE: ---Fri 01 Jan 2027---
13:57:00.202  ...STARTING...
Timestamp     A/R    Flags  if Domain               Service Type         Instance Name
13:57:00.456  Add        3   1 local.               _stratigraph._tcp.   StratiGraph (MacBook-Pro-di-Emanuel)
13:57:00.456  Add        3  14 local.               _stratigraph._tcp.   StratiGraph (MacBook-Pro-di-Emanuel)
13:57:00.456  Add        2  29 local.               _stratigraph._tcp.   StratiGraph (MacBook-Pro-di-Emanuel)
"""
DNS_SD_L_0101 = """Lookup StratiGraph (MacBook-Pro-di-Emanuel)._stratigraph._tcp.local.
DATE: ---Fri 01 Jan 2027---
14:00:09.892  ...STARTING...
14:00:09.893  StratiGraph\\032(MacBook-Pro-di-Emanuel)._stratigraph._tcp.local. can be reached at MacBook-Pro-di-Emanuel.local.:8443 (interface 14)
 path=/em scheme=https
"""
#: avahi's resolved line for the same announcement (written by hand: no Linux
#: desktop at hand on 1 Jan 2027; the format is the one parse_avahi reads)
AVAHI_0101 = ('=;en0;IPv4;StratiGraph (MacBook-Pro-di-Emanuel);_stratigraph._tcp;local;'
              'MacBook-Pro-di-Emanuel.local;192.168.1.214;8443;"path=/em" "scheme=https"\n')
SAME_NODE = {"name": "StratiGraph (MacBook-Pro-di-Emanuel)",
             "url": "https://MacBook-Pro-di-Emanuel.local:8443/em"}


class Air:
    """A fake network: every question sent is answered by ``answer(question)``."""

    def __init__(self, answer):
        self.answer, self.sent, self.queue = answer, [], []

    def send(self, packet):
        self.sent.append(packet)
        self.queue.extend(self.answer(packet) or [])

    def recv(self, wait):
        return self.queue.pop(0) if self.queue else None


def test_the_three_ways_find_the_same_recorded_node():
    def dns_sd(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1, output=DNS_SD_B_0101 if "-B" in cmd else DNS_SD_L_0101)
    by_dns_sd = N.browse_lan(1, tool="dns-sd", runner=dns_sd)
    by_avahi = N.browse_lan(1, tool="avahi-browse",
                            runner=lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, AVAHI_0101, ""))
    by_mdns = N.browse_mdns(0.3, transport=Air(lambda q: [MDNS_A_0101]))
    assert by_dns_sd == {"how": "dns-sd", "found": [SAME_NODE], "note": ""}
    assert by_avahi == {"how": "avahi-browse", "found": [SAME_NODE], "note": ""}
    assert by_mdns == {"how": "mdns", "note": "",
                       "found": [{**SAME_NODE, "address": "192.168.1.214"}]}


def test_the_question_is_the_recorded_one_but_for_its_id():
    q = N.mdns_query([(("_stratigraph", "_tcp", "local"), 12)], 0x4814)
    assert q == MDNS_Q_0101


def _answer(records, qid=0):
    """A DNS answer packet from ``(labels, type, rdata_bytes)``, no compression."""
    body = b"".join(N._encode_name(n) + struct.pack("!HHIH", t, 1, 10, len(rd)) + rd
                    for n, t, rd in records)
    return struct.pack("!HHHHHH", qid, 0x8400, 0, len(records), 0, 0) + body


import struct  # noqa: E402

INST = ("Campo Gallese", "_stratigraph", "_tcp", "local")


def test_a_ptr_alone_is_asked_again_for_srv_txt_and_address():
    def answer(q):
        if len(answer.calls) == 0:
            answer.calls.append(q)
            return [_answer([(("_stratigraph", "_tcp", "local"), 12, N._encode_name(INST))])]
        answer.calls.append(q)
        if b"\x00\x00\x21\x00\x01" in q:        # SRV asked
            return [_answer([(INST, 33, struct.pack("!HHH", 0, 0, 8777) + N._encode_name(("gallese", "local"))),
                             (INST, 16, b"\x06path=/")])]
        if b"\x00\x00\x01\x00\x01" in q:        # A asked
            return [_answer([(("gallese", "local"), 1, bytes([10, 0, 0, 7]))])]
        return []
    answer.calls = []
    got = N.browse_mdns(0.3, transport=Air(answer))
    assert got["found"] == [{"name": "Campo Gallese", "url": "http://gallese.local:8777",
                             "address": "10.0.0.7"}]
    assert len(answer.calls) == 3


HOSTILE = [
    b"",                                                          # empty
    b"\x00" * 11,                                                 # short header
    struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\xc0\x0c",   # pointer to itself
    struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\xc0\x20" + b"\x00" * 40,  # forward pointer
    struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\x3f" + b"a" * 10,           # label past the end
    struct.pack("!HHHHHH", 0, 0x8400, 0, 65535, 65535, 65535),                    # records galore
    struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\x00" + struct.pack("!HHIH", 16, 1, 1, 50) + b"\x05ab",
    struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + (b"\x3f" + b"a" * 63) * 5 + b"\x00",  # name > 255
    struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\x80abc",   # reserved label type
    struct.pack("!HHHHHH", 0, 0x8400, 0, 1, 0, 0) + b"\x00" + struct.pack("!HHIH", 33, 1, 1, 3) + b"abc",
    b"\x00" * 20000,                                              # oversized
]


@pytest.mark.parametrize("packet", HOSTILE)
def test_hostile_answers_are_dropped_whole(packet):
    with pytest.raises(N.MalformedPacket):
        N.parse_mdns(packet)
    got = N.browse_mdns(0.2, transport=Air(lambda q: [packet, MDNS_A_0101]))
    assert got["found"] == [{**SAME_NODE, "address": "192.168.1.214"}]


def test_a_thousand_mangled_answers_never_raise_anything_else():
    rnd = random.Random(1)
    for i in range(1000):
        p = bytearray(MDNS_A_0101)
        for _ in range(rnd.randint(1, 6)):
            p[rnd.randrange(len(p))] = rnd.randrange(256)
        p = bytes(p[:rnd.randint(0, len(p))]) if rnd.random() < 0.3 else bytes(p)
        try:
            N.parse_mdns(p)
        except N.MalformedPacket:
            pass
        if i % 20 == 0:                  # and through the whole browse, now and then
            N.browse_mdns(0.01, transport=Air(lambda q, p=p: [p]))


def test_a_network_that_refuses_is_a_note_not_an_exception():
    class Down:
        def send(self, packet):
            raise OSError("Network is unreachable")

        def recv(self, wait):
            raise OSError("no")
    got = N.browse_mdns(0.1, transport=Down())
    assert got["how"] == "mdns" and got["found"] == [] and "unreachable" in got["note"]


def _fetch(routes, delay=0.0):
    def fetch(url, timeout):
        time.sleep(delay)
        for path, body in routes.items():
            if url.endswith(path):
                return body
        return None
    return fetch


def test_probe_reads_kind_parent_and_manager_from_the_card():
    got = N.probe("http://gallese.local:8777", fetch=_fetch({
        "/health": {"ok": True, "version": "1.6.0.dev190", "profile": "node"},
        "/v1/auth-config": {"enforcing": True},
        "/v1/node": {"kind": "field", "name": "Campo Gallese", "parent": "CNR-ISPC",
                     "managed_by": "Ufficio scavi"}}))
    assert (got["kind"], got["parent"], got["manager"], got["title"]) == \
        ("field", "CNR-ISPC", "Ufficio scavi", "Campo Gallese")
    assert got["ways_in"] == ["node_password"] and got["version"] == "1.6.0.dev190"


def test_a_card_without_parent_and_manager_leaves_them_empty():
    # the card of the dev node on 1 Jan 2027, before MICRO-angolo-1 reached it
    got = N.probe("http://x", fetch=_fetch({"/health": {"ok": True, "kind": "field"},
                                            "/v1/node": {"kind": "field", "name": "mac-dev"}}))
    assert (got["kind"], got["parent"], got["manager"]) == ("field", "", "")
    old = N.probe("http://x", fetch=_fetch({"/health": {"ok": True, "profile": "personal"}}))
    assert old["kind"] == "personal"
    odd = N.probe("http://x", fetch=_fetch({"/health": {"ok": True},
                                            "/v1/node": {"kind": "<script>", "parent": 7}}))
    assert (odd["kind"], odd["parent"]) == ("node", "")
    off = N.probe("http://127.0.0.1:9")
    assert (off["reachable"], off["kind"], off["parent"], off["manager"]) == (False, "node", "", "")


def test_a_probe_stays_within_its_timeout():
    slow = _fetch({"/health": {"ok": True}, "/v1/auth-config": {}, "/v1/node": {}}, delay=0.3)
    t = time.monotonic()
    got = N.probe("http://x", timeout=0.5, fetch=slow)
    assert time.monotonic() - t < 0.8            # health 0.3, then the two together
    assert got["reachable"]


def test_six_saved_nodes_that_are_off_cost_one_wait_not_six():
    def off(u):
        time.sleep(0.4)
        return {"url": u, "reachable": False}
    t = time.monotonic()
    got = N.find_nodes(saved=[f"http://10.255.255.{i}:8777" for i in range(1, 7)], prober=off,
                       browser=lambda: {"how": "mdns", "found": [], "note": ""})
    assert time.monotonic() - t < 1.2
    assert [p["url"] for p in got["saved"]] == [f"http://10.255.255.{i}:8777" for i in range(1, 7)]
    assert all((p["kind"], p["parent"], p["manager"]) == ("node", "", "") for p in got["saved"])


def test_a_field_node_nearby_is_said_unless_a_local_node_is_on():
    def prober(local_on):
        def look(u):
            if "gallese" in u:
                return {"url": u, "reachable": True, "kind": "field", "title": "Campo Gallese",
                        "parent": "CNR-ISPC", "manager": ""}
            if "other" in u:
                return {"url": u, "reachable": True, "kind": "institutional"}
            return {"url": u, "reachable": local_on and u.endswith(":8777"), "profile": "node"}
        return look
    near = lambda *urls: (lambda: {"how": "mdns", "note": "",                     # noqa: E731
                                   "found": [{"name": u, "url": u} for u in urls]})
    got = N.find_nodes(prober=prober(False), browser=near("http://other:1", "http://gallese.local:8777"))
    assert got["suggestion_key"] == "field"
    assert got["suggestion"] == ("In questa rete c'è un nodo da campo: Campo Gallese. "
                                 "Foto e modelli 3D da lì viaggiano svelti.")
    assert [p["kind"] for p in got["lan"]] == ["institutional", "field"]
    en = N.find_nodes(prober=prober(False), browser=near("http://gallese.local:8777"), lang="en")
    assert en["suggestion"].startswith("There is a field node on this network: Campo Gallese.")
    assert N.find_nodes(prober=prober(True),
                        browser=near("http://gallese.local:8777"))["suggestion_key"] == "local"
    assert N.find_nodes(prober=prober(False),
                        browser=near("http://other:1"))["suggestion_key"] == "lan"
