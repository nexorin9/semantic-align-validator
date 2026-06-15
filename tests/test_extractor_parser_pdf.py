"""Tests for PDF parser."""
import tempfile

import pytest


def _make_pdf(text: str) -> str:
    """Create a synthetic text-only PDF using reportlab (ASCII content)."""
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4

    fd, path = tempfile.mkstemp(suffix=".pdf")
    with open(fd, "wb") as f:
        c = canvas.Canvas(f, pagesize=A4)
        lines = text.split("\n")
        y = 750
        for line in lines:
            c.drawString(50, y, line)
            y -= 20
            if y < 50:
                c.showPage()
                y = 750
        c.save()
    return path


class TestExtractFromPdf:
    def test_extracts_lab_items_from_text_pdf(self):
        """ASCII lab values are correctly extracted from a synthetic PDF."""
        text = "GLU: 7.2 mmol/L (high)\nALT: 45 U/L\nHbA1c: 6.5%"
        path = _make_pdf(text)

        from src.extractor.parser_pdf import extract_from_pdf

        items = extract_from_pdf(path)
        names = [i.name for i in items]
        assert "GLU" in names
        assert "ALT" in names
        assert "HbA1c" in names

    def test_file_not_found_raises(self):
        from src.extractor.parser_pdf import extract_from_pdf

        with pytest.raises(FileNotFoundError):
            extract_from_pdf("/nonexistent/file.pdf")

    def test_empty_pdf_raises(self):
        """A blank PDF (no text extracted) raises ValueError."""
        from src.extractor.parser_pdf import extract_from_pdf

        fd, path = tempfile.mkstemp(suffix=".pdf")
        with open(fd, "wb") as f:
            from reportlab.pdfgen import canvas
            from reportlab.lib.pagesizes import A4

            c = canvas.Canvas(f, pagesize=A4)
            c.save()

        with pytest.raises(ValueError, match="No text content|No lab test items|has no pages"):
            extract_from_pdf(path)

    def test_no_matching_items_raises(self):
        """A PDF with no lab test names raises ValueError."""
        from src.extractor.parser_pdf import extract_from_pdf

        text = "This PDF contains no laboratory test references whatsoever."
        path = _make_pdf(text)

        with pytest.raises(ValueError, match="No lab test items"):
            extract_from_pdf(path)

    def test_graceful_error_on_corrupt_pdf(self):
        """A corrupt/invalid PDF raises RuntimeError with a helpful message."""
        from src.extractor.parser_pdf import extract_from_pdf

        fd, path = tempfile.mkstemp(suffix=".pdf")
        with open(fd, "wb") as f:
            f.write(b"%PDF-1.4\n%\x00\x01\x02\x03invalid pdf content")

        with pytest.raises(RuntimeError, match="Failed to extract text"):
            extract_from_pdf(path)

    def test_import_error_check_present_in_source(self):
        """Source code contains pdfplumber ImportError wrapping with helpful message."""
        import pathlib

        src = pathlib.Path("src/extractor/parser_pdf.py").read_text(encoding="utf-8")
        assert "ImportError" in src
        assert "pdfplumber" in src
        assert "pip install pdfplumber" in src