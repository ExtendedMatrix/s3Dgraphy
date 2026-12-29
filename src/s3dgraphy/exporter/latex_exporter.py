"""L1 — a narrative projected to LaTeX, with its sources as a `.bib`.

**This is an exporter, not a renderer.** It emits two strings — a `.tex` body and
a `.bib` bibliography — and asks no LaTeX engine to exist. Nothing here typesets,
chooses a document class, or picks a font: those belong to whoever compiles.

The projection follows the same discipline as the RDF one: **project the value,
not the authoring**. A `Block` is not reified into anything — no environment named
after it, no marker recording that the text arrived in three pieces. Prose becomes
prose. An embed becomes what a printed page would put there: a figure with a
caption for something you look at, a citation for something you read. That
distinction is the whole mapping, and it is drawn from the embed's `view_type`.

Two rules kept the design honest:

* **Nothing is invented.** A source with no metadata becomes a minimal `@misc`
  with the title it has and nothing more — no guessed year, no fabricated author.
  A bibliography that invents a date is worse than one that admits it lacks one.
* **Keys come from ids.** A bib key is derived from the node id, deterministically,
  so `\\cite{}` in the `.tex` and the entry in the `.bib` cannot drift, and a
  re-export produces the same keys for the same graph.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ..nodes.narrative_node import (FIGURE_REF_PREFIX, UNVALIDATED_MARK,
                                     UNVALIDATED_NOTICE, figure_labels,
                                     figure_of, figure_variant, is_figure_ref,
                                     is_unvalidated, numbering_on,
                                     render_mention_tokens,
                                     substitute_mentions)

#: View types that a printed page CITES rather than shows. A source and a document
#: are things the reader could go and read; everything else in the vocabulary is
#: something they look at, and becomes a figure.
CITED_VIEW_TYPES = ("source", "document")

#: LaTeX's special characters, and what to write instead. Order matters:
#: the backslash must be replaced first, or it would escape the replacements.
#:
#: The GUILLEMETS are here for a measured reason: an EM narrative is full of
#: «…» (the scaffolder writes «da scrivere», embed captions quote node names
#: that way), and the bare characters reach a compiler as "\guillemetleft
#: unavailable in encoding" unless the document loads T1 fontenc. The T1
#: commands say the same thing and need no luck — and the complete document this
#: exporter now writes loads T1 anyway, so both halves agree.
_ESCAPES = (
    ("\\", r"\textbackslash{}"),
    ("&", r"\&"),
    ("%", r"\%"),
    ("$", r"\$"),
    ("#", r"\#"),
    ("_", r"\_"),
    ("{", r"\{"),
    ("}", r"\}"),
    ("~", r"\textasciitilde{}"),
    ("^", r"\textasciicircum{}"),
    ("\u00ab", r"\guillemotleft{}"),
    ("\u00bb", r"\guillemotright{}"),
)


def latex_escape(text: str) -> str:
    """Make `text` safe to place in a LaTeX document.

    Applied to everything that came from the graph — names, descriptions, prose.
    An archaeological record is full of `US_101`, `40%`, `Smith & Jones`: without
    this, the export produces a file that does not compile, which is a worse
    failure than an ugly one because it looks like the exporter's fault.
    """
    out = str(text or "")
    for char, replacement in _ESCAPES:
        out = out.replace(char, replacement)
    return out


def _markdown_to_latex(text: str) -> str:
    """The narrow markdown the narrative editor writes → LaTeX.

    `**bold**`, `*italic*`, `` `code` `` and blank-line paragraphs, which is
    exactly what the authoring UI offers. Escaping happens FIRST, so a literal
    asterisk in the prose cannot become emphasis and a brace cannot become a
    group; the markers are then re-read from the escaped text.
    """
    paragraphs = []
    for para in re.split(r"\n{2,}", str(text or "")):
        if not para.strip():
            continue
        body = latex_escape(para.strip())
        body = re.sub(r"\*\*([^*]+)\*\*", r"\\textbf{\1}", body)
        body = re.sub(r"\*([^*]+)\*", r"\\emph{\1}", body)
        body = re.sub(r"`([^`]+)`", r"\\texttt{\1}", body)
        body = body.replace("\n", " ")
        paragraphs.append(body)
    return "\n\n".join(paragraphs)


def bib_key(node_id: str) -> str:
    """A stable, deterministic BibTeX key for a node id.

    BibTeX keys may not contain spaces, commas, braces or the characters that
    delimit entries; EM ids are UUIDs or dotted names like `D.1`. The mapping is
    therefore: keep alphanumerics, turn every run of anything else into a single
    `-`, and prefix `em:` so a key is recognisable as ours and cannot collide with
    hand-written entries in a bibliography the author merges this into.

    Deterministic on purpose: the same graph exports the same keys, so a document
    that already `\\cite{}`s them keeps working after a re-export.
    """
    slug = re.sub(r"[^A-Za-z0-9]+", "-", str(node_id or "")).strip("-")
    return f"em:{slug or 'unknown'}"


def _label(prefix: str, node_id: str) -> str:
    """A `\\label` that is stable and unique, on the same principle as bib keys."""
    slug = re.sub(r"[^A-Za-z0-9]+", "-", str(node_id or "")).strip("-")
    return f"{prefix}:{slug or 'unknown'}"


def _node_data(node: Any) -> Dict[str, Any]:
    data = getattr(node, "data", None)
    return data if isinstance(data, dict) else {}


def _first(data: Dict[str, Any], *keys: str) -> Optional[str]:
    """The first key that carries something. Used to read metadata that different
    producers spell differently, without pretending a missing field is present."""
    for key in keys:
        value = data.get(key)
        if value not in (None, "", [], {}):
            return str(value)
    return None


def _author_label(node: Any) -> str:
    """A person or model as a byline reads them: "Surname, Name" when the node
    carries both, else whatever name there is."""
    data = _node_data(node)
    name = _first(data, "name") or getattr(node, "name", "") or ""
    surname = _first(data, "surname")
    if surname and name:
        # MICRO-K §B5: «Demetrescu, Emanuel», not «Demetrescu, Emanuel Demetrescu»
        from ..person_name import byline
        return byline(name, surname) or f"{surname}, {name}"
    return str(surname or name or getattr(node, "node_id", ""))


def _person_key(label: str) -> str:
    """A spelling-insensitive identity for a person's name.

    Needed because a narrative carries the author BOTH as free text
    (``data.author``, e.g. "Emanuel Demetrescu") and as AuthorNodes reached
    through the blocks (→ "Demetrescu, Emanuel"). They are one person, and a
    by-line reading "A cura di Emanuel Demetrescu, Demetrescu, Emanuel" is the
    kind of small wrongness that makes a document look unproofread.

    Sorted, case-folded alphanumeric tokens: order and punctuation stop
    mattering, while two genuinely different people stay different.
    """
    tokens = re.findall(r"[A-Za-z0-9]+", str(label or "").lower())
    return " ".join(sorted(tokens))


# ── the bibliography ─────────────────────────────────────────────────────────

def _bib_entry(node: Any, graph: Any = None) -> Tuple[str, str]:
    """One BibTeX entry for a document/source node → `(key, text)`.

    The entry type is chosen from what the node actually knows, not from a guess:
    a node with a URL and no year is `@misc` with a `url`; one with author and
    year is `@book`-shaped only if it says so. In practice EM documents rarely
    carry structured bibliographic metadata, so `@misc` is the honest default —
    and `@misc` with a title is a valid, citable entry, whereas an `@article`
    missing journal and year is a broken one.
    """
    node_id = getattr(node, "node_id", "")
    data = _node_data(node)
    key = bib_key(node_id)

    title = _first(data, "title") or getattr(node, "name", "") or node_id
    fields: List[Tuple[str, str]] = [("title", latex_escape(title))]

    from ..data_to_nodes import cited_of
    cited = cited_of(graph, node)
    author = _first(data, "author", "authors", "creator") or cited.get("author")
    if author:
        fields.append(("author", latex_escape(author)))
    year = _first(data, "year", "date") or cited.get("year") or _first(data, "created")
    if year:
        fields.append(("year", latex_escape(year)))
    url = _first(data, "url", "locator") or getattr(node, "url", None)
    if url:
        # `url` goes in verbatim: escaping it would break the link, and BibTeX
        # styles expect the raw string. It is the one field that is not escaped.
        fields.append(("url", str(url)))
    note = getattr(node, "description", "") or ""
    if note:
        fields.append(("note", latex_escape(note)))
    # The EM id travels as `keywords` so a printed bibliography can be traced
    # back to the graph. Not decoration: it is how a reader of the PDF finds the
    # node the citation came from.
    fields.append(("keywords", latex_escape(f"EM:{node_id}")))

    body = ",\n  ".join(f"{name} = {{{value}}}" for name, value in fields)
    return key, f"@misc{{{key},\n  {body}\n}}"


# ── the document ─────────────────────────────────────────────────────────────

#: Where a supplied figure is written, relative to `main.tex`. One folder, named
#: after what it holds: the LaTeX export is the only one of the four that cannot
#: be a single file (a `.tex` references its images), so it travels as a ZIP with
#: this directory inside — and the path in the document has to match it.
FIGURE_DIR = "fig"


def figure_file(view_type: Any, node_id: Any, suffix: str = ".pdf") -> str:
    """The file name a supplied figure gets: ``fig/matrix-EP1.pdf``.

    Derived from (what is shown, what it shows), like the wire key, so the file
    beside the document and the `\\includegraphics` inside it cannot drift; and
    sanitised, because a node id is free text and `\\includegraphics` chokes on
    spaces and braces.
    """
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", f"{view_type}-{node_id}").strip("-")
    return f"{FIGURE_DIR}/{safe or 'figura'}{suffix}"


def _figure_label(label: str) -> str:
    """The `\\label` of a figure of an epoch or an activity (MICRO-SEG24), from
    its ``options.figure.label`` — what `[[fig:<label>]]` refers to."""
    return _label("fig", f"n-{label}")


def _figure(node: Any, view_type: str, caption_extra: str = "",
            figure_path: Optional[str] = None, *, caption_full: str = "",
            label: str = "") -> str:
    """An embed the reader LOOKS at → a figure, with its caption.

    With `figure_path` (a file the caller is writing beside the document) this is
    a real `\\includegraphics`. Without one it stays a **commented** include next
    to a real caption and label: the document still compiles, the cross-reference
    still works, and the author can drop a file in and uncomment.

    The placeholder used to be the ONLY behaviour, on the grounds that this
    exporter does not know where the author will put the images. True — and the
    consequence, measured on 20 Aug 2026, was a PDF with captions and no
    matrices. So the caller that DOES know (the transport, which writes the ZIP)
    passes the path, and the principle survives as the fallback.
    """
    node_id = getattr(node, "node_id", "")
    name = getattr(node, "name", "") or node_id
    caption = latex_escape(name)
    if caption_extra:
        caption = f"{caption} — {latex_escape(caption_extra)}"
    if caption_full:
        # MICRO-SEG24 · a figure of an epoch or an activity: its caption is
        # whole (title, dates, source), written by the author or by the app
        caption = latex_escape(caption_full)
    if figure_path:
        picture = f"  \\includegraphics[width=\\linewidth]{{{figure_path}}}\n"
    else:
        picture = (
            f"  % {view_type}: {node_id} — drop the exported image in and uncomment\n"
            f"  % \\includegraphics[width=\\linewidth]{{{node_id}}}\n")
    return (
        "\\begin{figure}[htbp]\n"
        "  \\centering\n"
        + picture
        + f"  \\caption{{{caption}}}\n"
        f"  \\label{{{label or _label('fig', node_id)}}}\n"
        "\\end{figure}"
    )


def _latex_mention(mention: Any) -> str:
    """A `[[id]]` mention on the printed page: the node's name in `\\emph{}`, or
    the unresolved wording in bold, as an unresolved embed prints it. A figure's
    reference (`[[fig:<label>]]`, MICRO-SEG24) is `Fig.~\\ref{…}`: LaTeX numbers
    its own figures, and the reference follows them."""
    if mention.resolved and is_figure_ref(mention.ref):
        return "Fig.~\\ref{" + _figure_label(mention.ref[len(FIGURE_REF_PREFIX):]) + "}"
    if mention.resolved:
        return "\\emph{" + latex_escape(mention.label) + "}"
    return "\\textbf{" + latex_escape(mention.label) + "}"


def _unresolved(ref: str) -> str:
    """A reference the graph no longer answers. Stated in the output rather than
    dropped: a silent omission in a printed text is unrecoverable."""
    return (f"% unresolved reference: {ref} — the graph has no node with this id\n"
            f"\\textbf{{[riferimento non risolto: {latex_escape(ref)}]}}")


#: The smallest preamble that COMPILES an EM narrative, and nothing more.
#:
#: One package per real need, each one earned by something the exporter emits:
#: `inputenc`/`fontenc` for the accents and the guillemets an Italian record is
#: made of, `babel` for Italian hyphenation and captions, `graphicx` because an
#: embed becomes a `figure`, `hyperref` because a narrative cites and cross-refs.
#: No geometry, no fonts, no style: the file has to compile, not to be designed.
_PREAMBLE = (
    "\\documentclass[11pt,a4paper]{article}",
    "\\usepackage[utf8]{inputenc}",
    "\\usepackage[T1]{fontenc}",
    "\\usepackage[italian]{babel}",
    "\\usepackage{graphicx}",
    "\\usepackage[hidelinks]{hyperref}",   # also gives \\url{} for the bibliography
)

#: The mark of a paragraph no person validated is ⚠︎ = U+26A0 + the text
#: variation selector U+FE0E, the same characters as in every other format.
#: pdfLaTeX has a glyph for neither, so the complete document declares them — a
#: boxed "!", drawable with no package, and an empty selector — and only when
#: such a paragraph is actually printed.
_UNVALIDATED_PREAMBLE = (
    "\\DeclareUnicodeCharacter{26A0}{\\fbox{\\textbf{!}}}",
    "\\DeclareUnicodeCharacter{FE0E}{}",
)


def _bibitem_text(entry: str) -> str:
    """A `\\bibitem` line rendered from the BibTeX entry this exporter built.

    Read back off the entry rather than re-derived from the node: the two must
    say the same thing, and the only way to guarantee that is to have one source.
    Fields are already LaTeX-escaped (`_bib_entry` escaped them), so nothing is
    escaped twice here — a URL in particular must stay verbatim.
    """
    fields: Dict[str, str] = {}
    for match in re.finditer(r"(\w+)\s*=\s*\{(.*?)\},?\s*$", entry, re.MULTILINE):
        fields[match.group(1).lower()] = match.group(2).strip()
    bits: List[str] = []
    if fields.get("author"):
        bits.append(fields["author"] + ",")
    bits.append("\\emph{" + (fields.get("title") or "senza titolo") + "}")
    if fields.get("year"):
        bits.append("(" + fields["year"] + ")")
    if fields.get("note"):
        bits.append("— " + fields["note"])
    if fields.get("url"):
        bits.append("\\url{" + fields["url"] + "}")
    text = " ".join(bits)
    # …and one full stop, not two: a note that already ends in one is a sentence
    return text if text.endswith((".", "!", "?")) else text + "."


def export_narrative_latex(graph: Any, narrative_id: str, *,
                           fragment: bool = False,
                           figures: Optional[Dict[str, Any]] = None,
                           figure_suffix: str = ".pdf",
                           include_unvalidated: bool = False) -> Dict[str, Any]:
    """Project one NarrativeNode to `{"tex": ..., "bib": ..., "excluded": [...]}`.

    **What no person validated is not printed** (E.D., 29 Sep 2026): a prose
    block with `ai_generated` and no `validated_by` is left out, and listed in
    `excluded` (`narrative_node.unvalidated_for_export`). With
    `include_unvalidated=True` it is printed with `UNVALIDATED_NOTICE` at its
    start, and `excluded` is empty. `excluded` is an ADDED key: a caller reading
    `tex` and `bib` is unaffected.

    **`tex` is a COMPLETE, compilable document by default** — preamble,
    `\\begin{document}`, body, `\\end{document}`.
    
    It used to be a body only, to be `\\input{}` into the author's own preamble,
    on the principle that an exporter should not choose the layout of somebody
    else's book. The principle is right and the default was wrong: measured on
    20 Aug 2026, the exported file opened in a LaTeX editor as three errors —
    "Undefined control sequence \\section", "Missing \\begin{document}",
    "\\guillemetleft unavailable in encoding" — while the HTML export of the same
    narrative opened as a page. An export nobody can compile is not an export,
    and "it is a fragment" is a fact the file states in a comment that a compiler
    does not read.
    
    So the fragment is still available, as `fragment=True`: the same body, with a
    header saying which packages it needs. A caller who has a preamble asks for
    it; everybody else gets a file that works.

    `bib` holds one entry per cited source, keyed by :func:`bib_key`. It is
    unchanged by this flag — a bibliography is not part of a preamble.

    `figures` names which embeds have a rendered image beside the document (keys
    from :func:`s3dgraphy.narrative.bake.figure_key`, e.g. `"matrix:EP1"`; only
    the keys are read, the values may be the bytes or anything truthy). Those
    become real `\\includegraphics{fig/…}`; the rest keep the commented
    placeholder. The caller is the one writing `fig/`, which is why it is the one
    that says what is in there — this function never touches a filesystem.

    Raises ``KeyError`` when `narrative_id` names no narrative in the graph:
    exporting nothing under a name the caller believes in would be worse.
    """
    node = graph.find_node_by_id(narrative_id)
    if node is None or getattr(node, "node_type", None) != "narrative":
        raise KeyError(f"no narrative node with id {narrative_id!r}")

    lookup = {getattr(n, "node_id", None): n for n in getattr(graph, "nodes", [])}
    from ..narrative.bake import _name_resolver
    node_name_of = _name_resolver(lookup)
    # MICRO-SEG24 · `[[fig:<label>]]` resolves when the story has that figure
    fig_labels = figure_labels(node.chapters, True, lambda r: r in lookup)

    def name_of(ref: str) -> Optional[str]:
        if is_figure_ref(ref):
            number = fig_labels.get(ref[len(FIGURE_REF_PREFIX):].strip())
            return f"Fig. {number}" if number else None
        return node_name_of(ref)
    lines: List[str] = []
    bib_entries: Dict[str, str] = {}     # key → entry, so a source cited twice
                                         # yields one entry (dict, not a list)
    cited_order: List[str] = []

    def cite(target: Any) -> str:
        key, entry = _bib_entry(target, graph)
        if key not in bib_entries:
            bib_entries[key] = entry
            cited_order.append(key)
        return key

    title = getattr(node, "name", "") or narrative_id
    lines.append(f"% EM Narrative — {narrative_id}")
    lines.append("% generated by s3dgraphy.exporter.latex_exporter")
    if fragment:
        # A fragment cannot compile alone, and the one thing its reader needs to
        # know is what the body ASSUMES — said as a requirement, not as an
        # apology.
        lines.append("% this is a BODY to \\input{} into your own preamble; it "
                     "needs")
        lines.append("%   \\usepackage[T1]{fontenc}  (guillemets), "
                     "graphicx (figures), hyperref (links)")
        if figures:
            lines.append(f"% …and it expects the figures in ./{FIGURE_DIR}/ "
                         f"beside the file that \\input{{}}s this one")
        if include_unvalidated and node.unvalidated_for_export():
            lines.append("%   and, for the ⚠︎ mark of unvalidated paragraphs, "
                         "\\DeclareUnicodeCharacter{26A0} and {FE0E}")
    else:
        lines.extend(_PREAMBLE)
        if numbering_on(getattr(node, "data", None)):
            # MICRO-SEG24 · figures numbered by chapter (8.1, 8.2…), as the
            # editor numbers them: a chapter is a \\section here
            lines.append("\\counterwithin{figure}{section}")
        if include_unvalidated and node.unvalidated_for_export():
            lines.extend(_UNVALIDATED_PREAMBLE)
        lines.append(f"\\title{{{latex_escape(title)}}}")
        lines.append("\\date{}")
        lines.append("\\begin{document}")
    lines.append("")
    lines.append(f"\\section*{{{latex_escape(title)}}}")
    description = getattr(node, "description", "") or ""
    if description:
        lines.append("")
        lines.append(_markdown_to_latex(description))

    # ── the byline, and the honesty it carries (N8) ───────────────────────────
    # People who can be asked about a claim come first, as responsible; a model
    # that drafted text is stated as assistance, in a footnote rather than a
    # by-line, because it is not an author. And unendorsed AI text is FLAGGED:
    # a printed page cannot show a badge, so it says so in words.
    responsible: List[str] = []
    assisting: List[str] = []
    seen_people: set = set()
    for author_id in node.author_refs(include_unvalidated=include_unvalidated):
        author_node = lookup.get(author_id)
        label = _author_label(author_node) if author_node else author_id
        is_ai = getattr(author_node, "node_type", "") == "author_ai"
        target = assisting if is_ai else responsible
        key = _person_key(label)
        if key in seen_people:
            continue
        seen_people.add(key)
        target.append(label)
    # The narrative's own `data.author` is free text and usually names somebody
    # who is ALSO an AuthorNode, spelled the other way round: same person, two
    # spellings, one by-line.
    declared = _first(_node_data(node), "author")
    if declared and _person_key(declared) not in seen_people:
        seen_people.add(_person_key(declared))
        responsible.insert(0, declared)

    if responsible:
        lines.append("")
        lines.append("\\noindent\\textit{A cura di }"
                     + latex_escape(", ".join(responsible)) + ".")
    if assisting:
        lines.append("\\footnote{Con l'assistenza di "
                     + latex_escape(", ".join(assisting))
                     + ". Il testo generato è stato rivisto e avallato da una "
                       "persona, tranne dove indicato.}")
    excluded = [] if include_unvalidated else node.unvalidated_for_export()
    pending = [b for _c, b in node.blocks_iter()
               if include_unvalidated and is_unvalidated(b) and (b.text or "").strip()]
    if excluded:
        lines.append("")
        lines.append(f"% {len(excluded)} AI block(s) NOT validated by a person "
                     f"were left out of this export")
    if pending:
        lines.append("")
        lines.append(f"% {len(pending)} AI block(s) are NOT validated by a person")
        lines.append("\\noindent\\textbf{Nota.} "
                     + f"{len(pending)} "
                     + ("paragrafo di questo testo è" if len(pending) == 1
                        else "paragrafi di questo testo sono")
                     + " una bozza generata automaticamente e non validata da "
                       "una persona, inclusa su richiesta; "
                     + ("è segnalato" if len(pending) == 1 else "sono segnalati")
                     + f" nel testo con {UNVALIDATED_MARK}.")

    # The prompts behind generated text are DocumentNodes, and a prompt is a
    # source: it goes in the bibliography like any other, so "how did the machine
    # come to write this" is answerable from the printed page.
    for prompt_id in node.prompt_refs(include_unvalidated=include_unvalidated):
        prompt = lookup.get(prompt_id)
        if prompt is not None:
            cite(prompt)

    # ── chapters ─────────────────────────────────────────────────────────────
    # MICRO-SEG22 · LaTeX numbers its own sectioning (1, 1.1, 1.1.1 — the
    # numbers of the editor's outline, a subsection with no section above it
    # included: «1.0.1» there and here); `numbering: false` uses the starred
    # commands, which print no number.
    star = "" if numbering_on(getattr(node, "data", None)) else "*"
    # chapter, section, subsection — one level deeper in a fragment
    sectioning = (("subsection", "subsubsection", "paragraph") if fragment
                  else ("section", "subsection", "subsubsection"))
    for chapter in node.chapters:
        lines.append("")
        chapter_title = getattr(chapter, "title", "") or ""
        # A COMPLETE document's chapters are its sections; a FRAGMENT's are
        # subsections, because the title above them is somebody else's section.
        # Measured on the compiled PDF: as subsections under a `\section*` title,
        # the chapters came out numbered "0.1 … 0.4" — a numbering that says the
        # document is a piece of another one, which for the default file is no
        # longer true.
        level = sectioning[0]
        lines.append(f"\\{level}{star}{{{latex_escape(chapter_title)}}}")
        anchor = getattr(chapter, "anchor", None)
        if anchor:
            # The lane a chapter narrates is structural information a reader of
            # the PDF cannot otherwise recover; as a label it also makes the
            # chapter referenceable.
            lines.append(f"\\label{{{_label('sec', anchor)}}}")
        for block in getattr(chapter, "blocks", []):
            block_type = getattr(block, "block_type", "")
            if block_type == "heading":
                # MICRO-SEG22 · a section's or a subsection's title; its
                # mentions are names, as in a paragraph
                text = getattr(block, "text", "") or ""
                if not text.strip():
                    continue
                text, mentions = substitute_mentions(text, name_of)
                body = render_mention_tokens(latex_escape(text), mentions,
                                             _latex_mention)
                command = sectioning[2 if int(getattr(block, "level", 1)
                                              or 1) >= 2 else 1]
                lines.append("")
                lines.append(f"\\{command}{star}{{{body}}}")
                continue
            if block_type == "prose":
                text = getattr(block, "text", "") or ""
                unvalidated = is_unvalidated(block)
                if unvalidated and not include_unvalidated:
                    continue            # listed in `excluded`
                if not text.strip():
                    continue
                # `[[id]]` mentions: resolved before the markdown pass, written
                # after it, so a name is escaped once and emphasised once.
                text, mentions = substitute_mentions(text, name_of)
                body = render_mention_tokens(_markdown_to_latex(text), mentions,
                                             _latex_mention)
                if unvalidated:
                    # Said in the text, not only in a comment: an unvalidated
                    # machine draft that looks identical to validated prose on
                    # paper would be the one thing this whole design refuses.
                    # The mark is the character itself, as in every other
                    # format; the preamble declares it for pdfLaTeX.
                    body = ("\\textit{" + UNVALIDATED_NOTICE + "} " + body)
                lines.append("")
                lines.append(body)
                continue

            ref = getattr(block, "ref", None)
            target = lookup.get(ref) if ref else None
            view_type = getattr(block, "view_type", "") or ""
            lines.append("")
            if target is None:
                lines.append(_unresolved(str(ref)))
            elif view_type in CITED_VIEW_TYPES:
                key = cite(target)
                name = getattr(target, "name", "") or ref
                lines.append(f"\\noindent {latex_escape(name)}~\\cite{{{key}}}.")
                # MICRO-NARRATIVE-MODULI p.19 · a document SHOWS the thing: the
                # picture the client handed (its image, the still of its
                # models) goes under its citation, as a figure
                fkey = f"{view_type}:{getattr(target, 'node_id', '')}"
                if (figures or {}).get(fkey):
                    lines.append("")
                    lines.append(_figure(target, view_type, "", figure_file(
                        view_type, getattr(target, "node_id", ""), figure_suffix)))
            else:
                options = getattr(block, "options", None) or {}
                fig = figure_of(block)
                variant = figure_variant(block)
                extra = ""
                if view_type == "map":
                    data = _node_data(target)
                    epsg = data.get("epsg")
                    if epsg:
                        extra = f"EPSG:{epsg}"
                elif options.get("caption") and not fig:
                    extra = str(options["caption"])
                node_id = getattr(target, "node_id", "")
                # MICRO-SEG24 · a figure of an epoch or an activity is filed
                # under its kind too (`scene3d:EP1#plan`), as the bake files it
                from ..narrative.bake import figure_key, supplied_figure
                file_ref = node_id
                if variant and (figures or {}).get(
                        figure_key(view_type or "embed", node_id, variant)):
                    file_ref = f"{node_id}#{variant}"
                found = supplied_figure(figures, view_type or "embed", node_id,
                                        variant)
                path = (figure_file(view_type or "embed", file_ref,
                                    figure_suffix) if found else None)
                lines.append(_figure(
                    target, view_type or "embed", extra, path,
                    caption_full=str(options.get("caption") or "") if fig else "",
                    label=_figure_label(str(fig.get("label")))
                    if fig and fig.get("label") else ""))

    if not fragment and cited_order:
        # THE BIBLIOGRAPHY TRAVELS WITH THE FILE. `\\cite` without one prints
        # "[?]" — measured on the first compiled PDF — and the `.bib` this
        # function also returns is a SECOND file the caller may never write next
        # to the first. So the complete document carries a `thebibliography` with
        # the same entries: one file in, one PDF out, the sources visible.
        # (`bib` is unchanged for whoever does want BibTeX.)
        lines.append("")
        widest = max((len(k) for k in cited_order), default=1)
        lines.append(f"\\begin{{thebibliography}}{{{'9' * min(widest, 3)}}}")
        for key in cited_order:
            lines.append(f"\\bibitem{{{key}}} {_bibitem_text(bib_entries[key])}")
        lines.append("\\end{thebibliography}")
    if not fragment:
        lines.append("")
        lines.append("\\end{document}")
    tex = "\n".join(lines).rstrip() + "\n"
    bib_header = ("% EM Narrative bibliography — generated by "
                  "s3dgraphy.exporter.latex_exporter\n"
                  "% keys are derived from EM node ids and are stable across "
                  "re-exports\n")
    bib = bib_header + "\n".join(bib_entries[k] for k in cited_order)
    if cited_order:
        bib += "\n"
    return {"tex": tex, "bib": bib, "excluded": excluded}
