"""YAML configuration parser for nursing schedule generator."""

import copy
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


class ConfigValidationError(Exception):
    """Raised when configuration validation fails."""

    pass


# Default configuration structure
DEFAULT_CONFIG = {
    "name": "默认配置",
    "order_types": {
        "Q4H": {"interval_hours": 4, "priority_window_minutes": 30, "description": "每4小时执行"},
        "Q6H": {"interval_hours": 6, "priority_window_minutes": 30, "description": "每6小时执行"},
        "Q8H": {"interval_hours": 8, "priority_window_minutes": 30, "description": "每8小时执行"},
        "Q12H": {"interval_hours": 12, "priority_window_minutes": 30, "description": "每12小时执行"},
        "BID": {"interval_hours": 12, "priority_window_minutes": 60, "description": "每日2次"},
        "TID": {"interval_hours": 8, "priority_window_minutes": 60, "description": "每日3次"},
        "QD": {"interval_hours": 24, "priority_window_minutes": 120, "description": "每日1次"},
    },
    "mutual_exclusion_groups": [
        {"name": "同类注射", "orders": ["胰岛素", "静脉输液"]},
        {"name": "同类口服", "orders": ["口服药A", "口服药B"]},
    ],
    "workload_balance": {
        "enabled": True,
        "tolerance": 2,  # Max difference in task count between nurses
    },
    "shift_preferences": {
        "enabled": False,
        "nurse_preferences": {},  # nurse_id -> preferred_shift_type
    },
}


def load_config(path: str) -> Dict[str, Any]:
    """Load configuration from YAML file.

    Args:
        path: Path to YAML configuration file.

    Returns:
        Dictionary containing configuration.

    Raises:
        FileNotFoundError: If config file doesn't exist.
        yaml.YAMLError: If YAML parsing fails.
    """
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    return config if config is not None else {}


def load_shift_config(path: str) -> Dict[str, Any]:
    """Load shift configuration from YAML file.

    Args:
        path: Path to shift configuration YAML file.

    Returns:
        Dictionary containing shift configuration.
    """
    return load_config(path)


def validate_config(config: Dict[str, Any]) -> List[str]:
    """Validate configuration structure and required fields.

    Args:
        config: Configuration dictionary to validate.

    Returns:
        List of validation error messages (empty if valid).
    """
    errors = []

    # Validate order_types
    if "order_types" in config:
        order_types = config["order_types"]
        if not isinstance(order_types, dict):
            errors.append("order_types must be a dictionary")
        else:
            for order_name, order_config in order_types.items():
                if not isinstance(order_config, dict):
                    errors.append(f"order_types.{order_name} must be a dictionary")
                    continue
                if "interval_hours" not in order_config:
                    errors.append(f"order_types.{order_name} missing interval_hours")
                if "priority_window_minutes" not in order_config:
                    errors.append(
                        f"order_types.{order_name} missing priority_window_minutes"
                    )

    # Validate mutual_exclusion_groups
    if "mutual_exclusion_groups" in config:
        groups = config["mutual_exclusion_groups"]
        if not isinstance(groups, list):
            errors.append("mutual_exclusion_groups must be a list")
        else:
            for i, group in enumerate(groups):
                if not isinstance(group, dict):
                    errors.append(f"mutual_exclusion_groups[{i}] must be a dictionary")
                    continue
                if "name" not in group:
                    errors.append(f"mutual_exclusion_groups[{i}] missing name")
                if "orders" not in group:
                    errors.append(f"mutual_exclusion_groups[{i}] missing orders")

    # Validate workload_balance
    if "workload_balance" in config:
        wb = config["workload_balance"]
        if not isinstance(wb, dict):
            errors.append("workload_balance must be a dictionary")
        else:
            if "enabled" in wb and not isinstance(wb["enabled"], bool):
                errors.append("workload_balance.enabled must be a boolean")
            if "tolerance" in wb and not isinstance(wb["tolerance"], (int, float)):
                errors.append("workload_balance.tolerance must be a number")

    # Validate shifts if present
    if "shifts" in config:
        shifts = config["shifts"]
        if not isinstance(shifts, list):
            errors.append("shifts must be a list")
        else:
            for i, shift in enumerate(shifts):
                if not isinstance(shift, dict):
                    errors.append(f"shifts[{i}] must be a dictionary")
                    continue
                required_fields = ["type", "start_time", "end_time"]
                for field in required_fields:
                    if field not in shift:
                        errors.append(f"shifts[{i}] missing {field}")

    # Validate handover_points if present
    if "handover_points" in config:
        hps = config["handover_points"]
        if not isinstance(hps, list):
            errors.append("handover_points must be a list")
        else:
            for i, hp in enumerate(hps):
                if not isinstance(hp, dict):
                    errors.append(f"handover_points[{i}] must be a dictionary")
                    continue
                required_fields = ["time", "from_shift", "to_shift"]
                for field in required_fields:
                    if field not in hp:
                        errors.append(f"handover_points[{i}] missing {field}")

    return errors


def merge_with_defaults(config: Dict[str, Any]) -> Dict[str, Any]:
    """Merge configuration with default values.

    Args:
        config: User configuration dictionary.

    Returns:
        Merged configuration with defaults applied.
    """
    merged = copy.deepcopy(DEFAULT_CONFIG)

    # Merge order_types
    if "order_types" in config:
        merged["order_types"] = merged.get("order_types", {})
        for order_name, order_config in config["order_types"].items():
            if order_name in merged["order_types"]:
                merged["order_types"][order_name].update(order_config)
            else:
                merged["order_types"][order_name] = order_config

    # Merge mutual_exclusion_groups
    if "mutual_exclusion_groups" in config:
        merged["mutual_exclusion_groups"] = config["mutual_exclusion_groups"]

    # Merge workload_balance
    if "workload_balance" in config:
        merged["workload_balance"].update(config["workload_balance"])

    # Merge shift_preferences
    if "shift_preferences" in config:
        merged["shift_preferences"].update(config["shift_preferences"])

    # Merge other top-level keys
    for key in ["name", "shifts", "handover_points"]:
        if key in config:
            merged[key] = config[key]

    return merged


def get_default_config_path() -> Optional[str]:
    """Get path to default configuration file.

    Returns:
        Path to default.yaml if it exists, None otherwise.
    """
    default_path = Path(__file__).parent / "default.yaml"
    if default_path.exists():
        return str(default_path)
    return None


def load_config_with_defaults(path: Optional[str] = None) -> Dict[str, Any]:
    """Load configuration from file and merge with defaults.

    Args:
        path: Path to YAML configuration file. If None, uses default.yaml.

    Returns:
        Merged configuration dictionary.
    """
    if path is None:
        path = get_default_config_path()
        if path is None:
            return DEFAULT_CONFIG.copy()

    config = load_config(path)
    errors = validate_config(config)
    if errors:
        raise ConfigValidationError(f"Configuration validation failed: {errors}")

    return merge_with_defaults(config)


def save_config(config: Dict[str, Any], path: str) -> None:
    """Save configuration to YAML file.

    Args:
        config: Configuration dictionary to save.
        path: Path to save YAML file.
    """
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False)