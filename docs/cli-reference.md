# 命令行参考

## 概要

```bash
nursing-schedule <command> [OPTIONS]
```

## 全局选项

- `--help`: 显示帮助信息
- `--version`: 显示版本信息
- `--debug`: 启用调试模式（详细日志输出）

## 命令

### generate

生成护理执行时间表。

```bash
nursing-schedule generate [OPTIONS]
```

**选项：**

- `--patients INT`: 生成的患者数量（默认：20）
- `--orders-per-patient INT`: 每个患者的医嘱数量（默认：5）
- `--nurses-per-station INT`: 每个病区的护士数量（默认：3）
- `--days INT`: 排班天数（默认：7）
- `--shift-config PATH`: 班次配置文件路径（YAML）
- `--output PATH`: 输出文件路径（JSON格式）
- `--timeout INT`: 求解器超时时间（秒，默认：60）
- `--verbose`: 详细输出模式
- `--dry-run`: 干运行模式，使用示例数据不调用求解器

**示例：**

```bash
# 基本用法
nursing-schedule generate --patients 20 --orders-per-patient 5

# 指定输出文件
nursing-schedule generate --output my-schedule.json

# 使用自定义班次配置
nursing-schedule generate --shift-config my-shift.yaml

# 干运行模式
nursing-schedule generate --dry-run
```

### validate

验证排班是否满足约束。

```bash
nursing-schedule validate [OPTIONS]
```

**选项：**

- `--schedule PATH`: 排班文件路径（JSON或CSV）
- `--data PATH`: 数据文件目录（包含患者、护士、医嘱数据）
- `--shift-config PATH`: 班次配置文件路径
- `--max-tasks INT`: 每班次最大任务数（默认：8）
- `--output PATH`: 输出报告路径
- `--verbose`: 详细输出模式

**示例：**

```bash
# 基本验证
nursing-schedule validate --schedule schedule.json

# 详细报告
nursing-schedule validate --schedule schedule.json --verbose

# 指定数据源
nursing-schedule validate --schedule schedule.json --data data/
```

### show-schedule

以表格形式显示排班内容。

```bash
nursing-schedule show-schedule [OPTIONS]
```

**选项：**

- `--schedule PATH`: 排班文件路径（必需）
- `--nurse ID`: 按护士筛选
- `--patient ID`: 按患者筛选
- `--day INT`: 按天数筛选
- `--shift TYPE`: 按班次类型筛选（day/evening/night）
- `--sort-by FIELD`: 排序字段（time/nurse/patient/day）
- `--output PATH`: 输出到文件而非终端

**示例：**

```bash
# 显示排班表
nursing-schedule show-schedule --schedule schedule.json

# 按护士筛选
nursing-schedule show-schedule --schedule schedule.json --nurse N001

# 按班次排序
nursing-schedule show-schedule --schedule schedule.json --sort-by shift
```

### export-csv

将排班导出为 CSV 格式。

```bash
nursing-schedule export-csv [OPTIONS]
```

**选项：**

- `--schedule PATH`: 排班文件路径（必需）
- `--data PATH`: 数据文件目录（用于补充护士/患者信息）
- `--output PATH`: 输出文件路径（必需）
- `--no-header`: 导出时不包含表头
- `--verbose`: 详细输出模式

**示例：**

```bash
# 导出为 CSV
nursing-schedule export-csv --schedule schedule.json --output schedule.csv

# 不包含表头
nursing-schedule export-csv --schedule schedule.json --output schedule.csv --no-header
```

### conflict-report

生成冲突分析报告。

```bash
nursing-schedule conflict-report [OPTIONS]
```

**选项：**

- `--schedule PATH`: 排班文件路径（必需）
- `--data PATH`: 数据文件目录
- `--shift-config PATH`: 班次配置文件路径
- `--output PATH`: 输出报告路径
- `--verbose`: 详细输出模式

**示例：**

```bash
# 生成冲突报告
nursing-schedule conflict-report --schedule schedule.json

# 保存到文件
nursing-schedule conflict-report --schedule schedule.json --output conflict.txt
```

### schedule-inspector

分析排班统计信息。

```bash
nursing-schedule schedule-inspector [OPTIONS]
```

**选项：**

- `--schedule PATH`: 排班文件路径（必需）
- `--data PATH`: 数据文件目录
- `--duration-threshold INT`: 时长异常阈值（分钟）
- `--shift-load-threshold FLOAT`: 班次负载异常阈值
- `--show-intervals`: 显示间隔统计
- `--show-abnormal`: 显示异常任务
- `--output PATH`: 输出报告路径

**示例：**

```bash
# 基本分析
nursing-schedule schedule-inspector --schedule schedule.json

# 显示异常任务
nursing-schedule schedule-inspector --schedule schedule.json --show-abnormal
```

### config-init

生成默认配置文件模板。

```bash
nursing-schedule config-init [OPTIONS]
```

**选项：**

- `--type TYPE`: 配置类型（8h-shift 或 12h-shift）
- `--output PATH`: 输出文件路径（默认为标准输出）

**示例：**

```bash
# 生成 8 小时班次配置
nursing-schedule config-init --type 8h-shift

# 输出到文件
nursing-schedule config-init --type 8h-shift --output config.yaml
```

### completions

生成命令自动补全脚本。

```bash
nursing-schedule completions [OPTIONS]
```

**选项：**

- `--shell TYPE`: Shell 类型（bash/zsh）
- `--output PATH`: 输出文件路径

**示例：**

```bash
# 生成 Bash 补全
nursing-schedule completions --shell bash

# 生成 Zsh 补全
nursing-schedule completions --shell zsh
```