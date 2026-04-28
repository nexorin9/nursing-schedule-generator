"""Tests for completions command."""

import pytest
from click.testing import CliRunner
from cli.commands.completions import completions, generate_bash_completion, generate_zsh_completion


class TestCompletions:
    """Test completions command."""

    def test_generate_bash_completion(self):
        """Test generating bash completion script."""
        script = generate_bash_completion()
        assert "#!/bin/bash" in script
        assert "_nursing_schedule_completion" in script
        assert "complete -F _nursing_schedule_completion" in script

    def test_generate_zsh_completion(self):
        """Test generating zsh completion script."""
        script = generate_zsh_completion()
        assert "#compdef nursing-schedule" in script
        assert "_nursing_schedule()" in script
        assert "generate:生成护理执行时间表" in script

    def test_completions_bash_to_stdout(self):
        """Test bash completions output to stdout."""
        runner = CliRunner()
        result = runner.invoke(completions, ["--shell", "bash"])
        assert result.exit_code == 0
        assert "#!/bin/bash" in result.output

    def test_completions_zsh_to_stdout(self):
        """Test zsh completions output to stdout."""
        runner = CliRunner()
        result = runner.invoke(completions, ["--shell", "zsh"])
        assert result.exit_code == 0
        assert "#compdef nursing-schedule" in result.output

    def test_completions_bash_to_file(self, tmp_path):
        """Test bash completions output to file."""
        runner = CliRunner()
        output_file = tmp_path / "completions.bash"
        result = runner.invoke(completions, ["--shell", "bash", "--output", str(output_file)])
        assert result.exit_code == 0
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "#!/bin/bash" in content

    def test_completions_zsh_to_file(self, tmp_path):
        """Test zsh completions output to file."""
        runner = CliRunner()
        output_file = tmp_path / "completions.zsh"
        result = runner.invoke(completions, ["--shell", "zsh", "--output", str(output_file)])
        assert result.exit_code == 0
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "#compdef nursing-schedule" in content

    def test_completions_requires_shell(self):
        """Test that completions requires --shell option."""
        runner = CliRunner()
        result = runner.invoke(completions, [])
        assert result.exit_code != 0
        assert "Missing option" in result.output or "Error" in result.output

    def test_completions_invalid_shell(self):
        """Test completions with invalid shell type."""
        runner = CliRunner()
        result = runner.invoke(completions, ["--shell", "invalid"])
        assert result.exit_code != 0

    def test_bash_completion_has_all_commands(self):
        """Test that bash completion includes all commands."""
        script = generate_bash_completion()
        commands = ["generate", "validate", "show-schedule", "export-csv",
                    "conflict-report", "schedule-inspector", "config-init", "completions"]
        for cmd in commands:
            assert cmd in script

    def test_zsh_completion_has_all_commands(self):
        """Test that zsh completion includes all commands."""
        script = generate_zsh_completion()
        commands = ["generate", "validate", "show-schedule", "export-csv",
                    "conflict-report", "schedule-inspector", "config-init", "completions"]
        for cmd in commands:
            assert cmd in script