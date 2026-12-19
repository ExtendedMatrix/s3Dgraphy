"""Proof sheets of DRAFT glyphs (MICRO-PT79, E.D. 19 Dec 2026): every draft at
96, 32 and 16 px of height, on a light and on a dark ground, with its key and
what it shows — to judge a drawing before E.D. approves it.

Drawn from the SVG files themselves in src/2D/bozze/ (a draft need not be in
em_visual_rules yet). On the dark ground the plate grammar is recoloured the
way a theme recolours it (paper → dark, ink → light, ground → lighter grey);
the dark-filled unit frames (USV) are left as they are.

    python docs/_tools/draft_glyph_sheet.py signs      # docs/glyphs/pt79-signs-drafts.svg
    python docs/_tools/draft_glyph_sheet.py narratives # docs/glyphs/pt79-dln-emn-drafts.svg
    # the PDF: print the SVG with a headless Chromium (see the MICRO-PT48 report)
"""
from __future__ import annotations

import pathlib
import re
import sys
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parents[2]
BOZZE = ROOT / "src/s3dgraphy/JSON_config/src/2D/bozze"
OUT = ROOT / "docs" / "glyphs"
CREAM, INK, MUTED, RULE, DARK = "#FBF7EE", "#2B2118", "#6B5E50", "#D9CFBF", "#1F1F1F"
FONT = "Baskerville, 'Libre Baskerville', Georgia, serif"
DARK_MAP = {"#FFFFFF": "#2B2B2B", "#333333": "#E6E6E6", "#6E6E6E": "#A8A8A8"}

SHEETS = {
    "signs": ("The sign in the corner of the unit — drafts (MICRO-PT79)", "pt79-signs-drafts.svg", [
        ("UL.svg", "UL (redrawn)", "the UL with the hammer in the corner"),
        ("US_pictorial.svg", "US:pictorial", "the pictorial US: a US with the brush"),
        ("hammer.svg", "mark:hammer", "the sign of the working unit"),
        ("brush.svg", "mark:brush", "the sign of the pictorial unit"),
    ]),
    "narratives": ("DLN and EMN — drafts (MICRO-PT79)", "pt79-dln-emn-drafts.svg", [
        ("cidoc_dln_Narrative.svg", "dln:Narrative", "a narrative"),
        ("cidoc_dln_Narration.svg", "dln:Narration", "the text that narrates it"),
        ("cidoc_dln_Fabula.svg", "dln:Fabula", "the story as a chain of events"),
        ("cidoc_dln_Event.svg", "dln:Event", "an event of the narrative"),
        ("cidoc_dln_ActorWithRole.svg", "dln:ActorWithRole", "an actor in a role"),
        ("cidoc_dln_Role.svg", "dln:Role", "a role"),
        ("cidoc_dln_Proposition.svg", "dln:Proposition", "subject · predicate · object"),
        ("cidoc_dln_Biography.svg", "dln:Biography", "the narrative of a life"),
        ("emn_UN_general.svg", "EMN · UN general", "narrator, ambient sound"),
        ("emn_UN_specific.svg", "EMN · UN specific", "one line, a gesture"),
        ("emn_character.svg", "EMN · character", "a character, a USV"),
        ("emn_scene.svg", "EMN · scene", "units hosting one narration"),
        ("mark_voice.svg", "mark:voice", "sign of the general UN"),
        ("mark_speech.svg", "mark:speech", "sign of the specific UN"),
        ("mark_character.svg", "mark:character", "sign of the character"),
        ("mark_scene.svg", "mark:scene", "sign of the scene"),
    ]),
}


def inner(path: pathlib.Path, dark: bool) -> tuple[str, float, float]:
    text = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r"<\?xml[^>]*>", "", text)
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', text).group(1).replace(",", " ").split()]
    body = re.sub(r"^\s*<svg[^>]*>|</svg>\s*$", "", text.strip(), flags=re.S)
    plated = "#0F0F0F" not in body and "#0f0f0f" not in body
    if dark and plated:
        for a, b in DARK_MAP.items():
            body = re.sub(a, b, body, flags=re.I)
    return body, vb[2], vb[3]


def draw(sheet: str) -> pathlib.Path:
    title, out, rows = SHEETS[sheet]
    W, rowh, left = 1400, 130, 40
    H = 120 + rowh * len(rows) + 60
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
             f'<rect width="{W}" height="{H}" fill="{CREAM}"/>',
             f'<text x="{left}" y="56" font-family="{FONT}" font-size="26" fill="{INK}">{escape(title)}</text>',
             f'<text x="{left}" y="84" font-family="{FONT}" font-size="13" fill="{MUTED}" letter-spacing="1">'
             f'BOZZE · 96 / 32 / 16 PX · LIGHT AND DARK · src/2D/bozze/ · to be approved by E.D.</text>']
    y = 120
    for fname, key, what in rows:
        x = left
        parts.append(f'<text x="{x}" y="{y + 40}" font-family="{FONT}" font-size="16" font-style="italic" fill="{INK}">{escape(key)}</text>')
        parts.append(f'<text x="{x}" y="{y + 62}" font-family="{FONT}" font-size="12" fill="{MUTED}">{escape(what)}</text>')
        x = 290
        for dark in (False, True):
            body, vw, vh = inner(BOZZE / fname, dark)
            ws = [h * vw / vh for h in (96, 32, 16)]
            bw = sum(ws) + 18 * 3 + 10
            if dark:
                parts.append(f'<rect x="{x - 14}" y="{y}" width="{bw + 14}" height="{rowh - 14}" rx="6" fill="{DARK}"/>')
            for h, w in zip((96, 32, 16), ws):
                parts.append(f'<svg x="{x:.1f}" y="{y + (rowh - 14 - h) / 2}" width="{w:.1f}" height="{h}" viewBox="0 0 {vw} {vh}">{body}</svg>')
                x += w + 18
            x = 290 + 560
        parts.append(f'<line x1="{left}" y1="{y + rowh - 4}" x2="{W - left}" y2="{y + rowh - 4}" stroke="{RULE}"/>')
        y += rowh
    parts.append("</svg>")
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / out
    p.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return p


if __name__ == "__main__":
    for s in (sys.argv[1:] or list(SHEETS)):
        print(draw(s))
