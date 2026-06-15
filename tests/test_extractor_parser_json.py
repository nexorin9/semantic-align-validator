"""Tests for JSON parser."""
import json
import tempfile
from pathlib import Path

import pytest

from src.extractor.parser_json import extract_test_items, parse_ai_report_json


class TestParseAIReportJson:
    def test_valid_json_extracts_items(self):
        data = {
            "conclusions": ["血糖偏高", "肝功能异常"],
            "test_items_referenced": [
                {"name": "GLU", "ner_confidence": 1.0},
                {"name": "ALT", "ner_confidence": 0.9},
            ],
        }
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            path = f.name

        items = extract_test_items(path)
        assert len(items) == 2
        assert items[0].name == "GLU"
        assert items[1].name == "ALT"

    def test_string_items(self):
        data = {"test_items_referenced": ["GLU", "HbA1c", "ALT"]}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            path = f.name

        items = extract_test_items(path)
        assert len(items) == 3
        assert items[0].name == "GLU"

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            parse_ai_report_json("/nonexistent/path.json")

    def test_empty_test_items_raises(self):
        data = {"test_items_referenced": []}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(data, f)
            path = f.name

        with pytest.raises(ValueError, match="No test items"):
            extract_test_items(path)

    def test_invalid_root_type(self):
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump([1, 2, 3], f)
            path = f.name

        with pytest.raises(ValueError, match="root must be"):
            parse_ai_report_json(path)
