# Newspaper Typesetter

Composes a one-page newspaper from an edition file. Typst sets the type: paragraph-wide line breaking, US English hyphenation, kerning, ligatures, embedded fonts. Python checks the editorial frames, places each one, and exports a searchable PDF, an exact-size grayscale PNG, and an audit. It never shrinks body text or truncates copy to make a frame fit; a frame that cannot hold its content is an error and nothing is exported.

![The Civic Record, a fictional demonstration front page](examples/civic-record/proof.png)

## Run

Python 3.11 or newer. Fonts are bundled and the Typst compiler comes with the Python package, so nothing else is installed.

```sh
python -m venv .venv
. .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
typeset examples/civic-record/edition.json
typeset examples/knoxville/edition.json
python -m unittest discover -s tests
```

Output lands in `build/` as `<name>.pdf`, `<name>.png`, and `<name>.audit.json`, named after the edition's folder; `--output-dir` and `--stem` change where and what.

## Write an edition

Copy an example folder, assets included, and edit its `edition.json`. Positions and sizes are PDF points from the page's upper left. A story has a kicker, headline, deck, and justified body in one to eight columns; a text element is a single set line; an image fills its frame; a rule is a filled rectangle. Headline arrays are intentional line breaks. All content is plain text; nothing in the JSON is evaluated as Typst markup. [docs/edition-format.md](docs/edition-format.md) lists every field.

The layout is an editorial decision. The engine does not pick a lead or pack rectangles. When copy overflows, shorten it or change the frame.

The two examples are invented. The Civic Record is a neutral local front page at 720 × 1080 points. Knoxville is a fictional 2031 birthday edition for a 1440 × 2560 pixel portrait display, with its own [editorial voice](examples/knoxville/STYLE.md); its masthead is third-party branding, see NOTICE.

## What the audit checks

Overlapping frames, frames off the page, copy that overflows its columns, headline lines wider than their frame, malformed page ratios, assets outside the edition folder, glyphs clipped at a frame edge, and consecutive hyphenated line endings. Columns are balanced by searching the column height while Typst composes the paragraphs, so type size never changes. The audit is not a judgement of the typography: read every page at full size and at the native raster for rivers, bad breaks, hyphens at column turns, and headline hierarchy. Dependencies and fonts are pinned because exact line breaks depend on them.

Version 0.2 supports one-page English editions with fixed frames. No inline markup, cross-page jumps, or text wrapping around images.

## For agents

`SKILL.md` at the root is an Agent Skills description of the workflow: when to use the engine, how to compose, and what to inspect before delivering.
