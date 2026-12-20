"""MICRO-PT89 (E.D., 20 Dec 2026) · a profile says whose it is: ``scope``.

``community`` — the dialect of a scientific community (geophysics, spot
heights); ``project`` — the package of one project or partner (STARC). Absent,
the scope is computed by the rule of MICRO-PT88 (compatibility) and the
validator warns.
"""
import json
import shutil
from pathlib import Path

import pytest

from s3dgraphy import profiles as P

DATA = Path(__file__).parent / "data" / "profiles"
SEPARATE = DATA / "esempio-statuaria"
EM_PROFILES = Path(__file__).resolve().parents[2] / "em-profiles" / "profiles"


def _copy(tmp_path: Path, fn) -> Path:
    dst = tmp_path / SEPARATE.name
    shutil.copytree(SEPARATE, dst)
    f = dst / "profile.json"
    m = json.loads(f.read_text(encoding="utf-8"))
    fn(m)
    f.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    return dst


def test_the_schema_declares_scope_community_or_project():
    prop = P.schema_for("0.2")["properties"]["scope"]
    assert prop["enum"] == ["community", "project"]
    assert "scope" not in P.schema_for("0.2")["required"]
    assert P.SCOPES == ("community", "project")


def test_a_declared_scope_wins_over_the_content():
    assert P.profile_scope({"scope": "project", "qualia": [{"id": "x"}]}) == "project"
    assert P.profile_scope({"scope": "community"}) == "community"
    assert P.scope_declared({"scope": "project"})
    assert not P.scope_declared({"scope": "partner"})


def test_without_scope_the_rule_of_pt88_still_reads():
    for key in P.COMMUNITY_KEYS:
        assert P.profile_scope({key: [{"id": "a"}]}) == "community"
    assert P.profile_scope({"mappings": [{"id": "m"}]}) == "project"
    assert P.profile_scope({"scope": "other", "mappings": []}) == "project"
    assert P.profile_scope(None) == "community"


def test_a_missing_scope_is_a_warning_in_two_languages(tmp_path):
    r = P.validate(_copy(tmp_path, lambda m: m.pop("scope", None)))
    assert r.ok and "scope_missing" in r.codes("warning")
    p = next(p for p in r.warnings if p.code == "scope_missing")
    assert "'community'" in p.text("en") and "scope non è dichiarato" in p.text("it")


def test_a_declared_scope_is_silent_and_a_wrong_one_refused(tmp_path):
    r = P.validate(_copy(tmp_path / "a", lambda m: m.update(scope="community")))
    assert r.ok and "scope_missing" not in r.codes("warning")
    pytest.importorskip("jsonschema")
    r = P.validate(_copy(tmp_path / "b", lambda m: m.update(scope="partner")))
    assert "schema" in r.codes("error")


def test_the_profile_reads_its_scope():
    prof = P.Profile(manifest={"scope": "project"})
    assert prof.scope == "project"
    assert P.Profile(manifest={"qualia": [{"id": "q"}]}).scope == "community"


@pytest.mark.skipif(not EM_PROFILES.exists(), reason="em-profiles is not beside this one")
@pytest.mark.parametrize("name,scope", [("geofisica", "community"), ("quote", "community"), ("starc", "project")])
def test_the_profiles_of_em_profiles_declare_their_scope(name, scope):
    m = json.loads((EM_PROFILES / name / "data" / "profile.json").read_text(encoding="utf-8"))
    assert m.get("scope") == scope
    # the declaration agrees with the rule it replaces
    assert P.profile_scope({k: v for k, v in m.items() if k != "scope"}) == scope
