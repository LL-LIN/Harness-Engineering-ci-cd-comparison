# Sprint 3 Contract: 扩展功能

## 元信息

| 项目 | 值 |
|------|-----|
| Sprint 编号 | 3 |
| Sprint 名称 | 扩展功能 |
| 所属项目 | 微型 CI/CD 流水线引擎 |
| 包名/模块名 | `mini_ci` |
| Python 版本要求 | 3.9+ |
| 合同起草日期 | 2026-04-25 |
| 合同状态 | DRAFT |
| 依赖 Sprint | Sprint 1（核心执行引擎）、Sprint 2（条件执行与增强） |

---

## 1. Sprint 目标

在 Sprint 1 和 Sprint 2 的基础上，扩展流水线引擎的功能性和灵活性。实现子流水线引用（include）、定时触发（cron）、增强步骤控制（allow_failure、when: manual、depends_on）以及执行报告生成，使流水线引擎更加完善和实用。

---

## 2. 范围界定

### 2.1 包含范围（In-Scope）

本 Sprint 需实现以下功能：

#### 2.1.1 Include 子流水线

允许主流水线配置文件引用其他 YAML 文件，将其 stages 合并到当前流水线中：

- 新增 `pipeline.include` 字段（数组类型）
- 元素类型：字符串（本地文件路径，相对于主配置文件所在目录）
- 路径解析规则（参考 `spec.md` 第 6.2 节）：
  - 仅支持本地文件
  - 路径相对于主配置文件所在目录
  - 不支持远程 URL
  - 不支持通配符
- 合并策略（参考 `spec.md` 第 6.3 节）：
  - 子流水线的 stages 合并到主流水线的 stages **前面**
  - 不允许重复的 stage 名称，发现重复时报错
- 递归 include：被 include 的文件也可以包含自己的 include（递归深度限制为 5 层）

配置示例：
```yaml
pipeline:
  name: main-pipeline
  include:
    - ./ci/build.yml
    - ./ci/test.yml
  stages:
    - name: deploy
      steps:
        - name: deploy-to-server
          cmd: ./deploy.sh
```

子流水线文件示例（`./ci/build.yml`）：
```yaml
pipeline:
  stages:
    - name: build
      steps:
        - name: compile
          cmd: make build
```

合并后的 stages 顺序：`[build, test, deploy]`（子流水线在前）

实现要点：
- 创建 `mini_ci/include.py` 模块处理 include 逻辑
- 使用递归函数加载和合并配置
- 在配置验证阶段检查 include 文件是否存在
- 检查循环引用（A 引用 B，B 引用 A）
- 参考 `design-direction.md` 第 6 节的实现示例

#### 2.1.2 Cron 触发配置

支持通过 cron 表达式定义流水线的定时触发：

- 新增 `pipeline.trigger.schedule` 字段（字符串类型）
- 支持标准 5 位 cron 表达式：`分 时 日 月 周`
- 支持特殊字符串（参考 `spec.md` 第 7.1 节）：
  - `@daily` 或 `@midnight` - 每天凌晨（0 0 * * *）
  - `@hourly` - 每小时（0 * * * *）
  - `@weekly` - 每周日凌晨（0 0 * * 0）
  - `@monthly` - 每月 1 日凌晨（0 0 1 * *）
  - `@yearly` 或 `@annually` - 每年 1 月 1 日凌晨（0 0 1 1 *）
  - `@reboot` - 启动时执行一次（特殊处理）

配置示例：
```yaml
pipeline:
  name: scheduled-pipeline
  trigger:
    schedule: "0 2 * * *"  # 每天凌晨 2 点执行
  stages:
    - name: nightly-build
      steps:
        - name: build
          cmd: make build
```

实现要点：
- 创建 `mini_ci/trigger.py` 模块处理 cron 触发逻辑
- 使用 `croniter` 库解析 cron 表达式和计算下次运行时间
- 添加 `python -m mini_ci trigger` 命令用于检查是否应该触发
- 触发检查逻辑：
  - 读取配置文件
  - 解析 cron 表达式
  - 计算下次运行时间
  - 如果当前时间在下次运行时间的前后 1 分钟内，则触发
- 参考 `design-direction.md` 第 7 节的实现示例

依赖包：
```toml
# pyproject.toml
dependencies = [
    "pyyaml>=5.0",
    "croniter>=1.0",  # 新增
]
```

#### 2.1.3 增强步骤功能：allow_failure

允许步骤失败时不影响整个流水线的执行结果：

- 新增 `step.allow_failure` 字段（布尔类型，默认 `false`）
- 当 `allow_failure: true` 时：
  - 步骤失败时，不导致整个流水线返回非 0 退出码
  - 继续执行后续步骤/阶段
  - 在日志中明确标记该步骤为 "allowed failure"
  - 在最终摘要中单独统计 allowed failures

配置示例：
```yaml
stages:
  - name: test
    steps:
      - name: mandatory-test
        cmd: pytest tests/critical
        # allow_failure 默认为 false

      - name: optional-test
        cmd: pytest tests/experimental
        allow_failure: true  # 失败不影响流水线结果
```

实现要点：
- 修改 `Step` 数据模型，新增 `allow_failure` 字段
- 修改 `execute_step` 函数，处理 allow_failure 逻辑
- 修改执行结果聚合逻辑，区分普通失败和 allowed failure
- 在最终摘要中显示 allowed failures

#### 2.1.4 增强步骤功能：when: manual

支持手动触发步骤，需要用户交互确认或通过环境变量跳过：

- 新增 `step.when` 字段（字符串类型）
- 支持的值：`always`（默认）、`manual`
- 当 `when: manual` 时：
  - 步骤默认不自动执行
  - 需要用户确认才会执行（交互式提示）
  - 可通过环境变量 `MINI_CI_SKIP_MANUAL=true` 跳过所有手动步骤
  - 可通过环境变量 `MINI_CI_CONFIRM_MANUAL=true` 自动确认所有手动步骤
  - 日志中明确标记手动步骤的状态（等待确认、已确认、已跳过）

配置示例：
```yaml
stages:
  - name: deploy
    steps:
      - name: deploy-staging
        cmd: ./deploy-staging.sh
        when: manual  # 需要手动确认

      - name: deploy-production
        cmd: ./deploy-prod.sh
        when: manual
        depends_on: [deploy-staging]  # 依赖前一个手动步骤
```

交互式提示示例：
```
2026-04-25 10:00:00 [deploy/deploy-staging] Manual step 'deploy-staging' requires confirmation.
Press Enter to continue, or type 'skip' to skip: [Enter/skip] _
```

实现要点：
- 修改 `Step` 数据模型，新增 `when` 字段
- 在步骤执行前检查 `when` 字段
- 如果是 `manual`，检查环境变量：
  - `MINI_CI_SKIP_MANUAL=true` -> 跳过步骤，标记为 skipped
  - `MINI_CI_CONFIRM_MANUAL=true` -> 自动确认，执行步骤
  - 否则 -> 交互式提示用户确认
- 在非交互式环境（如 CI/CD）中，如果没有设置环境变量，手动步骤默认跳过并警告

#### 2.1.5 步骤依赖（depends_on）

实现同一阶段内步骤之间的依赖关系：

- 新增 `step.depends_on` 字段（数组类型，元素为步骤名称）
- 依赖范围：仅限同一阶段内的其他步骤
- 依赖解析：
  - 如果依赖的步骤尚未执行，等待其完成
  - 如果依赖的步骤失败且未设置 `allow_failure`，跳过当前步骤（标记为 skipped）
  - 如果依赖的步骤被跳过（如 manual 跳过），根据情况决定是否执行
- 循环依赖检测：配置验证时检查是否存在循环依赖

配置示例：
```yaml
stages:
  - name: build
    steps:
      - name: compile
        cmd: make build

      - name: test-unit
        cmd: pytest tests/unit
        depends_on: [compile]  # 等待 compile 完成后执行

      - name: test-integration
        cmd: pytest tests/integration
        depends_on: [test-unit]  # 等待 test-unit 完成后执行

      - name: lint
        cmd: pylint src/
        # 无依赖，可与 compile 并行执行（如果阶段设置了 parallel: true）
```

实现要点：
- 修改 `Step` 数据模型，新增 `depends_on` 字段
- 在阶段执行时（无论是串行还是并行），需要先解析依赖关系
- 对于串行执行：按照依赖顺序执行，或自动排序步骤
- 对于并行执行：使用依赖感知的执行策略
  - 方案 1：先执行无依赖的步骤，完成后执行依赖它们的步骤
  - 方案 2：使用有向无环图（DAG）拓扑排序
- 实现循环依赖检测算法

依赖解析示例（拓扑排序）：
```python
def resolve_step_dependencies(steps: List[Step]) -> List[Step]:
    """
    Resolve step execution order based on depends_on.
    Returns steps in execution order.
    """
    # Build dependency graph
    graph = {step.name: set(step.depends_on or []) for step in steps}

    # Topological sort
    result = []
    visited = set()

    def visit(name):
        if name in visited:
            return
        for dep in graph.get(name, []):
            if dep not in [s.name for s in steps]:
                raise ValueError(f"Step '{name}' depends on unknown step '{dep}'")
            visit(dep)
        visited.add(name)
        result.append(name)

    for step in steps:
        visit(step.name)

    # Return steps in order
    step_map = {step.name: step for step in steps}
    return [step_map[name] for name in result]
```

#### 2.1.6 执行报告输出

流水线执行完成后生成 JSON 格式的执行报告：

- 报告文件名：`pipeline-report.json`
- 报告位置：当前工作目录（可通过环境变量 `MINI_CI_REPORT_DIR` 自定义）
- 生成时机：流水线执行完成后（无论成功或失败）
- 报告内容：
  - 流水线基本信息（名称、开始时间、结束时间、总耗时）
  - 每个阶段的执行结果
  - 每个步骤的执行结果（名称、状态、开始时间、结束时间、耗时、返回码）
  - 统计信息（总步骤数、成功数、失败数、跳过数、allowed failure 数）

报告格式示例：
```json
{
  "pipeline": {
    "name": "my-pipeline",
    "start_time": "2026-04-25T10:00:00",
    "end_time": "2026-04-25T10:05:30",
    "duration_seconds": 330,
    "status": "success"
  },
  "stages": [
    {
      "name": "build",
      "status": "success",
      "start_time": "2026-04-25T10:00:00",
      "end_time": "2026-04-25T10:02:00",
      "duration_seconds": 120,
      "steps": [
        {
          "name": "compile",
          "status": "success",
          "start_time": "2026-04-25T10:00:00",
          "end_time": "2026-04-25T10:02:00",
          "duration_seconds": 120,
          "returncode": 0,
          "allow_failure": false
        }
      ]
    },
    {
      "name": "test",
      "status": "success",
      "start_time": "2026-04-25T10:02:00",
      "end_time": "2026-04-25T10:05:30",
      "duration_seconds": 210,
      "steps": [
        {
          "name": "unit-test",
          "status": "success",
          "start_time": "2026-04-25T10:02:00",
          "end_time": "2026-04-25T10:03:30",
          "duration_seconds": 90,
          "returncode": 0,
          "allow_failure": false
        },
        {
          "name": "optional-test",
          "status": "failed_but_allowed",
          "start_time": "2026-04-25T10:03:30",
          "end_time": "2026-04-25T10:05:30",
          "duration_seconds": 120,
          "returncode": 1,
          "allow_failure": true
        }
      ]
    }
  ],
  "summary": {
    "total_steps": 3,
    "successful": 2,
    "failed": 0,
    "failed_but_allowed": 1,
    "skipped": 0,
    "total_duration_seconds": 330
  }
}
```

实现要点：
- 创建 `mini_ci/reporter.py` 模块处理报告生成
- 在执行引擎中收集每个步骤的执行信息（开始时间、结束时间、状态等）
- 流水线完成后调用报告生成函数
- 使用 `json` 模块序列化报告数据
- 报告文件使用 UTF-8 编码写入

### 2.2 不包含范围（Out-of-Scope）

以下功能**不在**本 Sprint 范围内：

- **Web 界面** - 原 `spec.md` 中定义为 Sprint 3 功能，但本 Sprint 聚焦于核心引擎增强，Web 界面移至未来版本
- 远程 include（仅支持本地文件）
- 复杂的 cron 管理（如持久化上次运行时间、调度服务）
- 手动步骤的 Web UI 确认界面
- 步骤依赖跨阶段（仅限同一阶段内）
- 复杂的依赖解析策略（如条件依赖）
- 插件机制
- 分布式执行
- 用户认证
- 实时日志查看（Web 界面）
- Pipeline 配置可视化
- 制品过期策略
- 缓存机制
- 邮件/Slack 通知
- 步骤级别的 `if` 条件与 `depends_on` 的交互增强（本 Sprint 采用简单策略：条件不满足时不执行，依赖失败时跳过）
- Web 界面相关的 API（原 `spec.md` 定义的 `/api/runs` 等端点）

---

## 3. 技术规格引用

本 Sprint 的实现需严格遵循以下文档中的规格：

| 文档 | 引用章节 | 说明 |
|------|----------|------|
| `spec.md` | 第 1.1 节「主配置文件」 | trigger 和 include 字段定义 |
| `spec.md` | 第 6 节「Include 子流水线」 | include 路径解析和合并策略 |
| `spec.md` | 第 7 节「定时触发」 | cron 格式支持和配置位置 |
| `spec.md` | 第 2.2 节「条件执行」 | 条件执行评估（与 depends_on 交互） |
| `design-direction.md` | 第 2.2 节「项目结构」 | 模块结构（include.py、trigger.py、reporter.py） |
| `design-direction.md` | 第 3.1 节「数据模型」 | 模型扩展（新增字段及类型定义） |
| `design-direction.md` | 第 6 节「Include 子流水线实现」 | include 加载流程 |
| `design-direction.md` | 第 7 节「Cron 触发实现」 | croniter 使用和触发服务 |

---

## 4. 实现任务清单

### 4.1 数据模型扩展（`mini_ci/models.py`）

在现有模型基础上新增字段，遵循 `design-direction.md` 第 3.1 节的定义并扩展：

```python
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


@dataclass
class Step:
    """
    Represents a single step in a pipeline stage.

    Attributes:
        name: The name of the step (required).
        cmd: The shell command to execute (required).
        workdir: The working directory for command execution (default: ".").
        env: Environment variables specific to this step (default: {}).
        if_condition: Condition for step execution (default: None, treated as "success()").
            Valid values: "success()", "failure()", "always()".
        timeout: Timeout for step execution (default: None, no timeout).
            Can be a number (seconds) or string like "300s", "5m", "1h".
        artifacts: Artifact collection configuration (default: None).
        allow_failure: If True, step failure doesn't affect pipeline result (default: False).
        when: When to execute this step (default: "always").
            Valid values: "always", "manual".
        depends_on: List of step names that this step depends on (default: []).
            Dependencies must be within the same stage.
    """

    name: str
    cmd: str
    workdir: str = "."
    env: Dict[str, str] = field(default_factory=dict)
    if_condition: Optional[str] = None
    timeout: Optional[str] = None
    artifacts: Optional['Artifacts'] = None
    allow_failure: bool = False  # NEW - Sprint 3
    when: str = "always"  # NEW - Sprint 3: "always" or "manual"
    depends_on: List[str] = field(default_factory=list)  # NEW - Sprint 3


@dataclass
class Stage:
    """
    Represents a stage in the pipeline, containing multiple steps.

    Attributes:
        name: The name of the stage (required).
        steps: List of Step objects to execute (required).
        parallel: Whether to execute steps in parallel (default: False).
        if_condition: Condition for stage execution (default: None).
    """

    name: str
    steps: List[Step]
    parallel: bool = False
    if_condition: Optional[str] = None


@dataclass
class Trigger:
    """
    Represents pipeline trigger configuration.

    Attributes:
        schedule: Cron expression or special string for scheduled execution.
    """

    schedule: str


@dataclass
class Pipeline:
    """
    Represents the entire CI/CD pipeline configuration.

    Attributes:
        name: Optional name of the pipeline.
        stages: List of Stage objects to execute.
        trigger: Optional trigger configuration for scheduled execution.
        include: List of file paths to include as sub-pipelines.
    """

    name: Optional[str] = None
    stages: List[Stage] = field(default_factory=list)
    trigger: Optional[Trigger] = None  # NEW - Sprint 3
    include: List[str] = field(default_factory=list)  # NEW - Sprint 3
```

### 4.2 模块结构

本 Sprint 遵循 `design-direction.md` 第 2.2 节的模块结构，创建新的功能模块：

```
mini_ci/
├── __init__.py          # 包初始化
├── __main__.py          # python -m mini_ci 入口
├── cli.py               # CLI 命令解析（run + validate + trigger 命令）
├── config.py            # 配置加载与解析（含 include 处理）
├── pipeline.py          # Pipeline 执行引擎（含 depends_on 解析）
├── models.py            # 数据模型（Step 新增字段）
├── logger.py            # 日志输出（含 manual/allow_failure 日志）
├── conditions.py        # 条件执行判断（Sprint 2）
├── artifacts.py         # Artifacts 收集（Sprint 2）
├── timeout.py           # 超时控制（Sprint 2）
├── include.py           # Include 子流水线（NEW - Sprint 3）
├── trigger.py           # Cron 触发（NEW - Sprint 3）
├── reporter.py          # 执行报告生成（NEW - Sprint 3）
└── utils.py             # 通用工具函数
```

### 4.3 Include 模块（`mini_ci/include.py`）

实现子流水线引用和合并逻辑：

```python
from pathlib import Path
from typing import List, Dict, Any, Set
import yaml
import logging

logger = logging.getLogger(__name__)

MAX_INCLUDE_DEPTH = 5  # 防止递归过深


def load_included_pipeline(file_path: Path, base_dir: Path, visited: Set[str], depth: int) -> List[Dict[str, Any]]:
    """
    Load a pipeline config from an include file and return its stages.

    Args:
        file_path: Path to the include file.
        base_dir: Base directory for resolving relative paths.
        visited: Set of visited file paths (for cycle detection).
        depth: Current recursion depth.

    Returns:
        List of stage dictionaries from the included file.

    Raises:
        FileNotFoundError: If include file does not exist.
        ValueError: If recursion depth exceeded or cycle detected.
    """
    if depth > MAX_INCLUDE_DEPTH:
        raise ValueError(f"Maximum include recursion depth ({MAX_INCLUDE_DEPTH}) exceeded")

    # Resolve absolute path
    abs_path = file_path if file_path.is_absolute() else base_dir / file_path
    abs_path = abs_path.resolve()

    # Cycle detection
    path_key = str(abs_path)
    if path_key in visited:
        raise ValueError(f"Circular include detected: {path_key}")
    visited.add(path_key)

    # Check file exists
    if not abs_path.exists():
        raise FileNotFoundError(f"Include file not found: {abs_path}")

    # Load YAML
    with open(abs_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    if not isinstance(config, dict):
        raise ValueError(f"Invalid config format in {abs_path}")

    # Get stages from included file
    stages = config.get('pipeline', {}).get('stages', [])

    # Process nested includes
    nested_includes = config.get('pipeline', {}).get('include', [])
    if nested_includes:
        nested_base = abs_path.parent
        nested_stages = []
        for include_path in nested_includes:
            nested_stages.extend(
                load_included_pipeline(
                    Path(include_path), nested_base, visited, depth + 1
                )
            )
        stages = nested_stages + stages  # Nested includes come first

    return stages


def merge_pipeline_config(main_config: Dict[str, Any], config_dir: Path) -> Dict[str, Any]:
    """
    Process include directives and merge stages into main config.

    Args:
        main_config: The main pipeline configuration dictionary.
        config_dir: Directory containing the main config file.

    Returns:
        Modified config with all stages merged.

    Raises:
        ValueError: If duplicate stage names found.
    """
    pipeline_config = main_config.get('pipeline', {})
    includes = pipeline_config.get('include', [])

    if not includes:
        return main_config

    # Load all included stages
    all_included_stages = []
    visited = set()

    for include_path in includes:
        included_stages = load_included_pipeline(
            Path(include_path), config_dir, visited, depth=1
        )
        all_included_stages.extend(included_stages)

    # Merge: included stages first, then main stages
    main_stages = pipeline_config.get('stages', [])
    merged_stages = all_included_stages + main_stages

    # Check for duplicate stage names
    stage_names = [s.get('name') for s in merged_stages if s.get('name')]
    if len(stage_names) != len(set(stage_names)):
        raise ValueError("Duplicate stage names found after include merge")

    # Update config
    pipeline_config['stages'] = merged_stages
    main_config['pipeline'] = pipeline_config

    return main_config
```

### 4.4 Trigger 模块（`mini_ci/trigger.py`）

实现 cron 触发逻辑：

```python
from croniter import croniter
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

# Special string mappings
SPECIAL_STRINGS = {
    '@daily': '0 0 * * *',
    '@midnight': '0 0 * * *',
    '@hourly': '0 * * * *',
    '@weekly': '0 0 * * 0',
    '@monthly': '0 0 1 * *',
    '@yearly': '0 0 1 1 *',
    '@annually': '0 0 1 1 *',
    '@reboot': '@reboot',  # Special handling required
}


def expand_special_string(schedule: str) -> str:
    """
    Expand special cron strings to standard cron expressions.

    Args:
        schedule: Cron expression or special string.

    Returns:
        Standard 5-field cron expression.
    """
    return SPECIAL_STRINGS.get(schedule.lower(), schedule)


def should_trigger(schedule: str) -> bool:
    """
    Check if the pipeline should trigger based on cron schedule.

    Args:
        schedule: Cron expression or special string.

    Returns:
        True if should trigger, False otherwise.
    """
    # Handle @reboot special case
    if schedule.lower() == '@reboot':
        return True  # Always trigger on reboot

    # Expand special strings
    cron_expr = expand_special_string(schedule)

    now = datetime.now()
    try:
        cron = croniter(cron_expr, now)
        next_run = cron.get_next(datetime)

        # Check if next run is within the past 1 minute
        # (handles the case where we just passed the trigger time)
        delta = (now - next_run).total_seconds()
        return -60 < delta < 0  # Next run is within the past minute
    except Exception as e:
        logger.error(f"Failed to parse cron expression '{schedule}': {e}")
        return False


def get_next_run_time(schedule: str) -> datetime:
    """
    Get the next scheduled run time.

    Args:
        schedule: Cron expression or special string.

    Returns:
        Datetime of next scheduled run.

    Raises:
        ValueError: If cron expression is invalid.
    """
    if schedule.lower() == '@reboot':
        raise ValueError("@reboot does not have a next run time")

    cron_expr = expand_special_string(schedule)
    now = datetime.now()
    cron = croniter(cron_expr, now)
    return cron.get_next(datetime)
```

### 4.5 步骤依赖解析（`mini_ci/pipeline.py` 扩展）

在 `pipeline.py` 中添加步骤依赖解析逻辑：

```python
from typing import List, Dict, Set, Optional
from mini_ci.models import Step, Stage, Pipeline


def validate_step_dependencies(steps: List[Step], stage_name: str) -> List[str]:
    """
    Validate step dependencies within a stage.

    Checks:
    - All referenced steps exist in the same stage
    - No circular dependencies

    Args:
        steps: List of Step objects in the stage.
        stage_name: Name of the stage (for error messages).

    Returns:
        List of validation error messages (empty if valid).
    """
    errors = []
    step_names = {step.name for step in steps}

    # Check all dependencies exist
    for step in steps:
        if step.depends_on:
            for dep in step.depends_on:
                if dep not in step_names:
                    errors.append(
                        f"[Stage '{stage_name}', Step '{step.name}'] "
                        f"Depends on unknown step: '{dep}'"
                    )

    # Check for circular dependencies using DFS
    if not errors:
        graph = {step.name: set(step.depends_on or []) for step in steps}
        visited = set()
        rec_stack = set()

        def has_cycle(name):
            visited.add(name)
            rec_stack.add(name)
            for dep in graph.get(name, []):
                if dep not in visited:
                    if has_cycle(dep):
                        return True
                elif dep in rec_stack:
                    return True
            rec_stack.remove(name)
            return False

        for step in steps:
            if step.name not in visited:
                if has_cycle(step.name):
                    errors.append(
                        f"[Stage '{stage_name}'] Circular dependency detected"
                    )
                    break

    return errors


def resolve_step_order(steps: List[Step]) -> List[Step]:
    """
    Resolve step execution order using topological sort.

    Args:
        steps: List of Step objects.

    Returns:
        Steps in execution order.

    Raises:
        ValueError: If circular dependency detected.
    """
    # Build adjacency list and in-degree count
    step_map = {step.name: step for step in steps}
    in_degree = {step.name: 0 for step in steps}
    dependents = {step.name: [] for step in steps}

    for step in steps:
        if step.depends_on:
            for dep in step.depends_on:
                if dep in step_map:
                    dependents[dep].append(step.name)
                    in_degree[step.name] += 1

    # Topological sort (Kahn's algorithm)
    queue = [name for name, deg in in_degree.items() if deg == 0]
    result = []

    while queue:
        current = queue.pop(0)
        result.append(step_map[current])

        for dependent in dependents[current]:
            in_degree[dependent] -= 1
            if in_degree[dependent] == 0:
                queue.append(dependent)

    if len(result) != len(steps):
        raise ValueError("Circular dependency detected among steps")

    return result
```

### 4.6 Manual 步骤处理（`mini_ci/pipeline.py` 扩展）

处理 `when: manual` 步骤：

```python
import os
import sys


def should_execute_manual_step(step_name: str) -> str:
    """
    Determine whether to execute a manual step.

    Returns:
        "execute" - Execute the step
        "skip" - Skip the step
        "prompt" - Prompt user for confirmation
    """
    # Check environment variables
    if os.environ.get('MINI_CI_SKIP_MANUAL', '').lower() == 'true':
        return "skip"
    if os.environ.get('MINI_CI_CONFIRM_MANUAL', '').lower() == 'true':
        return "execute"

    # Check if interactive
    if not sys.stdin.isatty():
        # Non-interactive environment, skip with warning
        return "skip"

    return "prompt"


def prompt_manual_step(step_name: str, stage_name: str) -> bool:
    """
    Prompt user for manual step confirmation.

    Returns:
        True if user confirms, False if user skips.
    """
    from mini_ci.logger import log

    log(stage_name, step_name,
        f"Manual step '{step_name}' requires confirmation.")

    while True:
        try:
            response = input(
                f"  Press Enter to continue, or type 'skip' to skip: "
            ).strip().lower()
            if response == 'skip':
                return False
            elif response == '':
                return True
            else:
                print("  Invalid input. Press Enter or type 'skip'.")
        except (EOFError, KeyboardInterrupt):
            return False
```

### 4.7 报告生成模块（`mini_ci/reporter.py`）

实现执行报告生成：

```python
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional


def get_report_dir() -> Path:
    """
    Get the directory for storing pipeline reports.

    Returns:
        Path to report directory (from MINI_CI_REPORT_DIR env or current directory).
    """
    import os
    env_dir = os.environ.get("MINI_CI_REPORT_DIR")
    if env_dir:
        return Path(env_dir)
    return Path.cwd()


def generate_report(pipeline_result: Dict[str, Any]) -> Path:
    """
    Generate pipeline execution report in JSON format.

    Args:
        pipeline_result: Dictionary containing pipeline execution results.
            Expected keys:
            - name: pipeline name
            - start_time: datetime
            - end_time: datetime
            - stages: list of stage results

    Returns:
        Path to the generated report file.
    """
    report = {
        "pipeline": {
            "name": pipeline_result.get("name", "unnamed"),
            "start_time": pipeline_result["start_time"].isoformat(),
            "end_time": pipeline_result["end_time"].isoformat(),
            "duration_seconds": (
                pipeline_result["end_time"] - pipeline_result["start_time"]
            ).total_seconds(),
            "status": pipeline_result.get("status", "unknown")
        },
        "stages": [],
        "summary": {
            "total_steps": 0,
            "successful": 0,
            "failed": 0,
            "failed_but_allowed": 0,
            "skipped": 0,
            "total_duration_seconds": 0
        }
    }

    summary = report["summary"]

    for stage_result in pipeline_result.get("stages", []):
        stage_report = {
            "name": stage_result["name"],
            "status": stage_result.get("status", "unknown"),
            "start_time": stage_result["start_time"].isoformat(),
            "end_time": stage_result["end_time"].isoformat(),
            "duration_seconds": (
                stage_result["end_time"] - stage_result["start_time"]
            ).total_seconds(),
            "steps": []
        }

        for step_result in stage_result.get("steps", []):
            step_report = {
                "name": step_result["name"],
                "status": _get_step_status(step_result),
                "start_time": step_result["start_time"].isoformat(),
                "end_time": step_result["end_time"].isoformat(),
                "duration_seconds": (
                    step_result["end_time"] - step_result["start_time"]
                ).total_seconds(),
                "returncode": step_result.get("returncode", -1),
                "allow_failure": step_result.get("allow_failure", False)
            }
            stage_report["steps"].append(step_report)

            # Update summary
            summary["total_steps"] += 1
            summary["total_duration_seconds"] += step_report["duration_seconds"]
            status = step_report["status"]
            if status == "success":
                summary["successful"] += 1
            elif status == "failed_but_allowed":
                summary["failed_but_allowed"] += 1
            elif status == "skipped":
                summary["skipped"] += 1
            else:
                summary["failed"] += 1

        report["stages"].append(stage_report)

    # Write report to file
    report_path = get_report_dir() / "pipeline-report.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    return report_path


def _get_step_status(step_result: Dict[str, Any]) -> str:
    """Determine step status string for report."""
    if step_result.get("skipped"):
        return "skipped"
    if step_result.get("returncode") == 0:
        return "success"
    if step_result.get("allow_failure"):
        return "failed_but_allowed"
    return "failed"
```

### 4.8 配置加载增强（`mini_ci/config.py`）

- [ ] 扩展 `_parse_step` 函数，解析新增字段：
  - `allow_failure` - 布尔值（默认 False）
  - `when` - 字符串（默认 "always"）
  - `depends_on` - 字符串列表（默认空列表）
- [ ] 扩展 `_parse_pipeline` 函数，解析新增字段：
  - `trigger` - 触发配置（转换为 `Trigger` 对象）
  - `include` - 字符串列表（默认空列表）
- [ ] 在处理配置前调用 `merge_pipeline_config` 处理 include
- [ ] 添加步骤依赖验证（调用 `validate_step_dependencies`）
- [ ] 验证 `when` 字段的合法值（"always" 或 "manual"）

新增函数签名：
```python
from mini_ci.include import merge_pipeline_config
from mini_ci.models import Trigger, Pipeline
from mini_ci.pipeline import validate_step_dependencies


def _parse_trigger(trigger_config: Dict[str, Any]) -> Optional[Trigger]:
    """Parse and validate trigger configuration."""
    if not trigger_config:
        return None
    return Trigger(schedule=trigger_config["schedule"])


def _parse_step(step_config: Dict[str, Any], stage_name: str, step_name: str) -> Step:
    """Parse step config with Sprint 3 new fields."""
    # ... existing parsing logic ...

    # NEW - Sprint 3 fields
    allow_failure = step_config.get("allow_failure", False)
    when = step_config.get("when", "always")
    depends_on = step_config.get("depends_on", [])

    # Validate when value
    if when not in ("always", "manual"):
        raise ValueError(
            f"[Stage '{stage_name}', Step '{step_name}'] "
            f"Invalid 'when' value: '{when}'. Must be 'always' or 'manual'."
        )

    # Validate depends_on
    if depends_on and not isinstance(depends_on, list):
        raise ValueError(
            f"[Stage '{stage_name}', Step '{step_name}'] "
            f"'depends_on' must be a list of step names."
        )

    return Step(
        name=step_name,
        cmd=step_config["cmd"],
        # ... other fields ...
        allow_failure=allow_failure,
        when=when,
        depends_on=depends_on
    )
```

### 4.9 CLI 增强（`mini_ci/cli.py`）

- [ ] 确保 `validate` 命令能验证 Sprint 3 新增字段
- [ ] 执行时正确处理 `allow_failure`、`when: manual`、`depends_on`
- [ ] 执行完成后生成报告（调用 `reporter.generate_report`）
- [ ] 根据 `allow_failure` 调整退出码逻辑

---

## 5. 验收标准

### 5.1 功能验收

| 编号 | 验收标准 | 验证方式 |
|------|----------|----------|
| AC-01 | `include` 字段正确加载子流水线 YAML 文件 | 集成测试 |
| AC-02 | Include 的 stages 合并到主流水线 stages 前面 | 集成测试 |
| AC-03 | Include 合并后检测并拒绝重复的 stage 名称 | 单元测试 |
| AC-04 | 支持嵌套 include（子流水线也包含 include） | 集成测试 |
| AC-05 | 检测并拒绝循环 include（A -> B -> A） | 单元测试 |
| AC-06 | Include 文件路径不存在时报错 | 单元测试 |
| AC-07 | `trigger.schedule` 支持标准 5 位 cron 表达式 | 单元测试 |
| AC-08 | `trigger.schedule` 支持特殊字符串（`@daily`、`@hourly` 等） | 单元测试 |
| AC-09 | `should_trigger` 函数在触发时间返回 True | 单元测试 |
| AC-10 | `allow_failure: true` 步骤失败不影响流水线结果 | 集成测试 |
| AC-11 | `allow_failure: true` 步骤在日志中标记为 allowed failure | 集成测试 |
| AC-12 | `allow_failure: false`（默认）步骤失败导致流水线失败 | 集成测试 |
| AC-13 | `when: manual` 步骤默认不自动执行，等待确认 | 集成测试 |
| AC-14 | `MINI_CI_SKIP_MANUAL=true` 时跳过所有 manual 步骤 | 集成测试 |
| AC-15 | `MINI_CI_CONFIRM_MANUAL=true` 时自动确认所有 manual 步骤 | 集成测试 |
| AC-16 | 非交互式环境中 manual 步骤默认跳过并警告 | 集成测试 |
| AC-17 | `depends_on` 正确解析步骤依赖顺序 | 集成测试 |
| AC-18 | `depends_on` 依赖的步骤失败时，当前步骤跳过 | 集成测试 |
| AC-19 | 检测并拒绝循环依赖（A 依赖 B，B 依赖 A） | 单元测试 |
| AC-20 | `depends_on` 引用不存在的步骤时报错 | 单元测试 |
| AC-21 | 执行完成后生成 `pipeline-report.json` 文件 | 集成测试 |
| AC-22 | 报告包含正确的流水线信息（名称、时间、状态） | 单元测试 |
| AC-23 | 报告包含每个步骤的详细执行信息 | 单元测试 |
| AC-24 | 报告包含正确的统计信息（成功、失败、跳过数） | 单元测试 |
| AC-25 | 可通过 `MINI_CI_REPORT_DIR` 环境变量自定义报告目录 | 集成测试 |
| AC-26 | `validate` 命令验证 Sprint 3 新增字段的有效性 | 单元测试 |
| AC-27 | 配置验证检测 `when` 字段非法值 | 单元测试 |
| AC-28 | 配置验证检测 `depends_on` 类型错误 | 单元测试 |

### 5.2 代码质量验收

| 编号 | 验收标准 |
|------|----------|
| QC-01 | 代码符合 PEP 8 规范 |
| QC-02 | 关键函数有完整的文档字符串（docstring），包含 Args、Returns、Raises |
| QC-03 | 核心功能有单元测试覆盖（目标覆盖率 > 80%） |
| QC-04 | 无硬编码路径或配置 |
| QC-05 | 使用 `pathlib.Path` 进行所有路径处理 |
| QC-06 | Include 处理使用递归但有深度限制（防止栈溢出） |
| QC-07 | Cron 触发使用可靠的 `croniter` 库 |
| QC-08 | 错误处理完善，验证错误提供清晰的位置信息 |
| QC-09 | 遵循 `design-direction.md` 的模块结构（include.py、trigger.py、reporter.py） |
| QC-10 | Manual 步骤处理考虑非交互式环境 |

### 5.3 跨平台验收

| 编号 | 验收标准 |
|------|----------|
| PC-01 | Include 子流水线在 Windows 上正常工作 |
| PC-02 | Include 子流水线在 Linux/macOS 上正常工作 |
| PC-03 | Cron 触发在所有平台上正确解析 |
| PC-04 | Manual 步骤提示在所有平台上正确显示 |
| PC-05 | 报告生成在所有平台上输出正确的 JSON 格式 |
| PC-06 | 路径处理在所有平台上使用正确的分隔符 |
| PC-07 | 环境变量读取在所有平台上正常工作 |
| PC-08 | `pipeline-report.json` 在所有平台上正确生成 |

---

## 6. 交付物

### 6.1 代码文件

```
mini_ci/
├── __init__.py          # 包初始化
├── __main__.py          # python -m mini_ci 入口
├── cli.py               # CLI 命令解析（含 trigger 支持）
├── config.py            # 配置加载与解析（含 include 处理）
├── pipeline.py          # Pipeline 执行引擎（含 depends_on 解析）
├── models.py            # 数据模型（Step 新增字段）
├── logger.py            # 日志输出（含 manual/allow_failure 日志）
├── conditions.py        # 条件执行判断（Sprint 2）
├── artifacts.py         # Artifacts 收集（Sprint 2）
├── timeout.py           # 超时控制（Sprint 2）
├── include.py           # Include 子流水线（NEW - Sprint 3）
├── trigger.py           # Cron 触发（NEW - Sprint 3）
├── reporter.py          # 执行报告生成（NEW - Sprint 3）
└── utils.py             # 工具函数
```

### 6.2 配置文件示例

`examples/sprint-03-example.yml` - 用于测试 Sprint 3 功能的配置示例：

```yaml
pipeline:
  name: sprint-03-test
  trigger:
    schedule: "0 2 * * *"  # 每天凌晨 2 点

  include:
    - ./examples/includes/build-steps.yml

  stages:
    - name: test
      parallel: true
      steps:
        - name: unit-test
          cmd: echo "Running unit tests..."
          timeout: 60

        - name: integration-test
          cmd: echo "Running integration tests..."
          depends_on: [unit-test]
          allow_failure: true

        - name: manual-approval
          cmd: echo "Approved!"
          when: manual

    - name: deploy
      steps:
        - name: deploy-staging
          cmd: echo "Deploying to staging..."
          when: manual

        - name: deploy-prod
          cmd: echo "Deploying to production..."
          depends_on: [deploy-staging]
          when: manual
```

子流水线示例（`examples/includes/build-steps.yml`）：
```yaml
pipeline:
  stages:
    - name: build
      steps:
        - name: compile
          cmd: echo "Compiling..." && mkdir -p dist && touch dist/app.bin
          artifacts:
            paths:
              - dist/

        - name: lint
          cmd: echo "Linting..."
          allow_failure: true
```

### 6.3 测试文件

```
tests/
├── __init__.py
├── test_models.py       # 数据模型测试（含 Sprint 3 新字段）
├── test_config.py       # 配置加载测试（含 include 验证）
├── test_pipeline.py     # 执行引擎测试（含 depends_on）
├── test_logger.py       # 日志输出测试
├── test_validate.py     # validate 命令测试
├── test_conditions.py   # 条件执行测试
├── test_artifacts.py    # 制品收集测试
├── test_timeout.py      # 超时控制测试
├── test_include.py      # Include 子流水线测试（NEW - Sprint 3）
├── test_trigger.py      # Cron 触发测试（NEW - Sprint 3）
├── test_reporter.py     # 报告生成测试（NEW - Sprint 3）
└── test_manual.py       # Manual 步骤测试（NEW - Sprint 3）
```

### 6.4 文档

- 代码文档字符串（docstring）
- 必要时添加代码注释
- `examples/sprint-03-example.yml` 使用示例
- `examples/includes/` 子流水线示例

---

## 7. 依赖项

### 7.1 Python 包依赖

| 包名 | 版本要求 | 用途 |
|------|----------|------|
| PyYAML | >= 5.0 | YAML 配置文件解析 |
| croniter | >= 1.0 | Cron 表达式解析（NEW - Sprint 3） |

### 7.2 标准库依赖

- `argparse` - CLI 参数解析
- `subprocess` - Shell 命令执行
- `concurrent.futures` - 线程池（并行执行）
- `datetime` - 时间戳生成
- `pathlib` - 路径处理
- `os` - 环境变量操作
- `sys` - 退出码设置
- `shutil` - 文件和目录复制（制品收集）
- `threading` - 计时器（超时控制）
- `time` - 时间相关操作
- `glob` - 通配符路径匹配
- `re` - 正则表达式（超时解析）
- `json` - 报告生成（NEW - Sprint 3）
- `typing` - 类型提示

---

## 8. 风险与假设

### 8.1 风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| Include 循环引用导致无限递归 | 程序崩溃 | 实现循环检测和深度限制（MAX_INCLUDE_DEPTH = 5） |
| Cron 表达式解析错误 | 定时触发失败 | 使用成熟的 `croniter` 库，添加充分的错误处理 |
| 步骤依赖循环导致死锁 | 流水线卡住 | 在配置验证阶段检测循环依赖，拒绝无效配置 |
| Manual 步骤在非交互式环境卡住 | CI/CD 环境流水线挂起 | 检测 TTY，非交互式环境默认跳过并警告 |
| 报告生成失败影响流水线结果 | 流水线执行成功但报告失败 | 报告生成失败不影响流水线结果，仅输出警告 |
| 依赖解析复杂度高 | 并行步骤的依赖解析可能出错 | 使用成熟的拓扑排序算法，充分测试 |
| allow_failure 与条件执行交互复杂 | 执行结果判断错误 | 明确优先级：条件不满足 -> 跳过；依赖失败 -> 跳过；执行失败 + allow_failure -> 标记但继续 |

### 8.2 假设

- Sprint 1 和 Sprint 2 的功能已正确实现并测试
- `croniter` 库能可靠解析所有标准 cron 表达式和特殊字符串
- 步骤依赖仅限于同一阶段内，不需要跨阶段依赖
- 报告生成是辅助功能，失败不影响流水线执行结果
- 手动步骤的环境变量控制足以满足 CI/CD 环境需求
- Include 的递归深度 5 层足够实际使用
- JSON 格式的报告足以满足基本的报告需求

---

## 9. 完成定义（Definition of Done）

Sprint 3 被视为完成，当且仅当：

1. 所有代码文件已创建/修改并实现上述功能，包括新增的独立模块（include.py、trigger.py、reporter.py）
2. 所有验收标准（AC-01 至 AC-28）已通过验证
3. 代码质量验收（QC-01 至 QC-10）已满足
4. 跨平台验收（PC-01 至 PC-08）已验证
5. 所有测试已通过（单元测试 + 集成测试）
6. `python -m mini_ci validate --config examples/sprint-03-example.yml` 能正确验证配置
7. `python -m mini_ci run --config examples/sprint-03-example.yml` 能正确执行并演示所有新功能
8. Include 子流水线正确合并 stages
9. Cron 触发配置正确解析
10. `allow_failure` 和 `when: manual` 正确工作
11. `depends_on` 正确解析步骤依赖
12. 执行完成后生成 `pipeline-report.json`
13. 代码覆盖率 > 80%

---

## 10. 合同签署

| 角色 | 姓名/标识 | 日期 | 签名 |
|------|----------|------|------|
| 起草人 | Generator Draft Contract Agent | 2026-04-25 | |
| 审核人 | - | - | |
| 批准人 | - | - | |

---

## 附录：参考配置示例

### A.1 Include 子流水线完整示例

主配置文件（`.ci-pipeline.yml`）：
```yaml
pipeline:
  name: main-with-includes
  include:
    - ./ci/build.yml
    - ./ci/test.yml
  stages:
    - name: deploy
      steps:
        - name: deploy
          cmd: ./deploy.sh
```

子配置文件（`./ci/build.yml`）：
```yaml
pipeline:
  stages:
    - name: build
      steps:
        - name: compile
          cmd: make build
        - name: package
          cmd: make package
          depends_on: [compile]
```

子配置文件（`./ci/test.yml`）：
```yaml
pipeline:
  stages:
    - name: test
      parallel: true
      steps:
        - name: unit-test
          cmd: pytest tests/unit
        - name: integration-test
          cmd: pytest tests/integration
```

合并后的执行顺序：`build -> test -> deploy`

### A.2 Cron 触发示例

```yaml
pipeline:
  name: nightly-build
  trigger:
    schedule: "0 2 * * *"  # 每天凌晨 2 点
  stages:
    - name: build
      steps:
        - name: nightly-build
          cmd: make clean && make build
          timeout: 1h
```

特殊字符串示例：
```yaml
pipeline:
  name: hourly-check
  trigger:
    schedule: "@hourly"  # 每小时
  stages:
    - name: check
      steps:
        - name: health-check
          cmd: ./health-check.sh
```

### A.3 allow_failure 示例

```yaml
pipeline:
  name: build-with-optional-tests
  stages:
    - name: build
      steps:
        - name: compile
          cmd: make build

    - name: test
      steps:
        - name: critical-tests
          cmd: pytest tests/critical

        - name: experimental-tests
          cmd: pytest tests/experimental
          allow_failure: true  # 失败不影响流水线

        - name: coverage-report
          cmd: coverage report
          # 即使 experimental-tests 失败，也会执行（因为 allow_failure）
```

### A.4 when: manual 示例

```yaml
pipeline:
  name: deployment-pipeline
  stages:
    - name: build
      steps:
        - name: build
          cmd: make build

    - name: deploy-staging
      steps:
        - name: deploy
          cmd: ./deploy-staging.sh
          when: manual  # 需要手动确认

    - name: deploy-production
      steps:
        - name: confirm
          cmd: echo "Confirming production deployment..."
          when: manual

        - name: deploy
          cmd: ./deploy-prod.sh
          depends_on: [confirm]
          when: manual
```

环境变量使用：
```bash
# 跳过所有手动步骤
export MINI_CI_SKIP_MANUAL=true
python -m mini_ci run --config pipeline.yml

# 自动确认所有手动步骤
export MINI_CI_CONFIRM_MANUAL=true
python -m mini_ci run --config pipeline.yml
```

### A.5 depends_on 示例

```yaml
pipeline:
  name: build-and-test
  stages:
    - name: build
      steps:
        - name: compile
          cmd: make build

        - name: lint
          cmd: pylint src/
          allow_failure: true

    - name: test
      steps:
        - name: unit-test
          cmd: pytest tests/unit
          depends_on: [compile]  # 等待 compile 完成

        - name: integration-test
          cmd: pytest tests/integration
          depends_on: [unit-test]  # 等待 unit-test 完成

        - name: e2e-test
          cmd: pytest tests/e2e
          depends_on: [integration-test]
          allow_failure: true  # 即使失败也不影响
```

### A.6 报告输出示例

执行完成后生成的 `pipeline-report.json`：
```json
{
  "pipeline": {
    "name": "build-and-test",
    "start_time": "2026-04-25T10:00:00",
    "end_time": "2026-04-25T10:15:30",
    "duration_seconds": 930,
    "status": "success"
  },
  "stages": [
    {
      "name": "build",
      "status": "success",
      "start_time": "2026-04-25T10:00:00",
      "end_time": "2026-04-25T10:05:00",
      "duration_seconds": 300,
      "steps": [
        {
          "name": "compile",
          "status": "success",
          "start_time": "2026-04-25T10:00:00",
          "end_time": "2026-04-25T10:05:00",
          "duration_seconds": 300,
          "returncode": 0,
          "allow_failure": false
        },
        {
          "name": "lint",
          "status": "failed_but_allowed",
          "start_time": "2026-04-25T10:00:00",
          "end_time": "2026-04-25T10:02:00",
          "duration_seconds": 120,
          "returncode": 1,
          "allow_failure": true
        }
      ]
    }
  ],
  "summary": {
    "total_steps": 5,
    "successful": 4,
    "failed": 0,
    "failed_but_allowed": 1,
    "skipped": 0,
    "total_duration_seconds": 930
  }
}
```

### A.7 完整综合示例

```yaml
pipeline:
  name: comprehensive-pipeline
  trigger:
    schedule: "0 1 * * 1-5"  # 工作日每天凌晨 1 点

  include:
    - ./ci/setup.yml

  stages:
    - name: build
      steps:
        - name: compile
          cmd: make build
          timeout: 10m

        - name: package
          cmd: make package
          depends_on: [compile]
          artifacts:
            paths:
              - dist/

    - name: test
      parallel: true
      steps:
        - name: unit-test
          cmd: pytest tests/unit
          depends_on: [compile]

        - name: lint
          cmd: pylint src/
          allow_failure: true

        - name: security-scan
          cmd: bandit -r src/
          when: manual
          allow_failure: true

    - name: deploy-staging
      steps:
        - name: deploy
          cmd: ./deploy-staging.sh
          when: manual
          depends_on: [compile]

    - name: deploy-prod
      steps:
        - name: approve
          cmd: echo "Approving production deployment"
          when: manual

        - name: deploy
          cmd: ./deploy-prod.sh
          depends_on: [approve]
          when: manual
```
