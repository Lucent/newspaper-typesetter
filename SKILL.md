---
name: typeset-newspaper
description: Typeset and revise dense newspaper front pages, broadsheets, fictional newspapers, and newspaper-style e-paper displays with the bundled Typst engine. Use for newspaper hierarchy, headline fitting, narrow justified columns, hyphenation, print PDF, and exact-size grayscale display exports.
---

# Typeset a newspaper

The engine in this repository does all line breaking, hyphenation, shaping, kerning, and PDF text. Never redraw type character by character or write another paragraph compositor.

## Start

1. Read `docs/edition-format.md` and the nearest example in `examples/`. The Civic Record is the neutral starting point; Knoxville is a project-specific fictional edition whose voice is in `examples/knoxville/STYLE.md` and applies only when the user asks for that setting.
2. Copy an edition and its assets into the task workspace. Leave the example intact.
3. Install once: `python -m pip install .` in this repository. Then `typeset path/to/edition.json --output-dir path/to/out --stem front-page`.

The edition's folder is its asset root; image paths cannot leave it. Article text is plain text. Do not put Typst source in the JSON.

## Compose

- Pick a lead and a secondary lead and give them distinct headline sizes and weights; supporting news gets lighter treatment.
- Fix the page ratio and raster size first. The Knoxville preset is 900 × 1600 points rendered at 1440 × 2560 pixels for a 31.2-inch portrait panel.
- Use narrow justified columns and vary story widths and depths. A grid is required; equal cards are not.
- Source Serif 4 and Source Sans 3 are bundled substitutes, never a claimed match for a real paper's proprietary face.
- Headlines report developments in sentence case with concrete actors; decks add facts. Capitals belong to kickers and edition furniture.
- A headline array is a set of intentional line breaks. The engine refuses a line wider than its frame rather than wrapping it: revise the break or the size.
- Choose body size on purpose. The engine will not shrink it to hide an overflow; cut copy, enlarge the frame, change the column count, or change the hierarchy.
- Keep images specific to their stories and keep their credits. Do not invent facts to fill space.

## Verify and deliver

The engine rejects overlapping or off-page frames, overflowing stories, malformed page ratios, missing or escaping assets, and clipped glyphs, and warns about consecutive hyphens. It writes a PDF, a grayscale PNG, and an audit JSON. Passing is necessary, not sufficient. Read the audit, then look at the whole page and at body-text crops at the real raster size for headline fit and hierarchy, deck duplication, rivers, heavy hyphenation, short last lines, hyphens at column turns, widows and orphans, collisions between neighbours, empty space, tight leading, weak endings, cropped images, and the exact pixel size. Fix real defects, rerender, inspect again. Keep the editorial content unless the user asked for edits, and state what still falls short.
