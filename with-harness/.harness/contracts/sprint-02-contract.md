# Sprint 2 Contract: 条件执行与增强功能

## 元信息

| 项目 | 值 |
|------|-----|
| Sprint 编号 | 2 |
| Sprint 名称 | 条件执行与增强功能 |
| 所属项目 | 微型 CI/CD 流水线引擎 |
| 包名/模块名 | `mini_ci` |
| Python 版本要求 | 3.9+ |
| 合同起草日期 | 2026-04-25 |
| 合同状态 | DRAFT (REVISED) |
| 依赖 Sprint | Sprint 1（核心执行引擎） |

---

## 1. Sprint 目标

在 Sprint 1 核心执行引擎的基础上，增强流水线的灵活性和健壮性。实现条件执行控制、步骤超时管理、制品收集功能，增强配置验证能力，并提供专用的配置验证命令行工具。

---

## 2. 范围界定

### 2.1 包含范围（In-Scope）

本 Sprint 需实现以下功能：

#### 2.1.1 条件执行支持

允许步骤根据前置执行结果决定是否执行：

- `if: success()` - 仅当前置步骤成功时执行（**默认行为**）
- `if: failure()` - 当前置步骤失败时也执行（用于清理、通知等）
- `if: always()` - 无论前置结果如何都执行

条件执行的评估依据：
- 评估粒度：整个 pipeline 级别（任一步骤失败则认为 failure）
- 对于串行步骤：评估同阶段内前一个步骤的执行结果
- 对于并行步骤：评估同阶段内所有并行步骤的执行结果（任一失败则视为失败）
- 对于阶段的首个步骤：评估整个前一阶段的执行结果

配置示例：
```yaml
pipeline:
  name: conditional-execution-demo
  stages:
    - name: build
      steps:
        - name: compile
          cmd: make build

    - name: test
      steps:
        - name: run-tests
          cmd: make test
          if: success()  # 仅 build 阶段成功时执行

    - name: notify
      steps:
        - name: notify-failure
          cmd: echo "Build or test failed!"
          if: failure()  # 前置阶段失败时执行

    - name: cleanup
      steps:
        - name: clean
          cmd: make clean
          if: always()  # 无论如何都执行
```

#### 2.1.2 步骤超时控制

为步骤添加超时限制，防止步骤无限期运行：

- 新增 `timeout` 字段（可选）
- 类型：`string` 或 `number`（数字）
- 支持的格式（参考 `spec.md` 第 110 行和第 2.4 节）：
  - `300` 或 `300s` - 300 秒
  - `5m` - 5 分钟（300 秒）
  - `1h` - 1 小时（3600 秒）
- 默认值：无超时（None）
- 超时发生时：终止步骤进程，标记为失败（returncode 为 -1）

配置示例：
```yaml
stages:
  - name: test
    steps:
      - name: long-running-test
        cmd: make slow-tests
        timeout: 300    # 数字格式，5 分钟

      - name: another-test
        cmd: make other-tests
        timeout: 5m      # 字符串格式，5 分钟

      - name: hourly-test
        cmd: make big-tests
        timeout: 1h      # 字符串格式，1 小时
```

实现要点：
- 使用 `subprocess.run` 的 `timeout` 参数或 `threading.Timer`
- 超时后需要终止进程及其子进程
- 记录超时事件到日志
- 必须实现 `parse_timeout` 函数解析超时字符串（参考 `design-direction.md` 第 194-212 行）

#### 2.1.3 制品收集（Artifacts）

支持收集步骤执行后产生的文件或目录：

- 在步骤级别配置 `artifacts` 字段
- `artifacts.paths` - 要收集的文件/目录路径列表（相对于 workdir）
- 收集时机：步骤成功完成后执行（制品收集失败不影响步骤执行结果）
- 收集方式：复制到指定输出目录
- 制品存储路径结构：`artifacts/{stage_name}/{step_name}/`（参考 `spec.md` 第 214 行）

配置示例：
```yaml
stages:
  - name: build
    steps:
      - name: compile
        cmd: make build
        artifacts:
          paths:
            - dist/
            - build/output.bin
            - "*.log"  # 支持通配符
```

制品存储结构示例：
```
artifacts/
├── build/
│   └── compile/
│       ├── dist/
│       │   └── app.bin
│       └── build/
│           └── output.bin
└── test/
    └── run-tests/
        └── results.xml
```

实现要点：
- 使用 `shutil.copytree` 和 `shutil.copy2` 进行文件复制
- 支持 `pathlib.Path` 的 glob 模式匹配
- 保留原始目录结构
- 制品根目录可通过环境变量 `MINI_CI_ARTIFACTS_DIR` 配置
- 制品收集失败处理策略：
  - 如果文件不存在：跳过，输出警告日志
  - 如果复制失败（权限、文件锁等）：输出错误日志，但不影响步骤执行结果
  - 如果目标路径已存在：覆盖

#### 2.1.4 增强配置验证

对 `.ci-pipeline.yml` 进行严格校验：

**必填字段检查：**
- `pipeline.stages` 必须存在且非空
- 每个 `stage.name` 必须唯一
- 每个 `stage.steps` 必须存在且非空
- 每个 `step.name` 必须唯一（在同阶段内）
- 每个 `step.cmd` 必须存在

**类型检查：**
- `pipeline.name` - `str` 或 `None`
- `stage.name` - `str`
- `stage.parallel` - `bool`
- `stage.steps` - `list`
- `step.name` - `str`
- `step.cmd` - `str`
- `step.workdir` - `str`
- `step.env` - `dict`
- `step.if` - `str`，值必须是 `success()`、`failure()`、`always()` 之一
- `step.timeout` - `str` 或 `int/float`，必须可解析为合法超时格式
- `step.artifacts` - `dict`（可选）
- `step.artifacts.paths` - `list`，元素必须为 `str`

**新增字段验证（Sprint 2）：**
- `step.if` - 条件执行表达式
- `step.timeout` - 超时格式（使用 `parse_timeout` 验证）
- `step.artifacts` - 制品配置

验证错误格式：
```
Validation Error: [Stage 'build', Step 'compile'] Invalid field 'timeout': must be a positive number or valid format (e.g., '300s', '5m', '1h')
Validation Error: [Stage 'test'] Step name 'run' is not unique within stage
```

#### 2.1.5 `validate` 子命令

实现 CLI 的 `validate` 子命令，用于验证配置文件：

- 命令格式：`python -m mini_ci validate [--config <path>]`
- 功能：
  - 加载并验证配置文件
  - 输出验证结果（成功/失败）
  - 失败时输出详细错误信息
  - 返回退出码（0=有效，1=无效）

实现要点：
- 增强 `load_config` 函数，使其不仅解析配置，还进行完整验证
- 新增专门的验证函数 `validate_config(pipeline: Pipeline) -> List[str]`
- 返回验证错误列表（空列表表示无错误）

CLI 输出示例：
```
$ python -m mini_ci validate --config .ci-pipeline.yml
Configuration file '.ci-pipeline.yml' is valid.

$ python -m mini_ci validate --config bad-config.yml
Validation failed with 2 error(s):
  - [Stage 'build'] 'steps' must be a non-empty list
  - [Stage 'test', Step 'compile'] Invalid field 'timeout': must be a valid format (e.g., '300s', '5m', '1h')
```

### 2.2 不包含范围（Out-of-Scope）

以下功能**不在**本 Sprint 范围内：

- Include 子流水线 - Sprint 3
- 定时触发（Cron）- Sprint 3
- Web 界面 - Sprint 3
- 插件机制
- 远程 include
- 制品上传到远程存储
- 制品过期策略
- 缓存机制
- 条件执行中的复杂表达式（仅支持 `success()`、`failure()`、`always()`）
- 步骤依赖关系（除条件执行外）
- **阶段级别条件执行** - 虽然 `spec.md` 定义了阶段级别 `if` 字段，但本 Sprint 仅实现步骤级别的条件执行。阶段级别条件执行将在后续 Sprint 中实现。

---

## 3. 技术规格引用

本 Sprint 的实现需严格遵循以下文档中的规格：

| 文档 | 引用章节 | 说明 |
|------|----------|------|
| `spec.md` | 第 1 节「配置文件格式」 | YAML 配置结构定义（含新字段） |
| `spec.md` | 第 2.2 节「条件执行」 | if 条件执行规则 |
| `spec.md` | 第 2.4 节「超时控制」 | timeout 行为定义和支持格式 |
| `spec.md` | 第 2.5 节「制品收集」 | artifacts 行为定义和存储位置 |
| `spec.md` | 第 4 节「配置验证」 | 验证规则 |
| `design-direction.md` | 第 2.2 节「项目结构」 | 模块结构（conditions.py、artifacts.py、timeout.py） |
| `design-direction.md` | 第 3.1 节「数据模型」 | 模型扩展（新增字段及类型定义） |
| `design-direction.md` | 第 3.3 节「执行引擎」 | 条件执行和超时实现 |
| `design-direction.md` | 第 3.5 节「制品处理」 | artifacts 实现要点 |
| `design-direction.md` | 第 3.5 节「超时控制」 | `parse_timeout` 函数实现 |

---

## 4. 实现任务清单

### 4.1 数据模型扩展（`mini_ci/models.py`）

在现有模型基础上新增字段，遵循 `design-direction.md` 第 3.1 节的定义：

```python
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

@dataclass
class Artifacts:
    """
    Represents artifact collection configuration for a step.

    Attributes:
        paths: List of file/directory paths to collect (supports glob patterns).
    """
    paths: List[str]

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
    """

    name: str
    cmd: str
    workdir: str = "."
    env: Dict[str, str] = field(default_factory=dict)
    if_condition: Optional[str] = None  # 默认 None，执行时视为 "success()"
    timeout: Optional[str] = None       # 字符串格式，支持 "300s", "5m", "1h" 或数字
    artifacts: Optional[Artifacts] = None  # 制品收集配置

@dataclass
class Stage:
    """
    Represents a stage in the pipeline, containing multiple steps.

    Attributes:
        name: The name of the stage (required).
        steps: List of Step objects to execute (required).
        parallel: Whether to execute steps in parallel (default: False).
        if_condition: Condition for stage execution (default: None).
            Note: Stage-level condition execution is NOT implemented in Sprint 2.
    """

    name: str
    steps: List[Step]
    parallel: bool = False
    if_condition: Optional[str] = None  # Sprint 2 不实现阶段级别条件执行

@dataclass
class Pipeline:
    """
    Represents the entire CI/CD pipeline configuration.

    Attributes:
        name: Optional name of the pipeline.
        stages: List of Stage objects to execute.
    """

    name: Optional[str] = None
    stages: List[Stage] = field(default_factory=list)
```

### 4.2 模块结构

本 Sprint 遵循 `design-direction.md` 第 2.2 节的模块结构，创建独立的功能模块：

```
mini_ci/
├── __init__.py          # 包初始化
├── __main__.py          # python -m mini_ci 入口
├── cli.py               # CLI 命令解析（run + validate 命令）
├── config.py            # 配置加载与解析（含增强验证）
├── pipeline.py          # Pipeline 执行引擎（主流程控制）
├── models.py            # 数据模型（Step、Stage、Pipeline、Artifacts）
├── logger.py            # 日志输出
├── conditions.py        # 条件执行判断（NEW - Sprint 2）
├── artifacts.py         # Artifacts 收集（NEW - Sprint 2）
├── timeout.py           # 超时控制（NEW - Sprint 2）
└── utils.py             # 通用工具函数
```

### 4.3 条件执行模块（`mini_ci/conditions.py`）

实现条件执行评估逻辑：

```python
def evaluate_condition(if_condition: Optional[str], pipeline_state: dict) -> bool:
    """
    Evaluate whether a step should run based on the condition.

    Args:
        if_condition: The condition string ("success()", "failure()", "always()").
                      If None, defaults to "success()".
        pipeline_state: Dict with pipeline execution state.
            Expected keys: 'success' (bool), 'status' (str: "success"/"failure").

    Returns:
        True if the step should execute, False otherwise.
    """
    if if_condition is None:
        if_condition = "success()"

    if if_condition == "success()":
        return pipeline_state.get("success", False)
    elif if_condition == "failure()":
        return not pipeline_state.get("success", False)
    elif if_condition == "always()":
        return True
    return False
```

### 4.4 超时控制模块（`mini_ci/timeout.py`）

实现超时解析和控制逻辑（参考 `design-direction.md` 第 194-212 行）：

```python
import re
from typing import Union, Optional

def parse_timeout(timeout_input: Optional[Union[str, int, float]]) -> Optional[int]:
    """
    Parse timeout input and return timeout in seconds.

    Supported formats:
    - 300 (int/float) -> 300 seconds
    - "300" or "300s" -> 300 seconds
    - "5m" -> 5 minutes = 300 seconds
    - "1h" -> 1 hour = 3600 seconds

    Args:
        timeout_input: Timeout value as string or number.

    Returns:
        Timeout in seconds as integer, or None if timeout_input is None.

    Raises:
        ValueError: If timeout format is invalid.
    """
    if timeout_input is None:
        return None

    # If already a number
    if isinstance(timeout_input, (int, float)):
        if timeout_input <= 0:
            raise ValueError(f"Timeout must be positive, got {timeout_input}")
        return int(timeout_input)

    # Convert to string and parse
    timeout_str = str(timeout_input)
    match = re.match(r'^(\d+)(s|m|h)?$', timeout_str)
    if not match:
        raise ValueError(f"Invalid timeout format: {timeout_str}. Use formats like 300, '300s', '5m', '1h'")

    value = int(match.group(1))
    unit = match.group(2) or 's'

    if unit == 's':
        return value
    elif unit == 'm':
        return value * 60
    elif unit == 'h':
        return value * 3600

    return value
```

### 4.5 制品收集模块（`mini_ci/artifacts.py`）

实现制品收集逻辑（参考 `design-direction.md` 第 3.6 节）：

```python
from pathlib import Path
import shutil
import logging

logger = logging.getLogger(__name__)

def get_artifacts_base_dir() -> Path:
    """
    Get the base artifacts directory.

    Returns:
        Path to artifacts directory (from MINI_CI_ARTIFACTS_DIR env or default).
    """
    import os
    env_dir = os.environ.get("MINI_CI_ARTIFACTS_DIR")
    if env_dir:
        return Path(env_dir)
    return Path.cwd() / "artifacts"

def get_artifact_path(stage_name: str, step_name: str) -> Path:
    """
    Get the artifact storage path for a specific step.

    Args:
        stage_name: Name of the parent stage.
        step_name: Name of the step.

    Returns:
        Path in format: artifacts/{stage_name}/{step_name}/
    """
    return get_artifacts_base_dir() / stage_name / step_name

def collect_artifacts(step, stage_name: str, workdir: Path) -> None:
    """
    Collect artifacts after a successful step execution.

    Args:
        step: The Step object with artifact configuration.
        stage_name: Name of the parent stage.
        workdir: The working directory for resolving relative paths.
    """
    if step.artifacts is None:
        return

    artifact_dir = get_artifact_path(stage_name, step.name)
    artifact_dir.mkdir(parents=True, exist_ok=True)

    for path_pattern in step.artifacts.paths:
        try:
            # Resolve glob patterns
            src_pattern = Path(workdir) / path_pattern
            matched_paths = list(Path(workdir).glob(path_pattern))

            if not matched_paths:
                logger.warning(f"Artifact pattern '{path_pattern}' did not match any files")
                continue

            for src in matched_paths:
                if not src.exists():
                    logger.warning(f"Artifact path does not exist: {src}")
                    continue

                try:
                    if src.is_dir():
                        dest = artifact_dir / src.name
                        if dest.exists():
                            shutil.rmtree(dest)
                        shutil.copytree(src, dest)
                        logger.info(f"Artifact collected: {src} -> {dest}")
                    else:
                        shutil.copy2(src, artifact_dir / src.name)
                        logger.info(f"Artifact collected: {src} -> {artifact_dir / src.name}")
                except (PermissionError, OSError) as e:
                    logger.error(f"Failed to collect artifact {src}: {e}")
                    # Continue collecting other artifacts, don't fail the step
        except Exception as e:
            logger.error(f"Error processing artifact pattern '{path_pattern}': {e}")
```

### 4.6 配置加载增强（`mini_ci/config.py`）

- [ ] 扩展 `_parse_step` 函数，解析新增字段：
  - `if_condition` - 条件执行表达式（默认 None）
  - `timeout` - 超时（字符串或数字格式，使用 `parse_timeout` 验证）
  - `artifacts` - 制品配置（转换为 `Artifacts` 对象）
- [ ] 实现 `_validate_pipeline` 函数，进行完整配置验证
- [ ] 添加步骤名称唯一性检查（同阶段内）
- [ ] 添加阶段名称唯一性检查
- [ ] 验证 `if` 字段的合法值
- [ ] 验证 `timeout` 格式（使用 `parse_timeout` 函数）
- [ ] 验证 `artifacts.paths` 为字符串列表

新增函数签名：
```python
from mini_ci.timeout import parse_timeout
from mini_ci.artifacts import get_artifact_path

def validate_config(pipeline: Pipeline) -> List[str]:
    """
    Validate a Pipeline object and return a list of validation errors.

    Args:
        pipeline: The Pipeline object to validate.

    Returns:
        List of error messages (empty if valid).
    """
    ...

def _parse_if_condition(step_config: Dict[str, Any], stage_name: str, step_name: str) -> Optional[str]:
    """Parse and validate the 'if' condition field."""
    ...

def _parse_timeout(step_config: Dict[str, Any], stage_name: str, step_name: str) -> Optional[str]:
    """Parse and validate the 'timeout' field. Returns the timeout as string."""
    ...

def _parse_artifacts(step_config: Dict[str, Any], stage_name: str, step_name: str) -> Optional[Artifacts]:
    """Parse and validate the 'artifacts' field."""
    ...
```

### 4.7 执行引擎增强（`mini_ci/pipeline.py`）

- [ ] 实现条件执行评估（调用 `conditions.evaluate_condition`）
- [ ] 修改 `execute_step` 函数，支持条件检查和超时
- [ ] 修改 `execute_stage_sequential` 和 `execute_stage_parallel`，传递执行结果用于条件评估
- [ ] 实现超时控制：使用 `timeout.execute_step_with_timeout` 或 `subprocess.run` 的 `timeout` 参数
- [ ] 实现制品收集调用（调用 `artifacts.collect_artifacts`）
- [ ] 在步骤成功后调用制品收集（如果配置了）

新增/修改函数签名：
```python
from mini_ci.conditions import evaluate_condition
from mini_ci.artifacts import collect_artifacts
from mini_ci.timeout import parse_timeout

def execute_step(step: Step, stage_name: str, pipeline_state: dict) -> Dict[str, Any]:
    """
    Execute a single step with condition checking and timeout support.

    Args:
        step: The Step object to execute.
        stage_name: Name of the parent stage.
        pipeline_state: Current pipeline state for condition evaluation.

    Returns:
        Dictionary containing execution result with keys:
        - name: step name
        - stage_name: parent stage name
        - returncode: process exit code
        - stdout: captured stdout
        - stderr: captured stderr
        - skipped: whether the step was skipped due to condition
        - timed_out: whether the step timed out
    """
    # Check condition first
    if not evaluate_condition(step.if_condition, pipeline_state):
        logger.info(f"Step '{step.name}' skipped due to condition: {step.if_condition or 'success()'}")
        return {
            'name': step.name,
            'stage_name': stage_name,
            'skipped': True,
            'success': True,  # Skipped steps don't affect success
            'returncode': 0,
            'timed_out': False
        }

    # Execute with timeout
    timeout_seconds = parse_timeout(step.timeout) if step.timeout else None
    ...

def aggregate_stage_result(step_results: List[Dict]) -> Dict[str, Any]:
    """
    Aggregate results of all steps in a stage (for parallel execution).

    For parallel stages, the overall result is:
    - success: True only if ALL steps succeeded
    - returncode: 0 if ALL succeeded, otherwise first non-zero returncode
    - timed_out: True if ANY step timed out

    Args:
        step_results: List of step result dictionaries.

    Returns:
        Aggregated result dictionary.
    """
    all_success = all(r.get('success', False) for r in step_results)
    any_timed_out = any(r.get('timed_out', False) for r in step_results)

    return {
        'success': all_success,
        'returncode': 0 if all_success else 1,
        'timed_out': any_timed_out,
        'step_results': step_results
    }

def execute_stage_sequential(stage: Stage, pipeline_state: dict) -> List[Dict[str, Any]]:
    """Execute stage steps sequentially with condition evaluation."""
    results = []
    for step in stage.steps:
        result = execute_step(step, stage.name, pipeline_state)
        results.append(result)
        # Update pipeline state for next step
        pipeline_state['success'] = result.get('success', False)
    return results

def execute_stage_parallel(stage: Stage, pipeline_state: dict) -> List[Dict[str, Any]]:
    """Execute stage steps in parallel with condition evaluation."""
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(stage.steps)) as executor:
        futures = {executor.submit(execute_step, step, stage.name, pipeline_state): step
                   for step in stage.steps}
        results = []
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
        return results
```

### 4.8 日志输出增强（`mini_ci/logger.py`）

- [ ] 新增条件执行日志输出
- [ ] 新增超时事件日志
- [ ] 新增制品收集日志
- [ ] 新增步骤跳过日志

日志格式示例：
```
2026-04-25 10:00:00 [build/compile] Starting step: compile
2026-04-25 10:00:05 [build/compile] Step completed successfully
2026-04-25 10:00:05 [test/run-tests] Condition 'success()' met, executing step
2026-04-25 10:05:10 [test/slow-test] Step timed out after 300 seconds
2026-04-25 10:05:11 [cleanup/clean] Condition 'always()', executing regardless of previous result
2026-04-25 10:05:15 [cleanup/clean] Collecting artifacts...
2026-04-25 10:05:15 [cleanup/clean] Artifact collected: dist/ (3 files)
2026-04-25 10:05:16 [cleanup/clean] Artifact pattern '*.log' did not match any files
```

### 4.9 CLI 增强（`mini_ci/cli.py`）

- [ ] 完善 `validate` 子命令的实现
- [ ] `validate` 命令调用增强后的 `load_config`（包含完整验证）
- [ ] 输出详细的验证错误列表
- [ ] 返回正确的退出码

修改现有函数：
```python
def _handle_validate(args: argparse.Namespace) -> int:
    """
    Handle the 'validate' command with detailed error reporting.

    Args:
        args: Parsed arguments containing the config path.

    Returns:
        Exit code: 0 if valid, 1 if invalid.
    """
    try:
        from .config import load_config
        pipeline = load_config(args.config)
        print(f"Configuration file '{args.config}' is valid.")
        if pipeline.name:
            print(f"Pipeline name: {pipeline.name}")
        print(f"Stages: {len(pipeline.stages)}")
        return 0
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Validation error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        return 1
```

---

## 5. 验收标准

### 5.1 功能验收

| 编号 | 验收标准 | 验证方式 |
|------|----------|----------|
| AC-01 | `if: success()` 条件的步骤在前置成功后执行 | 集成测试 |
| AC-02 | `if: success()` 条件的步骤在前置失败后跳过 | 集成测试 |
| AC-03 | `if: failure()` 条件的步骤在前置失败时执行 | 集成测试 |
| AC-04 | `if: failure()` 条件的步骤在前置成功后跳过 | 集成测试 |
| AC-05 | `if: always()` 条件的步骤无论前置结果都执行 | 集成测试 |
| AC-06 | 未指定 `if` 字段时，默认使用 `success()` | 集成测试 |
| AC-07 | 步骤超时时正确终止进程并标记为超时 | 集成测试（使用 `sleep` 命令） |
| AC-08 | `timeout` 字段支持数字格式（如 `300`） | 单元测试 |
| AC-09 | `timeout` 字段支持字符串格式 `300s` | 单元测试 |
| AC-10 | `timeout` 字段支持字符串格式 `5m` | 单元测试 |
| AC-11 | `timeout` 字段支持字符串格式 `1h` | 单元测试 |
| AC-12 | `timeout` 字段格式错误时配置验证报错 | 单元测试 |
| AC-13 | 制品收集正确复制到 `artifacts/{stage_name}/{step_name}/` 目录 | 集成测试 |
| AC-14 | 制品支持通配符路径（如 `*.log`） | 集成测试 |
| AC-15 | 制品收集在步骤成功后执行 | 集成测试 |
| AC-16 | 制品收集失败不影响步骤执行结果 | 集成测试 |
| AC-17 | `validate` 命令对有效配置返回退出码 0 | 单元测试 |
| AC-18 | `validate` 命令对无效配置返回退出码 1 并输出错误 | 单元测试 |
| AC-19 | 配置验证检测缺少必填字段（stage.steps 等） | 单元测试 |
| AC-20 | 配置验证检测类型错误（parallel 非 bool 等） | 单元测试 |
| AC-21 | 配置验证检测步骤名称重复（同阶段内） | 单元测试 |
| AC-22 | 配置验证检测阶段名称重复 | 单元测试 |
| AC-23 | 条件表达式仅接受合法值（`success()`、`failure()`、`always()`） | 单元测试 |
| AC-24 | 并行步骤的条件评估基于所有并行步骤结果（任一失败则视为失败） | 集成测试 |
| AC-25 | 制品收集不影响步骤本身的执行结果 | 集成测试 |

### 5.2 代码质量验收

| 编号 | 验收标准 |
|------|----------|
| QC-01 | 代码符合 PEP 8 规范 |
| QC-02 | 关键函数有完整的文档字符串（docstring），包含 Args、Returns、Raises |
| QC-03 | 核心功能有单元测试覆盖（目标覆盖率 > 80%） |
| QC-04 | 无硬编码路径或配置 |
| QC-05 | 使用 `pathlib.Path` 进行所有路径处理 |
| QC-06 | 超时实现使用可靠机制（如 `subprocess.run` 的 timeout 或 `threading.Timer`） |
| QC-07 | 错误处理完善，验证错误提供清晰的位置信息 |
| QC-08 | 遵循 `design-direction.md` 的模块结构（conditions.py、artifacts.py、timeout.py） |

### 5.3 跨平台验收

| 编号 | 验收标准 |
|------|----------|
| PC-01 | 条件执行在 Windows 上正常工作 |
| PC-02 | 条件执行在 Linux/macOS 上正常工作 |
| PC-03 | 超时控制在所有平台上正确终止进程 |
| PC-04 | 制品收集在 Windows 上正确处理路径分隔符 |
| PC-05 | 制品收集在 Linux/macOS 上正确处理路径分隔符 |
| PC-06 | 通配符路径匹配在所有平台上正常工作 |
| PC-07 | `validate` 命令在所有平台上输出一致的错误格式 |
| PC-08 | 制品存储路径 `artifacts/{stage_name}/{step_name}/` 在所有平台上正常工作 |

---

## 6. 交付物

### 6.1 代码文件

```
mini_ci/
├── __init__.py          # 包初始化
├── __main__.py          # python -m mini_ci 入口
├── cli.py               # CLI 命令解析（run + validate 命令）
├── config.py            # 配置加载与解析（含增强验证）
├── pipeline.py          # Pipeline 执行引擎（含条件执行、超时、制品）
├── models.py            # 数据模型（Step 新增字段）
├── logger.py            # 日志输出（含新事件日志）
├── conditions.py        # 条件执行判断（NEW - Sprint 2）
├── artifacts.py         # Artifacts 收集（NEW - Sprint 2）
├── timeout.py           # 超时控制（NEW - Sprint 2）
└── utils.py             # 工具函数
```

### 6.2 配置文件示例

`examples/sprint-02-example.yml` - 用于测试 Sprint 2 功能的配置示例：

```yaml
pipeline:
  name: sprint-02-test
  stages:
    - name: build
      steps:
        - name: compile
          cmd: echo "Compiling..." && mkdir -p dist && touch dist/app.bin
          artifacts:
            paths:
              - dist/

    - name: test
      steps:
        - name: unit-test
          cmd: echo "Running unit tests..."
          timeout: 60    # 数字格式，60 秒
          if: success()

        - name: integration-test
          cmd: echo "Running integration tests..."
          timeout: 5m    # 字符串格式，5 分钟
          if: success()

    - name: notify
      steps:
        - name: notify-failure
          cmd: echo "Build or tests failed!"
          if: failure()

    - name: cleanup
      steps:
        - name: clean
          cmd: echo "Cleaning up..." && rm -rf dist/
          if: always()
          artifacts:
            paths:
              - "*.log"
```

### 6.3 测试文件

```
tests/
├── __init__.py
├── test_models.py       # 数据模型测试（含新字段）
├── test_config.py       # 配置加载测试（含验证测试）
├── test_pipeline.py     # 执行引擎测试（含条件执行、超时、制品）
├── test_logger.py       # 日志输出测试
├── test_validate.py     # validate 命令测试（新增）
├── test_conditions.py   # 条件执行测试（新增）
├── test_artifacts.py    # 制品收集测试（新增）
└── test_timeout.py      # 超时控制测试（新增）
```

### 6.4 文档

- 代码文档字符串（docstring）
- 必要时添加代码注释
- `examples/sprint-02-example.yml` 使用示例

---

## 7. 依赖项

### 7.1 Python 包依赖

| 包名 | 版本要求 | 用途 |
|------|----------|------|
| PyYAML | >= 5.0 | YAML 配置文件解析 |

（无新增依赖）

### 7.2 标准库依赖

- `argparse` - CLI 参数解析
- `subprocess` - Shell 命令执行
- `concurrent.futures` - 线程池（并行执行）
- `datetime` - 时间戳生成
- `pathlib` - 路径处理
- `os` - 环境变量操作
- `sys` - 退出码设置
- `shutil` - 文件和目录复制（制品收集）
- `threading` - 计时器（超时控制，可选）
- `time` - 时间相关操作
- `glob` - 通配符路径匹配
- `re` - 正则表达式（超时解析）

---

## 8. 风险与假设

### 8.1 风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 超时控制时进程终止不彻底 | 子进程可能继续运行 | 使用 `process.kill()` 或 `os.killpg` 终止进程组 |
| 制品收集时文件锁冲突 | Windows 上可能无法复制正在写入的文件 | 添加错误处理，跳过无法复制的文件并警告，不影响步骤结果 |
| 条件执行评估逻辑复杂 | 并行步骤的结果评估可能出错 | 充分测试，使用 `aggregate_stage_result` 函数聚合并行结果 |
| 配置验证错误信息不清晰 | 用户难以定位问题 | 错误消息包含完整路径（stage/step），使用一致格式 |
| glob 模式跨平台差异 | 不同平台的 glob 行为可能不同 | 使用 `pathlib.Path` 的 `glob` 方法，它处理跨平台差异 |
| 超时字符串解析错误 | 无效格式导致验证失败 | 使用 `parse_timeout` 函数统一解析，提供清晰错误信息 |

### 8.2 假设

- Sprint 1 的核心执行引擎已正确实现并测试
- 假设 `subprocess.Popen` 配合 `timeout` 参数或 `threading.Timer` 能可靠实现超时
- 假设制品收集不需要处理文件冲突（直接覆盖）
- 假设条件执行仅依赖直接前置步骤/阶段的结果
- 假设不需要支持嵌套条件表达式
- 阶段级别条件执行不在本 Sprint 范围内，将在后续 Sprint 实现

---

## 9. 完成定义（Definition of Done）

Sprint 2 被视为完成，当且仅当：

1. 所有代码文件已创建/修改并实现上述功能，包括新增的独立模块（conditions.py、artifacts.py、timeout.py）
2. 所有验收标准（AC-01 至 AC-25）已通过验证
3. 代码质量验收（QC-01 至 QC-08）已满足
4. 跨平台验收（PC-01 至 PC-08）已验证
5. 所有测试已通过（单元测试 + 集成测试）
6. `python -m mini_ci validate --config examples/sprint-02-example.yml` 能正确验证配置
7. `python -m mini_ci run --config examples/sprint-02-example.yml` 能正确执行并演示所有新功能
8. 制品正确收集到 `./artifacts/{stage_name}/{step_name}/` 目录（或 `MINI_CI_ARTIFACTS_DIR` 指定的目录）
9. `parse_timeout` 函数正确支持 `300`、`300s`、`5m`、`1h` 格式

---

## 10. 合同签署

| 角色 | 姓名/标识 | 日期 | 签名 |
|------|----------|------|------|
| 起草人 | Generator Draft Contract Agent | 2026-04-25 | |
| 审核人 | - | - | |
| 批准人 | - | - | |

---

## 附录：参考配置示例

### A.1 条件执行完整示例

```yaml
pipeline:
  name: conditional-execution-demo
  stages:
    - name: setup
      steps:
        - name: init
          cmd: echo "Initializing..."

    - name: build
      steps:
        - name: compile
          cmd: make build
          timeout: 600    # 10 分钟

    - name: test
      steps:
        - name: test-success
          cmd: make test
          if: success()  # 仅 build 成功时运行

    - name: report
      steps:
        - name: report-success
          cmd: echo "All good!"
          if: success()
        - name: report-failure
          cmd: echo "Something went wrong!"
          if: failure()

    - name: final
      steps:
        - name: cleanup
          cmd: make clean
          if: always()  # 无论如何都清理
```

### A.2 制品收集示例

```yaml
pipeline:
  name: artifacts-demo
  stages:
    - name: build
      steps:
        - name: compile
          cmd: |
            mkdir -p dist
            echo "version 1.0" > dist/version.txt
            echo "build output" > dist/output.bin
          artifacts:
            paths:
              - dist/
            # 制品将收集到 artifacts/build/compile/ 目录

    - name: package
      steps:
        - name: create-package
          cmd: |
            cd dist && tar -czf ../package.tar.gz .
          workdir: .
          artifacts:
            paths:
              - package.tar.gz

    - name: test
      steps:
        - name: check-outputs
          cmd: ls -la dist/
          artifacts:
            paths:
              - "dist/*.txt"  # 通配符匹配
              - "dist/*.bin"
```

### A.3 超时控制示例

```yaml
pipeline:
  name: timeout-demo
  stages:
    - name: quick-task
      steps:
        - name: fast
          cmd: echo "I'm fast" && sleep 1
          timeout: 10    # 数字格式，10 秒超时，足够

    - name: slow-task
      steps:
        - name: slow
          cmd: echo "I'm slow" && sleep 600
          timeout: 5m    # 字符串格式，5 分钟超时，将触发超时

    - name: after-timeout
      steps:
        - name: continue
          cmd: echo "Continue after timeout"
          if: always()  # 即使前一个步骤超时也执行
```

### A.4 validate 命令使用示例

```bash
# 有效配置
$ python -m mini_ci validate --config valid-pipeline.yml
Configuration file 'valid-pipeline.yml' is valid.
Pipeline name: my-pipeline
Stages: 3

# 无效配置 - 缺少必填字段
$ python -m mini_ci validate --config invalid-pipeline.yml
Validation failed with 1 error(s):
  - [Stage 'build'] 'steps' must be a non-empty list

# 无效配置 - 类型错误
$ python -m mini_ci validate --config bad-types.yml
Validation failed with 2 error(s):
  - [Stage 'build', Step 'compile'] Invalid field 'timeout': must be a valid format (e.g., '300s', '5m', '1h')
  - [Stage 'test'] 'parallel' must be a boolean

# 无效配置 - 非法条件表达式
$ python -m mini_ci validate --config bad-condition.yml
Validation failed with 1 error(s):
  - [Stage 'build', Step 'test'] Invalid 'if' value: 'maybe()'. Must be one of: success(), failure(), always()

# 无效配置 - 非法超时格式
$ python -m mini_ci validate --config bad-timeout.yml
Validation failed with 1 error(s):
  - [Stage 'build', Step 'compile'] Invalid field 'timeout': Invalid timeout format: '10x'. Use formats like 300, '300s', '5m', '1h'
```

### A.5 制品存储路径示例

```
# 配置示例
pipeline:
  name: storage-demo
  stages:
    - name: frontend
      steps:
        - name: build-app
          cmd: npm run build
          artifacts:
            paths:
              - dist/
        - name: lint
          cmd: npm run lint

    - name: backend
      steps:
        - name: compile
          cmd: mvn package
          artifacts:
            paths:
              - target/app.jar

# 执行后，制品将存储在：
./artifacts/
├── frontend/
│   └── build-app/
│       └── dist/
│           ├── index.html
│           ├── app.js
│           └── style.css
└── backend/
    └── compile/
        └── target/
            └── app.jar

# 可通过环境变量自定义根目录：
export MINI_CI_ARTIFACTS_DIR=/custom/artifacts
# 则制品将存储在：/custom/artifacts/frontend/build-app/...
```
