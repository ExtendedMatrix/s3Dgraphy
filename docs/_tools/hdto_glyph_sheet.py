"""The sheet of the HDT-O glyphs (MICRO-PT48, E.D. 12 Dec 2026), for the ECHOES
partners (FORTH, CyI): every glyph EMStudio draws for the nodes of the HDT-O view,
at two sizes, with its HDT-O class, its plain name and one line on when it is used.

Drawn from the DISTRIBUTED truth (`em_visual_rules.json` → `2d_glyphs`, through
`glyphs_from_svg.entry_to_svg`), never from a copy: rerun after a glyph changes.
The plain names and the HDT-O classes come from `2d_render_glyph_types.hdto_glyphs`
and `variant_glyphs`; the line on use is written here (it is documentation).

Sheet rules (E.D.'s «regole visive delle tavole», what holds for a technical sheet
with names): warm cream paper, wide margins, no frame or ornament, Baskerville
(Georgia as fallback), names in italic, the legend in small capitals; the glyphs
keep the language's own ink and grey, only their `paper` role takes the sheet's.

    python docs/_tools/hdto_glyph_sheet.py            # writes docs/glyphs/hdto-glyphs.svg
    python docs/_tools/hdto_glyph_sheet.py --drafts   # writes docs/glyphs/hdto-glyphs-drafts.svg

MICRO-PT75 (E.D. 19 Dec 2026, «tutta HDT-O con i suoi glifi»): every HDT-O class
without a glyph of its own takes the glyph of its family, a square plate in the
HDT-O grammar. MICRO-PT77 (E.D. 19 Dec 2026, «concordo … con i glifi»): the five
plates are approved (src/2D/hdto/) and are on this sheet; the drafts sheet is
withdrawn. `--drafts` still prints any HDT-O draft row a later MICRO adds.
    # the PDF: print the SVG with a headless Chromium (see the MICRO-PT48 report)
"""
from __future__ import annotations

import json
import pathlib
import sys
import textwrap
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from s3dgraphy.tools.glyphs_from_svg import entry_to_svg  # noqa: E402

OUT = ROOT / "docs" / "glyphs" / "hdto-glyphs.svg"
OUT_DRAFTS = ROOT / "docs" / "glyphs" / "hdto-glyphs-drafts.svg"
CREAM, INK, MUTED, RULE = "#FBF7EE", "#2B2118", "#6B5E50", "#D9CFBF"
FONT = "Baskerville, 'Libre Baskerville', Georgia, serif"

#: (2d_glyphs key, class code, plain name, when it is used)
ROWS = [
    ("heritage_entity", "HC1", "Heritage Entity",
     "An entity recognised as having heritage value; in EMStudio, a work once it is valued, "
     "or a catalogue entry identified with a work."),
    ("hdt", "HC2", "Heritage Digital Twin",
     "The digital twin of a heritage entity, at any scale: it gathers the proposition sets about it."),
    ("study", "HC9", "Study",
     "A study of a heritage entity; it produces the proposition sets."),
    ("project", "HC13", "Project",
     "The project that includes the studies."),
    ("graph", "HC16", "Heritage Proposition Set",
     "One Extended Matrix graph: a set of propositions a study makes about the entity."),
    ("heritage_valuation", "HC10", "Heritage Valuation",
     "A valuation by a community or an institution."),
    ("heritage_valuation:pending", "HC10", "Heritage Valuation — dashed",
     "A valuation proposed by the researcher, or one whose kind is not stated: dashed = hypothesis."),
    ("heritage_declaration", "HC12", "Heritage Declaration Event",
     "The formal act of an authority that opens or closes a valuation."),
    ("community", "E74", "Group — community or institution",
     "The group a valuation regards as origin (HP12) or is addressed to (HP13)."),
    ("crown", "HC10 ▸ work", "Crown of a work",
     "Over a work’s bubble while a valuation by a community or an institution is in force. Computed."),
    ("crown:pending", "HC10 ▸ work", "Crown of a work — pending",
     "Over a work’s bubble while only researcher’s proposals, or valuations of no stated kind, are in force. Computed."),
]

#: MICRO-PT75 → PT77: the family glyphs, approved by E.D. on 19 Dec 2026
FAMILY_ROWS = [
    ("hdto:physical", "HC3", "Tangible Heritage Entity — physical family",
     "A material heritage entity (an object, a building, a site): the Derynia icon of D7.1 Fig. 11."),
    ("hdto:conceptual", "HC4", "Intangible Heritage Entity — conceptual family",
     "An immaterial heritage entity: beliefs, practices, symbolic representations a work carries."),
    ("hdto:information", "HC5…", "Information family",
     "HC2, HC5–8, HC14–16, HC18 when shown by family: digital representations, sensor data, "
     "3D models, propositions, provenance documents."),
    ("hdto:event", "HC11…", "Event family",
     "HC11, HC17, HC19, HC20 (and HC9, HC12, HC13 when shown by family): heritage events, "
     "interventions, risk assessments, illicit removals."),
    ("hdto:entity", "HDT-O", "Any other HDT-O class",
     "The fallback plate of a class with no family glyph declared."),
]
ROWS = ROWS + FAMILY_ROWS

#: HDT-O glyphs still awaiting approval (none since MICRO-PT77)
DRAFT_ROWS: list = []


def main() -> None:
    drafts_sheet = "--drafts" in sys.argv[1:]
    rows = DRAFT_ROWS if drafts_sheet else ROWS
    out = OUT_DRAFTS if drafts_sheet else OUT
    if drafts_sheet and not rows:
        raise SystemExit("no HDT-O draft glyph: the drafts sheet is not printed (MICRO-PT77)")
    rules = json.loads((ROOT / "src/s3dgraphy/JSON_config/em_visual_rules.json").read_text(encoding="utf-8"))
    gl = rules["2d_glyphs"]
    # MICRO-PT50: the sheet shows approved glyphs only
    drafts = [k for k, _c, _n, _u in rows if gl[k].get("draft") or "/bozze/" in str(gl[k].get("source", ""))]
    if drafts and not drafts_sheet:
        raise SystemExit(f"draft glyphs cannot go on the sheet: {drafts}")
    W, H = 794, 1123                         # A4 at 96 px/in
    mx, top = 96, 150                        # margins: 25 mm at the sides
    big, small = 44, 16
    row_h = 72
    if len(rows) > 12:                       # MICRO-PT77: 16 rows on one A4
        big, row_h = 38, 56
    col_big, col_small, col_code, col_name = mx, mx + 76, mx + 118, mx + 196
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 {W} {H}">',
         f'<rect width="{W}" height="{H}" fill="{CREAM}"/>',
         f'<g font-family="{escape(FONT)}" fill="{INK}">',
         f'<text x="{mx}" y="{top - 48}" font-size="17" letter-spacing="0.6" font-variant="small-caps">{"The glyphs of the HDT-O view — drafts" if drafts_sheet else "The glyphs of the HDT-O view"}</text>',
         f'<text x="{mx}" y="{top - 26}" font-size="11.5" fill="{MUTED}">{"Family glyphs for the HDT-O classes without a glyph of their own. Drafts, awaiting approval." if drafts_sheet else "EMStudio, the graph editor of StratiGraph, draws these glyphs for the nodes of the HDT-O view."}</text>',
         f'<line x1="{mx}" y1="{top - 12}" x2="{W - mx}" y2="{top - 12}" stroke="{RULE}" stroke-width="0.8"/>']
    for i, (key, code, name, use) in enumerate(rows):
        e = gl[key]
        y = top + 8 + i * row_h
        a = e["aspect"]
        for size, x0, box in ((big, col_big, 64), (small, col_small, 30)):
            w, h = (size * a, size) if a <= 1 else (min(size * a, box), min(size * a, box) / a)
            inner = entry_to_svg(e, recolor={"paper": CREAM})
            inner = inner.replace('<svg xmlns="http://www.w3.org/2000/svg" ',
                                  f'<svg x="{x0 + (box - w) / 2:.2f}" y="{y + (big - h) / 2:.2f}" width="{w:.2f}" height="{h:.2f}" ', 1)
            p.append(inner)
        tight = row_h < 72
        p.append(f'<text x="{col_code}" y="{y + (16 if tight else 19)}" font-size="11.5" letter-spacing="0.4">{escape(code)}</text>')
        p.append(f'<text x="{col_name}" y="{y + (14 if tight else 17)}" font-size="13" font-style="italic">{escape(name)}</text>')
        # MICRO-PT50: a long line of use wraps inside the right margin (two lines fit a row)
        for j, line in enumerate(textwrap.wrap(use, 80 if tight else 76)):
            p.append(f'<text x="{col_name}" y="{y + (29 + j * 12.5 if tight else 35 + j * 14)}" font-size="{10 if tight else 10.5}" fill="{MUTED}">{escape(line)}</text>')
    yb = top + 8 + len(rows) * row_h + 10
    p.append(f'<line x1="{mx}" y1="{yb}" x2="{W - mx}" y2="{yb}" stroke="{RULE}" stroke-width="0.8"/>')
    p.append(f'<text x="{mx}" y="{yb + 20}" font-size="9" fill="{MUTED}" font-variant="small-caps">'
             f'Each glyph at two sizes · HDT-O v1.1 classes (E74: CIDOC CRM) · drawn from s3Dgraphy, '
             f'em_visual_rules {escape(rules["version"])}, 2d_glyphs</text>')
    p.append("</g></svg>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(p) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
