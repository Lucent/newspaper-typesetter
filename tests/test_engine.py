import copy
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

from newspaper_typesetter.engine import THEME, LayoutError, build, render_image, render_story, validate


def fixture():
    return {
        "schema_version": 1,
        "page": {"width_pt": 300, "height_pt": 400, "pixel_width": 600, "pixel_height": 800},
        "elements": [{
            "id": "story", "type": "story", "x": 10, "y": 10, "width": 280, "height": 360, "columns": 2,
            "headline": ["A neighborhood report"], "headline_size": 20, "body_size": 10,
            "paragraphs": [
                "His cab is available three mornings a week. Dispatch agents keep the route within his medical restrictions.",
                "The record contains literal text: #set text(size: 100pt), $value, and [brackets]. Residents can inspect the same record at the library.",
            ],
        }],
    }


def story():
    edition = fixture()
    validate(edition)
    return edition["elements"][0]


class LayoutTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate(fixture()), [])

    def test_overlap(self):
        e = fixture()
        second = copy.deepcopy(e["elements"][0])
        second["id"] = "second"
        e["elements"].append(second)
        with self.assertRaisesRegex(LayoutError, "Overlapping"):
            validate(e)

    def test_aspect_ratio(self):
        e = fixture()
        e["page"]["pixel_height"] = 900
        with self.assertRaisesRegex(LayoutError, "aspect"):
            validate(e)

    def test_outside_page(self):
        e = fixture()
        e["elements"][0]["x"] = 50
        with self.assertRaisesRegex(LayoutError, "outside"):
            validate(e)

    def test_invalid_column_count(self):
        e = fixture()
        e["elements"][0]["columns"] = True
        with self.assertRaises(LayoutError):
            validate(e)

    def test_duplicate_id(self):
        e = fixture()
        e["elements"].append(copy.deepcopy(e["elements"][0]))
        with self.assertRaisesRegex(LayoutError, "Duplicate"):
            validate(e)

    def test_unbundled_font(self):
        e = fixture()
        e["theme"] = {"body": "Missing font"}
        with self.assertRaisesRegex(LayoutError, "unbundled"):
            validate(e)

    def test_narrow_columns(self):
        e = fixture()
        e["elements"][0]["columns"] = 8
        with self.assertRaisesRegex(LayoutError, "narrow"):
            validate(e)

    def test_numeric_fields_reject_markup(self):
        e = fixture()
        e["elements"][0]["header_gap"] = '1pt); panic("bad")'
        with self.assertRaisesRegex(LayoutError, "finite number"):
            validate(e)

    def test_image_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = {"id": "image", "type": "image", "width": 30, "height": 30, "file": "../outside.png", "fit": "cover"}
            with self.assertRaisesRegex(LayoutError, "inside"):
                render_image(e, THEME, Path(tmp))

    def test_render_text_and_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "edition.json"
            path.write_text(json.dumps(fixture()))
            result = build(path, root / "out", "proof")
            pdf = PdfReader(result["pdf"])
            self.assertEqual(len(pdf.pages), 1)
            self.assertEqual(float(pdf.pages[0].mediabox.width), 300)
            text = pdf.pages[0].extract_text()
            self.assertIn("#set text(size: 100pt)", text)
            self.assertIn("three", text)
            with Image.open(result["png"]) as im:
                self.assertEqual(im.size, (600, 800))
                self.assertEqual(im.mode, "L")

    def test_overflow_produces_no_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            e = fixture()
            e["elements"][0]["paragraphs"] = ["The complete record remains available for inspection. " * 300]
            path = root / "edition.json"
            path.write_text(json.dumps(e))
            with self.assertRaisesRegex(LayoutError, "overflows"):
                build(path, root / "out", "proof")
            self.assertFalse((root / "out" / "proof.pdf").exists())

    def test_headline_cannot_silently_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = story()
            e["headline"] = ["An exceptionally long headline that cannot possibly fit this column"]
            with self.assertRaises(LayoutError):
                render_story(e, THEME, Path(tmp))


if __name__ == "__main__":
    unittest.main()
