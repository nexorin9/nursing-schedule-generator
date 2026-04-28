"""Tests for config_init command."""

import pytest
from click.testing import CliRunner
from cli.commands.config_init import config_init, generate_default_config, CONFIG_TEMPLATES


class TestConfigInit:
    """Test config-init command."""

    def test_config_init_8h_shift(self):
        """Test generating 8h-shift configuration."""
        runner = CliRunner()
        result = runner.invoke(config_init, ["--type", "8h-shift"])
        assert result.exit_code == 0
        assert "shifts:" in result.output
        assert "day" in result.output
        assert "evening" in result.output
        assert "night" in result.output

    def test_config_init_12h_shift(self):
        """Test generating 12h-shift configuration."""
        runner = CliRunner()
        result = runner.invoke(config_init, ["--type", "12h-shift"])
        assert result.exit_code == 0
        assert "shifts:" in result.output
        assert "day" in result.output
        assert "night" in result.output
        assert "07:00" in result.output
        assert "19:00" in result.output

    def test_config_init_output_to_file(self, tmp_path):
        """Test writing config to file."""
        runner = CliRunner()
        output_file = tmp_path / "config.yaml"
        result = runner.invoke(config_init, ["--type", "8h-shift", "--output", str(output_file)])
        assert result.exit_code == 0
        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "shifts:" in content

    def test_config_init_invalid_type(self):
        """Test invalid shift type."""
        runner = CliRunner()
        result = runner.invoke(config_init, ["--type", "invalid-type"])
        assert result.exit_code != 0
        assert "Unsupported" in result.output or "Error" in result.output

    def test_generate_default_config_8h(self):
        """Test generate_default_config function for 8h-shift."""
        config = generate_default_config("8h-shift")
        assert config["name"] == "8小时三班倒配置"
        assert len(config["shifts"]) == 3
        assert config["workload_balance"]["max_tasks_per_shift"] == 8

    def test_generate_default_config_12h(self):
        """Test generate_default_config function for 12h-shift."""
        config = generate_default_config("12h-shift")
        assert config["name"] == "12小时两班倒配置"
        assert len(config["shifts"]) == 2
        assert config["workload_balance"]["max_tasks_per_shift"] == 12

    def test_generate_default_config_invalid(self):
        """Test generate_default_config with invalid type."""
        with pytest.raises(ValueError) as exc_info:
            generate_default_config("invalid-type")
        assert "Unsupported shift type" in str(exc_info.value)

    def test_config_templates_keys(self):
        """Test that CONFIG_TEMPLATES has expected keys."""
        assert "8h-shift" in CONFIG_TEMPLATES
        assert "12h-shift" in CONFIG_TEMPLATES

    def test_config_has_required_fields(self):
        """Test that generated configs have required fields."""
        for shift_type, config in CONFIG_TEMPLATES.items():
            assert "name" in config
            assert "shifts" in config
            assert "order_types" in config
            assert "mutual_exclusion_groups" in config
            assert "workload_balance" in config
            assert "handover_points" in config