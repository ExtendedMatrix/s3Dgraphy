"""The dead IRIs the CIDOC registry found (MICRO «gli IRI morti del registro», 25 Dec 2026).

The two datamodel IRIs the registry session listed on 18 Dec 2026
(``crmgeo:SP10_Declarative_Time-Span``, ``crmsci:S4_Observation``) were repaired
in the node datamodel by MICRO-PT65 (1.6.78); their old names still lived on in
the prose documentation and in the Italian docs-api catalogues. Every prefixed
CIDOC-family term the docs write must be one the registry resolves, except the
names frozen below.
"""

import re
from pathlib import Path

from s3dgraphy import cidoc_registry as cr

ROOT = Path(__file__).resolve().parent.parent

#: Prefixed names the docs may still write that no registered release declares,
#: each with its reason. SemanticShapeNode's SP5 was struck off on 25 Dec 2026
#: (E.D.: «E73 va bene», docs/api/nodes.rst now says crm:E73_Information_Object).
#: What remains is the projection of the ``geometry`` quale, a decision of its own
#: still open (em_qualia_types: «DEFAULT, defensible, NOT final», with E36 as the
#: alternative, to be decided with em:AnnotationRegion; confirm_with Felicetti).
KNOWN_DOC_DEAD = {
    "crmgeo:SP5_Geometric_Place_Expression",   # docs/DATA_FORMALIZATIONS.md, geometry quale
}

_PREFIXED = re.compile(
    r"\b(crm|crmarchaeo|crmsci|crmdig|crminf|crmgeo):([A-Za-z][A-Za-z0-9_.\-]*[A-Za-z0-9])")


def _doc_files():
    found = []
    for base, globs in ((ROOT / "docs", ("*.rst", "*.md")),
                        (ROOT / "docs-api", ("*.rst", "*.po"))):
        for g in globs:
            found += [p for p in base.rglob(g) if "_build" not in p.parts]
    return sorted(found)


def _dead_in_docs():
    dead = {}
    for p in _doc_files():
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for m in _PREFIXED.finditer(line):
                term = f"{m.group(1)}:{m.group(2)}"
                if cr.resolve(term) is None:
                    dead.setdefault(term, []).append(f"{p.relative_to(ROOT)}:{i}")
    return dead


def test_the_datamodels_have_no_dead_iri():
    assert [a for a in cr.audit_datamodel() if a["status"] == "dead"] == []


def test_the_repaired_names_resolve():
    assert cr.resolve("crmgeo:SP10_DeclarativeTime-Span") == "crmgeo:SP10_DeclarativeTime-Span"
    assert cr.resolve("crmsci:S4_Single_Observation") == "crmsci:S4_Single_Observation"


def test_the_docs_write_no_dead_cidoc_name():
    dead = _dead_in_docs()
    new = {t: where for t, where in dead.items() if t not in KNOWN_DOC_DEAD}
    assert new == {}, f"dead CIDOC names in the docs: {new}"


def test_the_frozen_doc_names_are_still_there():
    dead = _dead_in_docs()
    gone = KNOWN_DOC_DEAD - set(dead)
    assert gone == set(), f"repaired, strike them off KNOWN_DOC_DEAD: {sorted(gone)}"


def test_the_horizon_and_the_negative_unit_in_the_datamodel():
    import json
    nodes = json.loads((ROOT / "src/s3dgraphy/JSON_config/s3Dgraphy_node_datamodel.json")
                       .read_text(encoding="utf-8"))
    text = json.dumps(nodes)
    assert '"cidoc": "crmgeo:SP10_DeclarativeTime-Span"' in text
    assert '"cidoc": "crmsci:S4_Single_Observation"' in text
