"""Compose a one-page newspaper from an edition file.

Typst sets every piece of type (line breaking, hyphenation, shaping, embedded fonts). This module checks the
editorial frames, asks Typst for each frame's content as a small PDF, places those PDFs on one page with pypdf,
and rasterizes the proof with PDFium. It never shrinks type or truncates copy to make a frame fit: when the
declared layout cannot hold its content it raises LayoutError and exports nothing.
"""
import argparse
import io
import json
import math
import re
from pathlib import Path

import pypdfium2 as pdfium
import typst
from PIL import Image
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import DecodedStreamObject, NameObject

FONTS = Path(__file__).parent / "fonts"
THEME = {"body": "Source Serif 4", "display": "Source Serif 4 Display", "sans": "Source Sans 3"}
WEIGHTS = ("regular", "semibold", "bold")

# Every optional field with its default, filled in by validate() so the renderers read elements without fallbacks.
DEFAULTS = {
    "story": dict(kicker="", headline=[], deck="", dateline="", columns=1, gutter=14, body_size=10.3,
                  headline_size=26, headline_weight="bold", deck_size=12.1, leading=3.8, paragraph_gap=3,
                  indent=10, header_gap=4),
    "text": dict(font="body", size=10, weight="regular", style="normal", align="left", leading=1),
    "image": dict(fit="cover"),
    "rule": dict(height=0.5),
}
SIZES = ("size", "body_size", "headline_size", "deck_size")
SPACINGS = ("leading", "paragraph_gap", "indent", "header_gap", "gutter")


class LayoutError(ValueError):
    """The declared layout cannot hold its content; nothing is exported."""


def quoted(value):
    # A JSON string literal is a valid Typst string literal, so article text is never evaluated as markup.
    return json.dumps(value, ensure_ascii=False)


def finite(value, name, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise LayoutError(f"{name}: expected a finite number")
    if positive and value <= 0:
        raise LayoutError(f"{name}: must be positive")
    return float(value)


def validate(edition):
    """Check the edition against the format and fill in defaults in place. Returns review warnings."""
    if edition.get("schema_version") != 1:
        raise LayoutError("schema_version must be 1")
    theme = edition.get("theme", {})
    if set(theme) - set(THEME):
        raise LayoutError("Unknown theme role")
    if set(theme.values()) - set(THEME.values()):
        raise LayoutError("Theme refers to an unbundled font family")
    edition["theme"] = {**THEME, **theme}

    page = edition["page"]
    width = finite(page["width_pt"], "page.width_pt", True)
    height = finite(page["height_pt"], "page.height_pt", True)
    page.setdefault("pixel_width", round(width * 2))
    page.setdefault("pixel_height", round(height * 2))
    pixels = (page["pixel_width"], page["pixel_height"])
    if any(isinstance(p, bool) or not isinstance(p, int) or p <= 0 for p in pixels):
        raise LayoutError("Pixel dimensions must be positive integers")
    if abs(pixels[0] / pixels[1] - width / height) > 1e-6:
        raise LayoutError("Pixel dimensions must have the same aspect ratio as the PDF")

    ids = set()
    frames = []
    warnings = []
    for e in edition["elements"]:
        eid = e.get("id")
        if not isinstance(eid, str) or not eid or eid in ids:
            raise LayoutError(f"Duplicate or empty element id: {eid}")
        ids.add(eid)
        if e.get("type") not in DEFAULTS:
            raise LayoutError(f"{eid}: unknown element type")
        for key, value in DEFAULTS[e["type"]].items():
            e.setdefault(key, value)

        x = finite(e["x"], f"{eid}.x")
        y = finite(e["y"], f"{eid}.y")
        w = finite(e["width"], f"{eid}.width", True)
        h = finite(e["height"], f"{eid}.height", True)
        if x < 0 or y < 0 or x + w > width + .01 or y + h > height + .01:
            raise LayoutError(f"{eid}: frame is outside the page")
        for key in SIZES + SPACINGS:
            if key in e:
                finite(e[key], f"{eid}.{key}", positive=key in SIZES)
                if e[key] < 0:
                    raise LayoutError(f"{eid}: {key} must not be negative")
        for key in ("weight", "headline_weight"):
            if key in e and e[key] not in WEIGHTS:
                raise LayoutError(f"{eid}: unsupported font weight")

        if e["type"] == "text":
            if e["font"] not in THEME:
                raise LayoutError(f"{eid}: unknown font role {e['font']}")
            if e["style"] not in ("normal", "italic"):
                raise LayoutError(f"{eid}: unsupported font style")
            if e["align"] not in ("left", "center", "right"):
                raise LayoutError(f"{eid}: invalid alignment")
        if e["type"] == "image" and e["fit"] not in ("cover", "contain", "stretch"):
            raise LayoutError(f"{eid}: invalid image fit")
        if e["type"] == "story":
            n = e["columns"]
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 8:
                raise LayoutError(f"{eid}: columns must be an integer from 1 to 8")
            if (w - (n - 1) * e["gutter"]) / n < 40:
                raise LayoutError(f"{eid}: columns are too narrow")
            if not e["paragraphs"] or any(not isinstance(p, str) for p in e["paragraphs"]):
                raise LayoutError(f"{eid}: paragraphs must be a nonempty string array")
            if isinstance(e["headline"], str):
                e["headline"] = [e["headline"]]
            if e["body_size"] < 8:
                warnings.append(f"{eid}: body type below 8pt requires review")
        if e["type"] != "rule":
            frames.append((eid, x, y, x + w, y + h))

    # Frames are editorial ownership boundaries. A rule is decoration and may cross them.
    for i, a in enumerate(frames):
        for b in frames[i + 1:]:
            if min(a[3], b[3]) - max(a[1], b[1]) > .1 and min(a[4], b[4]) - max(a[2], b[2]) > .1:
                raise LayoutError(f"Overlapping frames: {a[0]} and {b[0]}")
    return warnings


def preamble(width, height, theme):
    """Page and text defaults shared by every piece. A None height lets the piece grow and be measured."""
    page_height = "auto" if height is None else f"{height}pt"
    return (
        f"#set page(width: {width}pt, height: {page_height}, margin: 3pt)\n"
        f'#set text(font: {quoted(theme["body"])}, size: 10.3pt, lang: "en", region: "US", kerning: true, '
        'ligatures: true, hyphenate: true, top-edge: "cap-height", bottom-edge: "baseline", '
        "costs: (hyphenation: 100%, runt: 180%, widow: 200%, orphan: 200%))\n"
        '#set par(justify: true, linebreaks: "optimized", leading: 3.8pt, spacing: 3pt)\n'
    )


def compile_pdf(source, root):
    try:
        return typst.compile(source.encode(), root=str(root), font_paths=[str(FONTS)],
                             ignore_system_fonts=True, timestamp=0)
    except RuntimeError as exc:
        # Typst reports a headline that panics its own width check here, among real compile errors.
        raise LayoutError(f"Typst: {exc}") from exc


def dimensions(data):
    """(page count, first page width, first page height) of a PDF."""
    reader = PdfReader(io.BytesIO(data))
    first = reader.pages[0].mediabox
    return len(reader.pages), float(first.width), float(first.height)


def audit_pdf(data, label):
    """Check actual glyph bounds against the piece's pages; the nominal frame is not enough."""
    warnings = []
    with pdfium.PdfDocument(data) as doc:
        for i in range(len(doc)):
            page = doc[i]
            width, height = page.get_size()
            text_page = page.get_textpage()
            for j in range(text_page.count_chars()):
                if not text_page.get_text_range(j, 1).strip():
                    continue
                left, bottom, right, top = text_page.get_charbox(j)
                # Optical punctuation and font overshoot may poke out a little; a clipped word may not.
                if left < -2 or bottom < -2 or right > width + 2 or top > height + 2:
                    raise LayoutError(f"{label}: glyph outside column bounds on column {i + 1}")
            lines = [line.strip() for line in text_page.get_text_range().splitlines() if line.strip()]
            if any(a.endswith("-") and b.endswith("-") for a, b in zip(lines, lines[1:])):
                warnings.append(f"{label}: consecutive hyphens; inspect the proof")
            text_page.close()
            page.close()
    return warnings


def header_source(e, theme):
    chunks = []
    if e["kicker"]:
        chunks.append(f'#text(font: {quoted(theme["sans"])}, size: 7.3pt, weight: "bold", hyphenate: false, '
                      f'{quoted(e["kicker"])})\n#parbreak()\n#v(3pt)')
    if e["headline"]:
        # Each array entry is one intentional line; a line wider than the frame panics instead of wrapping.
        lines = " #linebreak() ".join(
            f"#context {{ let line = text({quoted(line)}); "
            f'if measure(line).width > {e["width"] - 6}pt {{ panic("Headline line exceeds its frame") }}; box(line) }}'
            for line in e["headline"])
        chunks.append(
            "#block(width: 100%)[\n"
            f'#set text(font: {quoted(theme["display"])}, size: {e["headline_size"]}pt, '
            f'weight: {quoted(e["headline_weight"])}, hyphenate: false)\n'
            f'#set par(justify: false, leading: {e["headline_size"] * .28}pt, spacing: 0pt)\n'
            f"{lines}\n]\n#v(5pt)")
    if e["deck"]:
        chunks.append(
            "#block(width: 100%)[\n"
            f'#set text(size: {e["deck_size"]}pt, style: "italic", hyphenate: false)\n'
            "#set par(justify: false, leading: 2pt)\n"
            f'#text({quoted(e["deck"])})\n]\n#v(5pt)')
    return "\n".join(chunks)


def body_source(e):
    chunks = [f'#set text(size: {e["body_size"]}pt)',
              f'#set par(leading: {e["leading"]}pt, spacing: {e["paragraph_gap"]}pt)']
    for i, paragraph in enumerate(e["paragraphs"]):
        # The dateline is the only structured inline element; everything else is plain text.
        dateline = f'#strong({quoted(e["dateline"])}) #text(" — ") ' if i == 0 and e["dateline"] else ""
        indent = 0 if i == 0 else e["indent"]
        chunks.append(f"#par(first-line-indent: (amount: {indent}pt, all: true))[{dateline}#text({quoted(paragraph)})]")
    return "\n#parbreak()\n".join(chunks)


# A renderer returns the pieces to place, each (pdf, page index, dx, dy) relative to the frame, and an audit entry.
def render_story(e, theme, root):
    n = e["columns"]
    pieces = []
    header_height = 0
    head = header_source(e, theme)
    if head:
        header = compile_pdf(preamble(e["width"], None, theme) + head, root)
        pages, _, header_height = dimensions(header)
        if pages != 1:
            raise LayoutError(f'{e["id"]}: header spans multiple pages')
        audit_pdf(header, f'{e["id"]} headline')
        pieces.append((header, 0, 0, 0))
    gap = e["header_gap"] if head else 0
    available = e["height"] - header_height - gap
    if available < e["body_size"] * 2:
        raise LayoutError(f'{e["id"]}: headline leaves no room for body copy')

    column = (e["width"] - e["gutter"] * (n - 1)) / n
    body = body_source(e)

    def at(height):
        return compile_pdf(preamble(column, height, theme) + body, root)

    high = available
    pdf = at(high)
    if dimensions(pdf)[0] > n:
        raise LayoutError(f'{e["id"]}: copy overflows {n} columns at {e["body_size"]}pt; shorten copy or enlarge its frame')
    # Balance by searching the column height only; Typst still breaks every line.
    low = min(high, e["body_size"] * 2)
    for _ in range(12):
        middle = (low + high) / 2
        candidate = at(middle)
        if dimensions(candidate)[0] <= n:
            high, pdf = middle, candidate
        else:
            low = middle
    actual = min(available, high + .25)
    pdf = at(actual)
    count = dimensions(pdf)[0]
    if count > n:
        raise LayoutError(f'{e["id"]}: column balancing failed')
    warnings = audit_pdf(pdf, e["id"])
    pieces.extend((pdf, i, i * (column + e["gutter"]), header_height + gap) for i in range(count))
    return pieces, dict(id=e["id"], kind="story", frame_height=e["height"], header_height=round(header_height, 2),
                        body_height=round(actual, 2), used_height=round(header_height + gap + actual, 2),
                        columns=count, body_size=e["body_size"], warnings=warnings)


def render_single(e, source, root):
    """A one-page piece that must fit its frame exactly."""
    data = compile_pdf(source, root)
    count, _, used = dimensions(data)
    if count != 1 or used > e["height"] + .25:
        raise LayoutError(f'{e["id"]}: content needs {used:.2f}pt but frame is {e["height"]:.2f}pt')
    audit_pdf(data, e["id"])
    return [(data, 0, 0, 0)], dict(id=e["id"], kind=e["type"], used_height=round(used, 2), frame_height=e["height"])


def render_text(e, theme, root):
    source = (
        preamble(e["width"], None, theme)
        + f'#set page(margin: (top: {max(3, e["size"] * .15)}pt, bottom: {max(3, e["size"] * .3)}pt, x: 3pt))\n'
        f'#set text(font: {quoted(theme[e["font"]])}, size: {e["size"]}pt, weight: {quoted(e["weight"])}, '
        f'style: {quoted(e["style"])}, hyphenate: false)\n'
        f'#set par(justify: false, leading: {e["leading"]}pt)\n'
        f'#align({e["align"]})[#text({quoted(e["text"])})]')
    return render_single(e, source, root)


def render_image(e, theme, root):
    path = (root / e["file"]).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise LayoutError(f'{e["id"]}: image must exist inside the edition directory')
    source = (preamble(e["width"], e["height"], theme) + "#set page(margin: 0pt)\n"
              f'#image({quoted(path.relative_to(root.resolve()).as_posix())}, width: 100%, height: 100%, fit: {quoted(e["fit"])})')
    return render_single(e, source, root)


def render_rule(e, theme, root):
    # Typst will not lay out a page thinner than about 3pt, so a rule is a filled rectangle written directly.
    writer = PdfWriter()
    page = writer.add_blank_page(e["width"], e["height"])
    stream = DecodedStreamObject()
    stream.set_data(f'q 0 g 0 0 {e["width"]} {e["height"]} re f Q'.encode())
    page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = io.BytesIO()
    writer.write(buffer)
    return [(buffer.getvalue(), 0, 0, 0)], dict(id=e["id"], kind="rule", used_height=e["height"], frame_height=e["height"])


RENDER = {"story": render_story, "text": render_text, "image": render_image, "rule": render_rule}


def build(edition_path, output_dir, stem=None):
    """Render an edition to <stem>.pdf, <stem>.png and <stem>.audit.json in output_dir. Returns the audit."""
    edition_path = Path(edition_path).resolve()
    if not edition_path.is_file():
        raise LayoutError("Edition file does not exist")
    # An edition lives in its own folder as edition.json, so the folder names the output.
    stem = stem or (edition_path.parent.name if edition_path.stem == "edition" else edition_path.stem)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", stem):
        raise LayoutError("Output stem contains unsafe characters")
    edition = json.loads(edition_path.read_text())
    warnings = validate(edition)
    theme = edition["theme"]
    root = edition_path.parent
    page = edition["page"]

    writer = PdfWriter()
    canvas = writer.add_blank_page(page["width_pt"], page["height_pt"])
    audit = []
    for e in edition["elements"]:
        pieces, info = RENDER[e["type"]](e, theme, root)
        for data, index, dx, dy in pieces:
            part = PdfReader(io.BytesIO(data)).pages[index]
            y = page["height_pt"] - e["y"] - dy - float(part.mediabox.height)
            canvas.merge_transformed_page(part, Transformation().translate(e["x"] + dx, y), over=True, expand=False)
        audit.append(info)
        warnings.extend(info.get("warnings", []))

    # Nothing is written until every frame has fit.
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    pdf, png, report = (out / f"{stem}{ext}" for ext in (".pdf", ".png", ".audit.json"))
    writer.add_metadata({"/Title": edition.get("title", stem), "/Creator": f"newspaper-typesetter / Typst {typst.__version__}"})
    with pdf.open("wb") as f:
        writer.write(f)
    target = (page["pixel_width"], page["pixel_height"])
    with pdfium.PdfDocument(pdf) as doc:
        image = doc[0].render(scale=target[0] / page["width_pt"]).to_pil().convert("L")
    if image.size != target:
        # PDFium rounds a fractional point dimension; anything beyond a pixel is a real mistake.
        if max(abs(a - b) for a, b in zip(image.size, target)) > 1:
            raise LayoutError("Unexpected raster size")
        image = image.resize(target, Image.Resampling.LANCZOS)
    image.save(png)
    result = {"engine": f"Typst {typst.__version__}", "pdf": str(pdf), "png": str(png), "pages": 1,
              "pixels": list(target), "elements": audit, "warnings": sorted(set(warnings)),
              "visual_review_required": True}
    report.write_text(json.dumps(result, indent=2) + "\n")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Render a checked newspaper PDF and grayscale PNG with Typst.")
    parser.add_argument("edition", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("build"))
    parser.add_argument("--stem", help="output file name without extension; defaults to the edition's folder name")
    args = parser.parse_args(argv)
    try:
        result = build(args.edition, args.output_dir, args.stem)
    except LayoutError as exc:
        parser.exit(2, f"Layout error: {exc}\n")
    except KeyError as exc:
        parser.exit(2, f"Layout error: missing field {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
