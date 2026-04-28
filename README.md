# 护理执行时间表生成器

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Coverage](https://img.shields.io/badge/Coverage-94%25-brightgreen.svg)

将护理交班时间表作为约束、长期医嘱间隔作为优化目标，用约束求解器自动生成符合交班习惯的执行时间表。

## 功能特性

- **智能排班生成**：基于 OR-Tools CP-SAT 约束求解器，自动生成符合交班习惯的护理执行时间表
- **多班次支持**：支持 8 小时三班倒（08:00-16:00, 16:00-24:00, 24:00-08:00）和 12 小时两班倒（07:00-19:00, 19:00-07:00）
- **约束引擎**：内置班次边界约束、间隔约束、工作负载均衡约束
- **CLI 彩色输出**：使用 Rich 库提供友好的命令行界面
- **数据可视化**：支持 HTML 时间轴和热力图导出
- **配置灵活**：支持 YAML 配置文件，可自定义班次、医嘱类型、间隔规则

## 安装

```bash
pip install -r requirements.txt
```

### 依赖说明

- `or-tools`: Google OR-Tools 约束求解器
- `rich`: 彩色 CLI 输出
- `pyyaml`: YAML 配置文件解析
- `pytest`: 测试框架

## 快速开始

### 生成时间表

```bash
# 使用默认配置生成时间表
python -m cli.main generate --patients 20 --orders-per-patient 5 --days 7

# 指定班次配置
python -m cli.main generate --patients 20 --shift-config config/shift_default.yaml

# 查看详细输出
python -m cli.main generate --patients 20 --verbose
```

### 查看帮助

```bash
# 主命令帮助
python -m cli.main --help

# 子命令帮助
python -m cli.main generate --help
```

### 使用示例数据

```bash
# 干运行模式（不调用求解器）
python -m cli.main generate --dry-run

# 使用内置示例数据生成排班
python -m cli.main generate --patients 10 --nurses-per-station 3 --days 3
```

### 查看排班结果

```bash
# 以表格形式显示排班
python -m cli.main show-schedule --schedule output/schedule.json

# 按护士筛选
python -m cli.main show-schedule --schedule output/schedule.json --nurse N001

# 按班次排序
python -m cli.main show-schedule --schedule output/schedule.json --sort-by shift
```

### 验证排班

```bash
# 验证排班是否满足约束
python -m cli.main validate --schedule output/schedule.json --data data/examples/

# 输出详细验证报告
python -m cli.main validate --schedule output/schedule.json --verbose
```

### 导出数据

```bash
# 导出为 CSV
python -m cli.main export-csv --schedule output/schedule.json --output schedule.csv

# 导出时不包含表头
python -m cli.main export-csv --schedule output/schedule.json --output schedule.csv --no-header
```

### 生成冲突报告

```bash
# 分析排班中的冲突
python -m cli.main conflict-report --schedule output/schedule.json

# 显示时间间隔冲突
python -m cli.main conflict-report --schedule output/schedule.json --show-intervals
```

### 排班检查器

```bash
# 分析排班统计信息
python -m cli.main schedule-inspector --schedule output/schedule.json

# 显示异常任务
python -m cli.main schedule-inspector --schedule output/schedule.json --show-abnormal
```

### 初始化配置文件

```bash
# 生成默认 8 小时班次配置
python -m cli.main config-init --type 8h-shift

# 输出到文件
python -m cli.main config-init --type 8h-shift --output my-config.yaml
```

## 项目结构

```
nursing-schedule-generator/
├── data/                  # 数据模型和模拟数据
├── constraint_engine/     # 约束求解引擎
├── cli/                   # 命令行工具
├── visual/                # 可视化模块
├── config/                # 配置文件
├── utils/                 # 工具函数
├── tests/                 # 测试
├── docs/                  # 文档
└── benchmarks/            # 性能基准测试
```

## 约束规则

### 硬约束（必须满足）

- 执行时间必须在班次开始和结束之间
- 执行时间不能跨越交接时间点
- 同一护士同一班次任务数不超过上限（默认 8 个）
- 医嘱执行间隔必须满足间隔要求（允许 ±15 分钟偏差）

### 软约束（优化目标）

- 护士工作负载均衡
- 执行时间贴近护士偏好

## 配置说明

配置文件采用 YAML 格式，支持自定义：

- 班次时间安排
- 医嘱类型和间隔
- 护士偏好
- 最大任务数限制

### 班次配置示例（8小时三班倒）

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

### 医嘱类型配置

```yaml
order_types:
  Q4H:
    interval_hours: 4
    priority_window_minutes: 30
    description: 每4小时执行
  BID:
    interval_hours: 12
    priority_window_minutes: 60
    description: 每日2次
```

详见 [docs/config-format.md](docs/config-format.md)

## 输出格式

支持导出为：

- **JSON**：完整数据结构，包含所有执行详情
- **CSV**：便于 Excel 打开，UTF-8 BOM 编码
- **HTML 可视化**：时间轴、热力图、冲突图

## 开发

```bash
# 运行测试
pytest

# 运行测试覆盖率
pytest --cov

# 基准测试
python benchmarks/solve_performance.py
```

## 文档

- [快速开始指南](docs/getting-started.md)
- [命令行参考](docs/cli-reference.md)
- [配置格式说明](docs/config-format.md)
- [约束规则说明](docs/constraint-rules.md)
- [常见问题](docs/faq.md)

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |