"""``em.ai`` and the permission ``models`` (MICRO-PT101, E.D. 22 Dec 2026).

What is defended:

* ``em.API_VERSION`` is 1.3.0 or later: ``em.ai`` is a public name (MICRO-AI3);
* ``models`` is one of the closed set of ``[code.permissions]`` — «may send
  text to the language models» — and every permission has its words, EN + IT,
  for a host's trust window; a package that declares it validates;
* ``em.ai.ask``, ``job`` and ``deposit`` on behalf of a plugin WITHOUT
  ``models`` raise ``EmError`` (``no_models_permission``, EN + IT) and the
  host is never called; with it, they pass; ``sources()`` and ``models()``
  stay free; the person's own code (no plugin calling) needs nothing;
* the «yes» to a third party's service is not an argument: neither
  ``em.ai.ask`` nor ``host.AI.ask`` takes one;
* what is written after an ask as a proposal (``volatile``) is marked and
  only adds — a change inside it is refused.
"""
import inspect
import textwrap
from pathlib import Path

import pytest

from s3dgraphy import em
from s3dgraphy.em import plugins
from s3dgraphy.em.host import AI, ScriptHost
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.extensions.validate import validate_archive
from s3dgraphy.profiles import package as PKG

ORCID = "0000-0002-1825-0097"


class FakeAI:
    def __init__(self):
        self.calls = []

    def sources(self):
        return [{"source": "fake", "asks": True}]

    def models(self, role=None):
        return [{"id": "m1", "standing": "sovereign"}]

    def ask(self, text, role=None, model=None, system=None, context=None, job=None, json_schema=None):
        self.calls.append("ask")
        return {"answer": "US 9", "answered_by": {"id": "m1"}, "call_ref": "r1", "warning": None}

    def job(self, name, max_calls=0, max_tokens=0):
        self.calls.append("job")
        return {"id": "j1"}

    def usage(self):
        return {"rows": []}

    def deposit(self, path, dtc, call_ref):
        self.calls.append("deposit")
        return {"ref": "x"}


@pytest.fixture()
def host():
    g = Graph(graph_id="g")
    g.add_node(StratigraphicUnit("US1", name="US 1"))
    h = ScriptHost(g, author=ORCID, language="en")
    h.ai = FakeAI()
    em.host.install(h)
    yield h
    em.host.uninstall()


def _plugin(perms):
    return plugins.Plugin("demo", "1.0.0", "dev", Path("."), {"code": {"permissions": perms}})


def test_api_version_is_1_4():
    assert em.API_VERSION == "1.4.0"            # 1.4: PropertyView.range (MICRO-COL10)


def test_models_is_a_permission_with_its_words():
    assert "models" in PKG.PERMISSIONS
    assert set(PKG.PERMISSION_WORDS) == set(PKG.PERMISSIONS)
    for name, w in PKG.PERMISSION_WORDS.items():
        assert w["en"] and w["it"], name
    assert PKG.PERMISSION_WORDS["models"]["en"] == "may send text to the language models"
    assert PKG.PERMISSION_WORDS["models"]["it"] == "può mandare testo ai modelli linguistici"


def test_a_package_declaring_models_validates(tmp_path):
    (tmp_path / "demo_pkg").mkdir()
    (tmp_path / "demo_pkg" / "__init__.py").write_text("plugin = None\n")
    (tmp_path / "em-extension.toml").write_text(textwrap.dedent('''\
        schema_version = "1.0.0"
        id = "demo-models"
        version = "0.1.0"
        name = "Demo"
        tagline = "Asks a model"
        maintainer = "tests"
        license = ["SPDX:GPL-3.0-or-later"]
        em_api_min = "1.3"
        type = "plugin"

        [code]
        entry = "demo_pkg:plugin"
        hosts = ["emstudio"]
          [code.permissions]
          models = "Sends the text of the source to a model"
          bogus = "Not a permission"
        '''))
    pkg = PKG.open_package(tmp_path)
    report = validate_archive(pkg)
    unknown = [p for p in report.errors if p.code == "permission_unknown"]
    assert [p.params.get("name") for p in unknown] == ["bogus"]


def test_a_plugin_without_models_is_refused(host):
    p = _plugin({"files": "Reads the source"})
    with plugins._as_caller(p, None):
        assert em.ai.sources() and em.ai.models()          # free: they send nothing
        for call in (lambda: em.ai.ask("x"), lambda: em.ai.job("round", max_calls=1),
                     lambda: em.ai.deposit("f", {}, "r")):
            with pytest.raises(em.EmError) as exc:
                call()
            assert exc.value.code == "no_models_permission"
            assert "models" in exc.value.messages["en"] and "demo" in exc.value.messages["en"]
            assert "può mandare testo ai modelli linguistici" in exc.value.messages["it"]
    assert host.ai.calls == []                              # the host was never called


def test_a_plugin_with_models_and_the_persons_own_code_pass(host):
    with plugins._as_caller(_plugin({"models": "Asks a model"}), None):
        assert em.ai.ask("x")["answer"] == "US 9"
        em.ai.job("round", max_calls=1)
        em.ai.deposit("f", {}, "r")
    em.ai.ask("y")                                          # the console: no plugin calling
    assert host.ai.calls == ["ask", "job", "deposit", "ask"]
    assert plugins.declares(_plugin({"models": "x"}), "models")
    assert not plugins.declares(_plugin({}), "models")


def test_the_yes_is_not_an_argument():
    for fn in (em.ai.ask, AI.ask):
        params = set(inspect.signature(fn).parameters)
        assert not params & {"accept_external", "consent", "yes", "external"}, params


def test_a_models_answer_written_in_a_room_is_a_proposal(host):
    """What a model writes stays a proposal (volatile): marked, only adds."""
    answer = em.ai.ask("units?")["answer"]
    with em.write("proposal from a model", volatile=True) as tx:
        nid = tx.add_node("US", answer)
    assert host.graph().find_node_by_id(nid).data.get("aux_volatile")
    with pytest.raises(em.Refused):
        with em.write("a change in a proposal", volatile=True) as tx:
            tx.update("US1", "description", "x")
