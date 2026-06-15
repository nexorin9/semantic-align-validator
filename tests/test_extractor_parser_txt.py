"""Tests for TXT parser."""
import tempfile
from pathlib import Path

import pytest

from src.extractor.parser_txt import extract_from_txt


class TestExtractFromTxt:
    def test_extracts_lab_items(self):
        text = "根据检测结果：GLU 7.2 mmol/L（偏高），ALT 45 U/L，HbA1c 6.5%。"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write(text)
            path = f.name

        items = extract_from_txt(path)
        assert len(items) >= 3
        names = [i.name for i in items]
        assert "GLU" in names
        assert "ALT" in names
        assert "HbA1c" in names

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            extract_from_txt("/nonexistent/file.txt")

    def test_empty_file_raises(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write("")
            path = f.name

        with pytest.raises(ValueError, match="empty"):
            extract_from_txt(path)

    def test_no_matching_items_raises(self):
        text = "这是一段没有任何检验项目的描述性文字。"
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write(text)
            path = f.name

        with pytest.raises(ValueError, match="No lab test items"):
            extract_from_txt(path)
