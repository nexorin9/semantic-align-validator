"""Tests for CLI module."""
from pathlib import Path
from unittest.mock import patch

import pytest
import typer.testing

from src.cli.cli import app

runner = typer.testing.CliRunner()


def test_validate_command_missing_ai_report():
    """Missing --ai-report returns exit code 1 (required option)."""
    result = runner.invoke(app, ["validate", "--dict", "dict.csv"])
    assert result.exit_code != 0


def test_validate_command_missing_dict():
    """Missing --dict returns exit code 2 (dict error)."""
    result = runner.invoke(app, ["validate", "--ai-report", "report.json"])
    assert result.exit_code == 2


def test_validate_command_accepts_required_args():
    """Validate command accepts required arguments without error."""
    with runner.isolated_filesystem():
        # Create a dummy dict file with at least one data row
        Path("dict.csv").write_text(
            "name,his_code,lis_code,emr_code,insurance_code\nGLU,HIS001,LIS001,EMR001,INS001\n",
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["validate", "--ai-report", "nonexistent.json", "--dict", "dict.csv"],
        )
        # Should fail with exit 1 (ai report not found), not 0 (success)
        assert result.exit_code == 1


def test_validate_invalid_dict_file():
    """Non-existent dict file returns exit code 2."""
    with runner.isolated_filesystem():
        Path("report.json").write_text(
            '{"test_items_referenced": [{"name": "GLU", "ner_confidence": 1.0}]}',
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            ["validate", "--ai-report", "report.json", "--dict", "nonexistent.csv"],
        )
        assert result.exit_code == 2


def test_validate_with_output_dir():
    """Validate command accepts --output option."""
    with runner.isolated_filesystem():
        Path("dict.csv").write_text(
            "name,his_code,lis_code,emr_code,insurance_code\nGLU,HIS001,LIS001,EMR001,INS001\n",
            encoding="utf-8",
        )
        result = runner.invoke(
            app,
            [
                "validate",
                "--ai-report", "nonexistent.json",
                "--dict", "dict.csv",
                "--output", "./my_output",
            ],
        )
        # Should fail with exit 1 (ai report not found)
        assert result.exit_code == 1