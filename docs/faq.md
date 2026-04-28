# 常见问题

## 安装问题

### Q: 安装依赖时报错 `No module named 'ortools'`

**A:** 确保安装了 OR-Tools 求解器：

```bash
pip install or-tools
```

### Q: `Import Error: No module named 'rich'`

**A:** 安装所有依赖：

```bash
pip install -r requirements.txt
```

## 使用问题

### Q: 求解器运行很长时间不结束

**A:** 可以尝试以下方法：

1. **增加超时时间**：
   ```bash
   nursing-schedule generate --timeout 300  # 5分钟
   ```

2. **减少任务数量**：
   ```bash
   nursing-schedule generate --patients 10 --orders-per-patient 3
   ```

3. **启用调试模式查看进度**：
   ```bash
   nursing-schedule generate --debug --verbose
   ```

### Q: 求解器显示 "No solution found"

**A:** 这表示约束条件无法同时满足。解决方法：

1. **查看冲突报告**：
   ```bash
   nursing-schedule conflict-report --schedule output/schedule.json
   ```

2. **放宽约束**：
   - 增加 `max_tasks_per_shift`（例如从 8 改为 10）
   - 检查互斥组是否过于严格

3. **增加资源**：
   - 增加护士数量
   - 减少每个患者的医嘱数量

### Q: 输出结果为空或格式错误

**A:** 检查以下几点：

1. 确认使用了正确的输入参数：
   ```bash
   nursing-schedule generate --patients 20
   ```

2. 检查输出文件是否存在且可读：
   ```bash
   cat output/schedule.json
   ```

3. 使用 `--verbose` 查看详细日志

### Q: CSV 导出后 Excel 打开乱码

**A:** CSV 文件使用 UTF-8 BOM 编码，确保 Excel 使用正确的编码打开：

1. 在 Excel 中选择「数据」→「从文本/CSV导入」
2. 选择文件后，在编码选项中选择 `65001: Unicode (UTF-8)`

或者直接用 Python 读取：
```python
import pandas as pd
df = pd.read_csv('schedule.csv', encoding='utf-8-sig')
```

## 配置问题

### Q: 班次配置格式不正确

**A:** YAML 配置格式示例：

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

handover_points:
  - "16:00"
  - "24:00"
  - "08:00"
```

使用 `config-init` 命令生成默认配置：
```bash
nursing-schedule config-init --type 8h-shift --output my-config.yaml
```

### Q: 如何自定义医嘱类型

**A:** 在配置文件的 `order_types` 部分添加：

```yaml
order_types:
  Q4H:
    interval_hours: 4
    name: "每4小时"
  CUSTOM:
    interval_hours: 10
    name: "每10小时"
```

## 性能问题

### Q: 处理大量数据时内存不足

**A:** 分批处理数据，减少单次任务数量：

```bash
# 分批生成，每次10个患者
nursing-schedule generate --patients 10 --days 7
# 然后合并结果
```

### Q: 如何提高求解速度

**A:** 优化策略：

1. **减少约束数量**：移除不必要的软约束
2. **调整超时时间**：不要设置过长
3. **简化互斥组**：减少互斥规则数量
4. **使用干运行模式测试**：
   ```bash
   nursing-schedule generate --dry-run
   ```

## 其他问题

### Q: 如何查看完整的命令行帮助

**A:**

```bash
# 主命令帮助
nursing-schedule --help

# 子命令帮助
nursing-schedule generate --help
nursing-schedule validate --help
```

### Q: 生成的 HTML 可视化无法打开

**A:** 确保使用现代浏览器（Chrome、Firefox、Edge）打开。检查文件路径是否正确：

```bash
# Windows 上用默认浏览器打开
start schedule_timeline.html

# macOS
open schedule_timeline.html

# Linux
xdg-open schedule_timeline.html
```

### Q: 如何报告问题或提出建议

**A:** 欢迎提交 Issue 或 Pull Request：

1. 在 GitHub 仓库创建 Issue
2. 描述遇到的问题或建议的功能
3. 附上相关日志和配置（注意脱敏敏感信息）