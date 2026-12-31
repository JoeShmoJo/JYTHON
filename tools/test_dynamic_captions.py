import tempfile
import unittest
from pathlib import Path
from docx import Document
from dynamic_captions import convert, element


class ConversionTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src = Path(folder.name) / "Report with spaces.docx"

    def test_copy(self):
        d = Document()
        r = d.add_paragraph().add_run()
        r._r.append(element("lastRenderedPageBreak"))
        r.add_text("Table 1: Reservoir")
        for i in range(1, 20):
            if i == 16:
                p = d.add_paragraph("FIGURE\u00a01")
                p.add_run("6 : Example").bold = True
            else:
                d.add_paragraph(f"Figure {i}: Example")
        for i in range(2, 7):
            d.add_paragraph(f"Table {i}: Data")
        for _ in range(9):
            d.add_paragraph("See Figure 16. Again Figure 16.")
        d.add_paragraph("See Figures 1, 2, and 3. Compare Figures 4–6.")
        d.add_table(1, 1).cell(0, 0).text = "Tables 1 and 2"
        d.save(self.src)
        raw = self.src.read_bytes()
        out, report = convert(self.src)
        self.assertEqual(raw, self.src.read_bytes())
        text = report.read_text(encoding="utf-8-sig")
        self.assertIn(
            "19 figures | 6 tables | 21 reference phrases | 25 explicit", text
        )
        self.assertIn("-> P1 | tbl_01 | Table 1: Reservoir", text)
        root = Document(out).element
        self.assertEqual(len(root.xpath(".//w:instrText")), 50)
        self.assertEqual(len(root.xpath(".//w:lastRenderedPageBreak")), 1)
        self.assertNotEqual(convert(self.src)[0], out)
        with self.assertRaises(ValueError):
            convert(out)

    def test_missing(self):
        d = Document()
        d.add_paragraph("Table 1: Storage")
        d.add_paragraph("See Table 2.")
        d.save(self.src)
        with self.assertRaisesRegex(ValueError, "missing Table 2"):
            convert(self.src)
        self.assertEqual(len(list(self.src.parent.glob("*.docx"))), 1)
        self.assertIn(
            "MISSING Table 2", next(self.src.parent.glob("*.txt")).read_text()
        )
