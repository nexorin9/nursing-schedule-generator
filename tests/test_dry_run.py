"""Tests for --dry-run mode of generate command."""

from click.testing import CliRunner

from cli.main import cli


class TestDryRun:
    """Test the --dry-run option for generate command."""

    def setup_method(self):
        """Set up test fixtures."""
        self.runner = CliRunner()

    def test_dry_run_help(self):
        """Test --dry-run appears in help."""
        result = self.runner.invoke(cli, ["generate", "--help"])
        assert result.exit_code == 0
        assert "--dry-run" in result.output

    def test_dry_run_basic(self):
        """Test basic --dry-run execution."""
        result = self.runner.invoke(cli, ["generate", "--dry-run"])
        assert result.exit_code == 0
        assert "dry-run" in result.output
        assert "已加载示例数据" in result.output

    def test_dry_run_displays_schedule(self):
        """Test --dry-run displays schedule statistics."""
        result = self.runner.invoke(cli, ["generate", "--dry-run"])
        assert result.exit_code == 0
        assert "护士数" in result.output
        assert "患者数" in result.output
        assert "医嘱数" in result.output

    def test_dry_run_with_output(self):
        """Test --dry-run with output file."""
        import tempfile
        import os
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "schedule.json")
            result = self.runner.invoke(
                cli,
                ["generate", "--dry-run", "--output", output_path],
            )
            assert result.exit_code == 0
            assert os.path.exists(output_path)

    def test_dry_run_no_solver_called(self):
        """Test --dry-run does not call the solver."""
        result = self.runner.invoke(cli, ["generate", "--dry-run", "--verbose"])
        assert result.exit_code == 0
        # Should not show CSP model building or solving progress messages
        assert "CSP" not in result.output
        assert "约束图" not in result.output
