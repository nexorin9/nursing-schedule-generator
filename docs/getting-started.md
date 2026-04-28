# 快速开始指南

## 安装

1. 克隆项目：
```bash
git clone <repository-url>
cd nursing-schedule-generator
```

2. 安装依赖：
```bash
pip install -r requirements.txt
```

## 基本用法

### 生成护理时间表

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
python -m cli.main validate --help
python -m cli.main show-schedule --help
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

## 常见问题

1. **求解器无解**：检查约束是否矛盾，适当放宽软约束或减少任务数
2. **运行缓慢**：减少任务数量或增加超时时间 `--timeout`
3. **输出乱码**：确保终端支持 UTF-8 编码

详见 [faq.md](faq.md)