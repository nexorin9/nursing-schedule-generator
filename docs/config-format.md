# 配置格式说明

## 概述

配置文件采用 YAML 格式，用于定义班次安排、医嘱类型、间隔规则等。

## 文件结构

```yaml
# 医嘱类型定义
order_types:
  Q4H:
    interval_hours: 4
    name: "每4小时"
  Q6H:
    interval_hours: 6
    name: "每6小时"
  # ... 其他类型

# 互斥医嘱组（同一患者不能同时执行）
mutual_exclusion_groups:
  - [IV_ADM, IV_OTHER]  # 静脉注射类

# 工作负载均衡配置
workload_balance:
  max_tasks_per_shift: 8      # 每班次最大任务数
  ideal_tasks_per_shift: 6    # 理想任务数

# 班次配置
shifts:
  day:
    start: "08:00"
    end: "16:00"
  evening:
    start: "16:00"
    end: "24:00"
  night:
    start: "24:00"
    end: "08:00"

# 交接时间点
handover_points:
  - "16:00"
  - "24:00"
  - "08:00"
```

## 详细说明

### order_types

定义支持的医嘱类型及其间隔：

| 类型 | interval_hours | 说明 |
|------|----------------|------|
| QD | 24 | 每日1次 |
| BID | 12 | 每日2次 |
| TID | 8 | 每日3次 |
| QID | 6 | 每日4次 |
| Q6H | 6 | 每6小时 |
| Q8H | 8 | 每8小时 |
| Q12H | 12 | 每12小时 |
| Q4H | 4 | 每4小时 |

### mutual_exclusion_groups

定义在同一患者上不能同时执行的医嘱组合。例如：

```yaml
mutual_exclusion_groups:
  - [IV_ADM, IV_OTHER]    # 两种静脉注射不能同时
  - [IM_INJ, IV_INJ]      # 肌肉注射和静脉注射不能同时
```

### workload_balance

工作负载均衡配置：

- `max_tasks_per_shift`: 每班次最大任务数（硬约束）
- `ideal_tasks_per_shift`: 理想任务数（软约束优化目标）

### shifts

班次时间段定义。格式：`"HH:MM"` 24小时制。

**8小时三班倒示例：**

```yaml
shifts:
  day:
    start: "08:00"
    end: "16:00"
  evening:
    start: "16:00"
    end: "24:00"
  night:
    start: "24:00"
    end: "08:00"
```

**12小时两班倒示例：**

```yaml
shifts:
  day:
    start: "07:00"
    end: "19:00"
  night:
    start: "19:00"
    end: "07:00"
```

### handover_points

交接时间点列表。在这些时间点不允许有执行中的任务，用于确保顺利交接。

## 默认配置

项目包含默认配置文件 `config/default.yaml`，可直接使用或根据需要进行修改。

## 验证

配置文件加载时会自动验证格式是否正确。如需手动验证：

```bash
python -m cli.main validate --shift-config your-config.yaml
```

## 常见配置示例

### 8小时三班倒（最常见）

适用于大型医院或急诊科。

### 12小时两班倒

适用于重症监护室或手术室。

### 自定义间隔

根据实际需求调整医嘱类型和间隔时间。