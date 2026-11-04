# Edition format, version 1

All geometry uses PDF points (72 per inch), measured from the upper-left corner. `x`, `y`, `width`, and `height` declare an element's ownership rectangle. Content rectangles must not overlap. Rules are permitted to cross their edges. The renderer is deliberately strict: copy edits and page geometry must agree before an export succeeds.

## Required structure

```json
{
  "schema_version": 1,
  "title": "The Civic Record",
  "page": {"width_pt":720,"height_pt":1080,"pixel_width":1440,"pixel_height":2160},
  "elements": []
}
```

`page` accepts only positive finite dimensions. Pixel dimensions must be integers with the same aspect ratio. PDF and grayscale PNG exports always have one page. Elements need unique nonempty `id` values and one of the four `type` values below.

## Story

```json
{
  "id":"transit", "type":"story",
  "x":24,"y":130,"width":499,"height":440,
  "kicker":"TRANSPORTATION",
  "headline":["Late buses move to routes","with rising passenger demand"],
  "headline_size":27, "headline_weight":"bold",
  "deck":"The new timetable takes effect Monday.", "deck_size":12,
  "dateline":"RIVERTON",
  "paragraphs":["First paragraph.","Second paragraph."],
  "columns":3,"gutter":14,"body_size":10,"leading":3.8,
  "paragraph_gap":3,"indent":10,"header_gap":4
}
```

- `paragraphs` is a nonempty array of plain strings. No Markdown, HTML, or Typst interpolation is evaluated.
- `dateline` is optional and appears in bold before the first paragraph. Do not repeat it in the paragraph.
- `headline` is optional for a lead whose display headline is elsewhere. An array declares exact lines; each line must fit. `headline_weight` may be `regular`, `semibold`, or `bold`.
- `columns` is an integer from 1 to 8. Internal column width is `(width - gutter*(columns-1))/columns`.
- `leading` means Typst's extra leading between text edges, **not baseline-to-baseline distance**. Around 3.5–4pt is a starting point for 9–10pt Source Serif, to be verified visually.
- The engine searches the column height needed to fit the copy in the declared number of columns. It never silently truncates the story or scales its body text.
- `body_size`, headline size, and copy length must be selected by the editor. A fit failure is a request to change the design or copy, not permission to make the type unreadable.

## Text

Fields: `text`, `size`, optional `font` (`body`, `display`, `sans`), `weight`, `style` (`normal`, `italic`), `align` (`left`, `center`, `right`), and `leading`. Geometry is required. Use for edition lines, captions, credits, large banner headlines, keys, and footers. Text is measured before placement; overflow fails.

## Image

Fields: `file` relative to the edition folder; optional `fit` (`cover`, `contain`, `stretch`). Geometry is required. Default `cover` preserves aspect ratio while cropping. Do not use `stretch` for photographs. Symlinks or paths resolving outside the edition folder are rejected. PNG, JPEG and SVG are accepted by Typst.

## Rule

Geometry only. Use a very small height for a horizontal rule, or a small width for a vertical rule. Rules are PDF vector rectangles and do not need the text engine.

## Theme and fonts

The bundled theme uses `Source Serif 4` for body/decks, `Source Serif 4 Display` for headlines, and `Source Sans 3` for furniture. `theme` can map `body`, `display`, and `sans` to one of those bundled families. Additional fonts require adding licensed font files and updating the available-family validation; never rely on silent system-font fallback.

## Outputs and limitations

`name.pdf`: selectable text, embedded fonts, one sheet.
`name.png`: exact requested dimensions, grayscale.
`name.audit.json`: engine version, actual block heights, warnings, and `visual_review_required: true`.

The engine measures frames and glyph bounds but does not make editorial judgments. It does not prove good typography, enforce a universal maximum word-space ratio, or promise zero consecutive hyphens. A warning-free file still needs visual review. Read the artifact at full page scale and at native raster scale.

Content is positioned explicitly. Changing column counts or page size requires an intentional layout revision; this is not a browser-style responsive design engine.
