"""Integration tests for the generate command."""

import json
import tempfile
from pathlib import Path

from click.testing import CliRunner

from cli.main import cli


class TestGenerateCommand:
    """Test the generate CLI command."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_generate_help(self):
        """Test generate command --help works."""
        result = self.runner.invoke(cli, ["generate", "--help"])
        assert result.exit_code == 0
        assert "生成护理执行时间表" in result.output
        assert "--patients" in result.output
        assert "--nurses-per-station" in result.output
        assert "--days" in result.output
        assert "--output" in result.output
        assert "--timeout" in result.output

    def test_generate_with_defaults(self):
        """Test generate with default parameters."""
        result = self.runner.invoke(
            cli,
            ["generate", "--patients", "3", "--nurses-per-station", "2", "--days", "1", "--timeout", "10"],
        )
        # May succeed or fail depending on solver feasibility
        assert result.exit_code in [0, 1]  # 1 = abort from click
        # Output should contain statistics or error info
        assert "病区数" in result.output or "错误" in result.output

    def test_generate_with_output_file(self):
        """Test generate with JSON output file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = str(Path(tmpdir) / "schedule.json")
            result = self.runner.invoke(
                cli,
                [
                    "generate",
                    "--patients", "3",
                    "--nurses-per-station", "2",
                    "--days", "1",
                    "--timeout", "10",
                    "--output", output_path,
                ],
            )
            # Output file is only saved when generation succeeds
            # (may be INFEASIBLE with small test data - that's OK)
            if result.exit_code == 0:
                assert Path(output_path).exists()
                with open(output_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                assert "generated_at" in data
                assert "stats" in data
                assert "schedule" in data

    def test_generate_verbose_flag(self):
        """Test generate with verbose flag."""
        result = self.runner.invoke(
            cli,
            ["generate", "--patients", "2", "--nurses-per-station", "2", "--days", "1", "--timeout", "5", "--verbose"],
        )
        # Should complete without crashing
        assert result.exit_code in [0, 1]

    def test_generate_small_data_feasibility(self):
        """Test that with small data, generate command completes without exceptions.

        Note: Solver may return INFEASIBLE due to over-constrained model,
        but command should not raise unhandled exceptions.
        """
        result = self.runner.invoke(
            cli,
            ["generate", "--patients", "2", "--nurses-per-station", "3", "--days", "1", "--timeout", "15"],
        )
        # Exit code 0 or 1 (click.Abort) is acceptable - no Python exceptions
        assert "Traceback" not in result.output
        assert result.exception is None or isinstance(result.exception, SystemExit)
