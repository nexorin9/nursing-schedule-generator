# Nursing Schedule Generator

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Coverage](https://img.shields.io/badge/Coverage-94%25-brightgreen.svg)

Generates nursing shift schedules using constraint solving, with shift handover times as constraints and long-term order intervals as optimization objectives.

## Features

- **Intelligent Schedule Generation**: Automatically generates nursing execution schedules that comply with shift handover conventions using OR-Tools CP-SAT constraint solver
- **Multi-Shift Support**: Supports 8-hour three-shift (08:00-16:00, 16:00-24:00, 24:00-08:00) and 12-hour two-shift (07:00-19:00, 19:00-07:00) patterns
- **Constraint Engine**: Built-in shift boundary constraints, interval constraints, and workload balancing constraints
- **Colorful CLI Output**: User-friendly command-line interface using the Rich library
- **Data Visualization**: Supports HTML timeline and heatmap export
- **Flexible Configuration**: YAML configuration files, customizable shifts, order types, and interval rules

## Installation

```bash
pip install -r requirements.txt
```

### Dependencies

- `or-tools`: Google OR-Tools constraint solver
- `rich`: Colorful CLI output
- `pyyaml`: YAML configuration file parsing
- `pytest`: Testing framework

## Quick Start

### Generate Schedule

```bash
# Generate schedule with default configuration
python -m cli.main generate --patients 20 --orders-per-patient 5 --days 7

# Specify shift configuration
python -m cli.main generate --patients 20 --shift-config config/shift_default.yaml

# Verbose output
python -m cli.main generate --patients 20 --verbose
```

### View Help

```bash
# Main command help
python -m cli.main --help

# Subcommand help
python -m cli.main generate --help
```

### Using Sample Data

```bash
# Dry run mode (without calling solver)
python -m cli.main generate --dry-run

# Generate schedule with built-in sample data
python -m cli.main generate --patients 10 --nurses-per-station 3 --days 3
```

### View Schedule

```bash
# Display schedule in table format
python -m cli.main show-schedule --schedule output/schedule.json

# Filter by nurse
python -m cli.main show-schedule --schedule output/schedule.json --nurse N001

# Sort by shift
python -m cli.main show-schedule --schedule output/schedule.json --sort-by shift
```

### Validate Schedule

```bash
# Validate schedule against constraints
python -m cli.main validate --schedule output/schedule.json --data data/examples/

# Output detailed validation report
python -m cli.main validate --schedule output/schedule.json --verbose
```

### Export Data

```bash
# Export to CSV
python -m cli.main export-csv --schedule output/schedule.json --output schedule.csv

# Export without header
python -m cli.main export-csv --schedule output/schedule.json --output schedule.csv --no-header
```

### Generate Conflict Report

```bash
# Analyze conflicts in schedule
python -m cli.main conflict-report --schedule output/schedule.json

# Show interval conflicts
python -m cli.main conflict-report --schedule output/schedule.json --show-intervals
```

### Schedule Inspector

```bash
# Analyze schedule statistics
python -m cli.main schedule-inspector --schedule output/schedule.json

# Show abnormal tasks
python -m cli.main schedule-inspector --schedule output/schedule.json --show-abnormal
```

### Initialize Configuration File

```bash
# Generate default 8-hour shift configuration
python -m cli.main config-init --type 8h-shift

# Output to file
python -m cli.main config-init --type 8h-shift --output my-config.yaml
```

## Project Structure

```
nursing-schedule-generator/
├── data/                  # Data models and simulated data
├── constraint_engine/     # Constraint solver engine
├── cli/                   # Command-line tool
├── visual/                # Visualization module
├── config/                # Configuration files
├── utils/                 # Utility functions
├── tests/                 # Tests
├── docs/                  # Documentation
└── benchmarks/            # Performance benchmarks
```

## Constraint Rules

### Hard Constraints (Must Be Satisfied)

- Execution time must be within shift start and end
- Execution time cannot cross handover time points
- Tasks per nurse per shift cannot exceed the limit (default: 8)
- Order execution interval must meet interval requirements (±15 minutes tolerance)

### Soft Constraints (Optimization Objectives)

- Balanced nurse workload
- Execution time close to nurse preferences

## Configuration

Configuration files use YAML format, supporting customization of:

- Shift time schedules
- Order types and intervals
- Nurse preferences
- Maximum task limits

### Shift Configuration Example (8-hour three-shift)

```yaml
shifts:
  - type: day
    start_time: "08:00"
    end_time: "16:00"
    handover_time: "16:00"
  - type: evening
    start_time: "16:00"
    end_time: "00:00"
    handover_time: "00:00"
  - type: night
    start_time: "00:00"
    end_time: "08:00"
    handover_time: "08:00"
```

### Order Type Configuration

```yaml
order_types:
  Q4H:
    interval_hours: 4
    priority_window_minutes: 30
    description: Every 4 hours
  BID:
    interval_hours: 12
    priority_window_minutes: 60
    description: Twice daily
```

See [docs/config-format.md](docs/config-format.md) for details.

## Output Formats

Export supported in:

- **JSON**: Complete data structure with all execution details
- **CSV**: Excel-compatible, UTF-8 BOM encoded
- **HTML Visualization**: Timeline, heatmap, conflict graph

## Development

```bash
# Run tests
pytest

# Run tests with coverage
pytest --cov

# Benchmark
python benchmarks/solve_performance.py
```

## Documentation

- [Getting Started Guide](docs/getting-started.md)
- [CLI Reference](docs/cli-reference.md)
- [Configuration Format](docs/config-format.md)
- [Constraint Rules](docs/constraint-rules.md)
- [FAQ](docs/faq.md)

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
