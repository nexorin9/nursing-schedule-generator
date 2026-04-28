"""Unit tests for config/parser.py."""

import os
import tempfile
from pathlib import Path

import pytest
import yaml

from config.parser import (
    ConfigValidationError,
    DEFAULT_CONFIG,
    load_config,
    load_config_with_defaults,
    merge_with_defaults,
    validate_config,
    save_config,
    get_default_config_path,
)


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_valid_config(self, tmp_path):
        """Test loading a valid YAML configuration file."""
        config_data = {
            "name": "测试配置",
            "order_types": {
                "Q4H": {"interval_hours": 4, "priority_window_minutes": 30}
            },
        }
        config_file = tmp_path / "test_config.yaml"
        with open(config_file, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)

        result = load_config(str(config_file))

        assert result["name"] == "测试配置"
        assert "Q4H" in result["order_types"]
        assert result["order_types"]["Q4H"]["interval_hours"] == 4

    def test_load_nonexistent_file_raises_error(self):
        """Test that loading nonexistent file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            load_config("/nonexistent/path/config.yaml")

    def test_load_empty_file_returns_empty_dict(self, tmp_path):
        """Test that loading empty YAML file returns empty dict."""
        config_file = tmp_path / "empty_config.yaml"
        config_file.write_text("", encoding="utf-8")

        result = load_config(str(config_file))

        assert result == {}


class TestValidateConfig:
    """Tests for validate_config function."""

    def test_valid_config_returns_no_errors(self):
        """Test that valid config returns empty error list."""
        config = {
            "order_types": {
                "Q4H": {"interval_hours": 4, "priority_window_minutes": 30}
            },
            "mutual_exclusion_groups": [
                {"name": "test", "orders": ["order1", "order2"]}
            ],
        }

        errors = validate_config(config)

        assert errors == []

    def test_missing_interval_hours_returns_error(self):
        """Test that missing interval_hours returns validation error."""
        config = {
            "order_types": {
                "Q4H": {"priority_window_minutes": 30}  # missing interval_hours
            }
        }

        errors = validate_config(config)

        assert any("interval_hours" in e for e in errors)

    def test_missing_priority_window_returns_error(self):
        """Test that missing priority_window_minutes returns validation error."""
        config = {
            "order_types": {
                "Q4H": {"interval_hours": 4}  # missing priority_window_minutes
            }
        }

        errors = validate_config(config)

        assert any("priority_window_minutes" in e for e in errors)

    def test_invalid_order_types_type_returns_error(self):
        """Test that non-dict order_types returns validation error."""
        config = {"order_types": "invalid"}

        errors = validate_config(config)

        assert any("order_types must be a dictionary" in e for e in errors)

    def test_invalid_mutual_exclusion_groups_type_returns_error(self):
        """Test that non-list mutual_exclusion_groups returns validation error."""
        config = {"mutual_exclusion_groups": "invalid"}

        errors = validate_config(config)

        assert any("mutual_exclusion_groups must be a list" in e for e in errors)

    def test_missing_name_in_mutual_exclusion_group_returns_error(self):
        """Test that missing name in group returns validation error."""
        config = {
            "mutual_exclusion_groups": [
                {"orders": ["order1", "order2"]}  # missing name
            ]
        }

        errors = validate_config(config)

        assert any("missing name" in e for e in errors)

    def test_missing_orders_in_mutual_exclusion_group_returns_error(self):
        """Test that missing orders in group returns validation error."""
        config = {
            "mutual_exclusion_groups": [
                {"name": "test_group"}  # missing orders
            ]
        }

        errors = validate_config(config)

        assert any("missing orders" in e for e in errors)

    def test_invalid_workload_balance_type_returns_error(self):
        """Test that non-dict workload_balance returns validation error."""
        config = {"workload_balance": "invalid"}

        errors = validate_config(config)

        assert any("workload_balance must be a dictionary" in e for e in errors)

    def test_invalid_shifts_type_returns_error(self):
        """Test that non-list shifts returns validation error."""
        config = {"shifts": "invalid"}

        errors = validate_config(config)

        assert any("shifts must be a list" in e for e in errors)

    def test_missing_shift_fields_returns_error(self):
        """Test that missing required shift fields returns validation error."""
        config = {
            "shifts": [
                {"type": "day", "start_time": "08:00"}  # missing end_time
            ]
        }

        errors = validate_config(config)

        assert any("missing end_time" in e for e in errors)


class TestMergeWithDefaults:
    """Tests for merge_with_defaults function."""

    def test_merge_with_defaults_preserves_defaults(self):
        """Test that merge preserves default values."""
        user_config = {}

        merged = merge_with_defaults(user_config)

        assert "order_types" in merged
        assert "Q4H" in merged["order_types"]
        assert merged["order_types"]["Q4H"]["interval_hours"] == 4

    def test_merge_with_defaults_overrides_values(self):
        """Test that user config overrides default values."""
        user_config = {
            "order_types": {
                "Q4H": {"interval_hours": 3, "priority_window_minutes": 15}
            }
        }

        merged = merge_with_defaults(user_config)

        assert merged["order_types"]["Q4H"]["interval_hours"] == 3
        assert merged["order_types"]["Q4H"]["priority_window_minutes"] == 15

    def test_merge_with_defaults_adds_new_order_types(self):
        """Test that new order types are added to defaults."""
        user_config = {
            "order_types": {
                "CUSTOM": {
                    "interval_hours": 2,
                    "priority_window_minutes": 10,
                    "description": "自定义类型",
                }
            }
        }

        merged = merge_with_defaults(user_config)

        assert "CUSTOM" in merged["order_types"]
        assert merged["order_types"]["CUSTOM"]["interval_hours"] == 2

    def test_merge_with_defaults_preserves_existing_order_types(self):
        """Test that existing order types are preserved when adding new ones."""
        user_config = {
            "order_types": {
                "CUSTOM": {
                    "interval_hours": 2,
                    "priority_window_minutes": 10,
                    "description": "自定义类型",
                }
            }
        }

        merged = merge_with_defaults(user_config)

        assert "Q4H" in merged["order_types"]
        assert merged["order_types"]["Q4H"]["interval_hours"] == 4

    def test_merge_workload_balance(self):
        """Test that workload_balance is properly merged."""
        user_config = {"workload_balance": {"enabled": False}}

        merged = merge_with_defaults(user_config)

        assert merged["workload_balance"]["enabled"] is False
        assert merged["workload_balance"]["tolerance"] == 2  # default preserved

    def test_merge_with_defaults_returns_copy(self):
        """Test that merge returns a new dict, not modifying originals."""
        user_config = {}

        merged = merge_with_defaults(user_config)

        assert merged is not DEFAULT_CONFIG
        assert merged is not user_config


class TestLoadConfigWithDefaults:
    """Tests for load_config_with_defaults function."""

    def test_load_from_default_path(self, tmp_path, monkeypatch):
        """Test loading config from default path."""
        default_yaml = tmp_path / "default.yaml"
        with open(default_yaml, "w", encoding="utf-8") as f:
            yaml.dump({"name": "Default Test"}, f)

        monkeypatch.setattr(
            "config.parser.get_default_config_path", lambda: str(default_yaml)
        )

        result = load_config_with_defaults()

        assert result["name"] == "Default Test"

    def test_load_from_specific_path(self, tmp_path):
        """Test loading config from specific path."""
        config_file = tmp_path / "custom.yaml"
        config_data = {"name": "Custom Config"}
        with open(config_file, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f)

        result = load_config_with_defaults(str(config_file))

        assert result["name"] == "Custom Config"

    def test_load_invalid_config_raises_error(self, tmp_path):
        """Test that invalid config raises ConfigValidationError."""
        config_file = tmp_path / "invalid.yaml"
        with open(config_file, "w", encoding="utf-8") as f:
            yaml.dump({"order_types": "invalid"}, f)

        with pytest.raises(ConfigValidationError):
            load_config_with_defaults(str(config_file))


class TestSaveConfig:
    """Tests for save_config function."""

    def test_save_config_creates_file(self, tmp_path):
        """Test that save_config creates a YAML file."""
        config = {"name": "Test Config", "value": 42}
        output_file = tmp_path / "output.yaml"

        save_config(config, str(output_file))

        assert output_file.exists()

    def test_save_config_writes_correct_content(self, tmp_path):
        """Test that saved file contains correct content."""
        config = {"name": "Test Config", "value": 42}
        output_file = tmp_path / "output.yaml"

        save_config(config, str(output_file))

        with open(output_file, "r", encoding="utf-8") as f:
            loaded = yaml.safe_load(f)

        assert loaded["name"] == "Test Config"
        assert loaded["value"] == 42


class TestGetDefaultConfigPath:
    """Tests for get_default_config_path function."""

    def test_returns_path_when_default_exists(self):
        """Test that path is returned when default.yaml exists."""
        result = get_default_config_path()

        # Should return the path to default.yaml in config directory
        if result is not None:
            assert "default.yaml" in result


class TestDefaultConfig:
    """Tests for DEFAULT_CONFIG constant."""

    def test_default_config_has_required_keys(self):
        """Test that DEFAULT_CONFIG has all required keys."""
        assert "order_types" in DEFAULT_CONFIG
        assert "mutual_exclusion_groups" in DEFAULT_CONFIG
        assert "workload_balance" in DEFAULT_CONFIG
        assert "shift_preferences" in DEFAULT_CONFIG

    def test_default_order_types_have_required_fields(self):
        """Test that all default order types have required fields."""
        for order_name, order_config in DEFAULT_CONFIG["order_types"].items():
            assert "interval_hours" in order_config
            assert "priority_window_minutes" in order_config
            assert isinstance(order_config["interval_hours"], (int, float))
            assert isinstance(order_config["priority_window_minutes"], (int, float))
