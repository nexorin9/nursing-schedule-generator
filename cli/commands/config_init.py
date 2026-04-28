"""CLI config-init command - generate default configuration templates."""

import click
from typing import Dict, Any


CONFIG_TEMPLATES = {
    "8h-shift": {
        "name": "8小时三班倒配置",
        "description": "标准8小时三班倒配置：白班(08:00-16:00)、小夜班(16:00-24:00)、大夜班(00:00-08:00)",
        "order_types": {
            "Q4H": {"interval_hours": 4, "priority_window_minutes": 30, "description": "每4小时执行"},
            "Q6H": {"interval_hours": 6, "priority_window_minutes": 30, "description": "每6小时执行"},
            "Q8H": {"interval_hours": 8, "priority_window_minutes": 30, "description": "每8小时执行"},
            "Q12H": {"interval_hours": 12, "priority_window_minutes": 60, "description": "每12小时执行"},
            "BID": {"interval_hours": 12, "priority_window_minutes": 60, "description": "每日2次"},
            "TID": {"interval_hours": 8, "priority_window_minutes": 60, "description": "每日3次"},
            "QD": {"interval_hours": 24, "priority_window_minutes": 120, "description": "每日1次"},
        },
        "mutual_exclusion_groups": [
            {"name": "静脉注射类", "orders": ["静脉输液", "静脉推注"]},
            {"name": "肌肉注射类", "orders": ["肌肉注射", "皮下注射"]},
        ],
        "workload_balance": {
            "enabled": True,
            "max_tasks_per_shift": 8,
            "ideal_tasks_per_shift": 6,
            "tolerance": 2,
        },
        "shifts": [
            {"type": "day", "start_time": "08:00", "end_time": "16:00", "handover_time": "16:00"},
            {"type": "evening", "start_time": "16:00", "end_time": "00:00", "handover_time": "00:00"},
            {"type": "night", "start_time": "00:00", "end_time": "08:00", "handover_time": "08:00"},
        ],
        "handover_points": [
            {"time": "16:00", "from_shift": "day", "to_shift": "evening", "description": "白班→小夜班"},
            {"time": "00:00", "from_shift": "evening", "to_shift": "night", "description": "小夜班→大夜班"},
            {"time": "08:00", "from_shift": "night", "to_shift": "day", "description": "大夜班→白班"},
        ],
    },
    "12h-shift": {
        "name": "12小时两班倒配置",
        "description": "12小时两班倒配置：白班(07:00-19:00)、夜班(19:00-07:00)，常用于重症监护室",
        "order_types": {
            "Q4H": {"interval_hours": 4, "priority_window_minutes": 30, "description": "每4小时执行"},
            "Q6H": {"interval_hours": 6, "priority_window_minutes": 30, "description": "每6小时执行"},
            "Q8H": {"interval_hours": 8, "priority_window_minutes": 30, "description": "每8小时执行"},
            "Q12H": {"interval_hours": 12, "priority_window_minutes": 60, "description": "每12小时执行"},
            "BID": {"interval_hours": 12, "priority_window_minutes": 60, "description": "每日2次"},
            "TID": {"interval_hours": 8, "priority_window_minutes": 60, "description": "每日3次"},
            "QD": {"interval_hours": 24, "priority_window_minutes": 120, "description": "每日1次"},
        },
        "mutual_exclusion_groups": [
            {"name": "静脉注射类", "orders": ["静脉输液", "静脉推注"]},
            {"name": "肌肉注射类", "orders": ["肌肉注射", "皮下注射"]},
        ],
        "workload_balance": {
            "enabled": True,
            "max_tasks_per_shift": 12,
            "ideal_tasks_per_shift": 8,
            "tolerance": 3,
        },
        "shifts": [
            {"type": "day", "start_time": "07:00", "end_time": "19:00", "handover_time": "19:00"},
            {"type": "night", "start_time": "19:00", "end_time": "07:00", "handover_time": "07:00"},
        ],
        "handover_points": [
            {"time": "19:00", "from_shift": "day", "to_shift": "night", "description": "白班→夜班"},
            {"time": "07:00", "from_shift": "night", "to_shift": "day", "description": "夜班→白班"},
        ],
    },
}


def generate_default_config(shift_type: str) -> Dict[str, Any]:
    """Generate default configuration for the given shift type.

    Args:
        shift_type: Either "8h-shift" or "12h-shift"

    Returns:
        Configuration dictionary

    Raises:
        ValueError: If shift_type is not supported
    """
    if shift_type not in CONFIG_TEMPLATES:
        supported = ", ".join(CONFIG_TEMPLATES.keys())
        raise ValueError(f"Unsupported shift type: {shift_type}. Supported types: {supported}")
    return CONFIG_TEMPLATES[shift_type].copy()


def config_to_yaml(config: Dict[str, Any]) -> str:
    """Convert config dictionary to YAML string.

    Args:
        config: Configuration dictionary

    Returns:
        YAML formatted string
    """
    import yaml
    from io import StringIO

    # Custom YAML representer for better formatting
    class ConfigDumper(yaml.SafeDumper):
        pass

    def str_representer(dumper, data):
        if '\n' in data:
            return dumper.represent_scalar('tag:yaml.org,2002:str', data, style='|')
        return dumper.represent_scalar('tag:yaml.org,2002:str', data)

    ConfigDumper.add_representer(str, str_representer)

    output = StringIO()
    yaml.dump(config, output, Dumper=ConfigDumper, allow_unicode=True, sort_keys=False)
    return output.getvalue()


@click.command("config-init")
@click.option(
    "--type",
    "shift_type",
    type=click.Choice(["8h-shift", "12h-shift"], case_sensitive=False),
    default="8h-shift",
    help="Configuration template type",
)
@click.option(
    "--output", "-o", "output_path", type=click.Path(), help="Output file path (default: stdout)"
)
def config_init(shift_type: str, output_path: str):
    """Generate default configuration template.

    Outputs a YAML configuration template to stdout or a file.
    """
    try:
        config = generate_default_config(shift_type)
        yaml_content = config_to_yaml(config)

        if output_path:
            import os
            os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(yaml_content)
            click.echo(f"Configuration saved to: {output_path}")
        else:
            click.echo(yaml_content)

    except ValueError as e:
        raise click.ClickException(str(e))