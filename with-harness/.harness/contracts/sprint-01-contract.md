# Sprint 1 Contract: 核心执行引擎

## 元信息

| 项目 | 值 |
|------|-----|
| Sprint 编号 | 1 |
| Sprint 名称 | 核心执行引擎 |
| 所属项目 | 微型 CI/CD 流水线引擎 |
| 包名/模块名 | `mini_ci` |
| Python 版本要求 | 3.9+ |
| 合同起草日期 | 2026-04-25 |
| 合同状态 | DRAFT |

---

## 1. Sprint 目标

实现微型 CI/CD 流水线引擎的核心执行功能，能够读取 YAML 配置文件，解析并执行定义的流水线阶段和步骤，支持串行/并行执行模式，并提供实时日志输出和执行摘要。

---

## 2. 范围界定

### 2.1 包含范围（In-Scope）

本 Sprint 需实现以下功能：

#### 2.1.1 配置读取与解析
- 读取 `.ci-pipeline.yml` 配置文件
- 解析 YAML 结构为 Pipeline、Stage、Step 数据模型
- 支持以下配置字段：
  - `pipeline.name` - 流水线名称（可选）
  - `pipeline.stages[]` - 阶段列表（必需）
  - `stage.name` - 阶段名称（必需，字符串）
  - `stage.parallel` - 并行执行标志（可选，布尔值，默认 false）
  - `stage.steps[]` - 步骤列表（必需）
  - `step.name` - 步骤名称（必需，字符串）
  - `step.cmd` - shell 命令（必需，字符串）
  - `step.workdir` - 工作目录（可选，字符串，默认 "."）
  - `step.env` - 环境变量（可选，对象，默认 {}）

#### 2.1.2 执行引擎
- **阶段执行**：串行执行各个阶段，一个阶段完成后才执行下一个阶段
- **步骤执行**：
  - 默认串行执行阶段内的步骤
  - 当 `stage.parallel = true` 时，该阶段内的所有步骤并行执行
  - 并行执行的线程池大小 = 该阶段的步骤数量
  - 并行步骤之间无依赖关系

#### 2.1.3 日志输出
- 实时输出命令的 stdout/stderr
- 时间戳格式：本地时间 `YYYY-MM-DD HH:MM:SS`
- 标签格式：`[stage_name/step_name]`
- 输出目标：仅标准输出（stdout/stderr）

#### 2.1.4 执行摘要与退出码
- 执行完成后输出成功/失败步骤的摘要
- 如果所有步骤都成功，返回退出码 `0`
- 如果有任何步骤失败，返回非 `0` 退出码

#### 2.1.5 环境变量处理
- `env` 仅在当前步骤生效
- 步骤执行时，将 env 中的变量合并到进程环境变量中

### 2.2 不包含范围（Out-of-Scope）

以下功能**不在**本 Sprint 范围内：

- 条件执行（`if: success() / if: failure() / if: always()`）- Sprint 2
- Artifacts 收集 - Sprint 2
- 步骤超时控制 - Sprint 2
- 配置验证（基本结构验证）- Sprint 2
- Include 子流水线 - Sprint 3
- 定时触发（Cron）- Sprint 3
- Web 界面 - Sprint 3
- 插件机制
- 远程 include
- 日志文件输出
- 日志级别分级

---

## 3. 技术规格引用

本 Sprint 的实现需严格遵循以下文档中的规格：

| 文档 | 引用章节 | 说明 |
|------|----------|------|
| `spec.md` | 第 1 节「配置文件格式」 | YAML 配置结构定义 |
| `spec.md` | 第 2.1 节「执行模型」 | 阶段/步骤执行方式 |
| `spec.md` | 第 2.3 节「环境变量」 | env 作用范围 |
| `spec.md` | 第 2.6 节「退出码」 | 退出码规则 |
| `spec.md` | 第 3 节「日志输出」 | 日志格式与输出目标 |
| `design-direction.md` | 第 2.2 节「项目结构」 | 代码文件组织 |
| `design-direction.md` | 第 3.1 节「数据模型」 | Pipeline、Stage、Step 模型定义 |
| `design-direction.md` | 第 3.3 节「执行引擎」 | 执行流程与并行实现 |
| `design-direction.md` | 第 3.4 节「日志输出」 | 日志实现要点 |

---

## 4. 实现任务清单

### 4.1 数据模型定义（`mini_ci/models.py`）

```python
from dataclasses import dataclass, field
from typing import Optional, List, Dict

@dataclass
class Step:
    name: str
    cmd: str
    workdir: str = "."
    env: Dict[str, str] = field(default_factory=dict)

@dataclass
class Stage:
    name: str
    steps: List[Step]
    parallel: bool = False

@dataclass
class Pipeline:
    name: Optional[str] = None
    stages: List[Stage] = field(default_factory=list)
```

### 4.2 配置加载（`mini_ci/config.py`）

- [ ] 实现 `load_config(config_path: str) -> Pipeline` 函数
- [ ] 使用 PyYAML 读取 `.ci-pipeline.yml`
- [ ] 解析 YAML 字典为 Pipeline 数据模型
- [ ] 处理默认值（workdir=".", parallel=False, env={}）

### 4.3 执行引擎（`mini_ci/pipeline.py`）

- [ ] 实现 `run_pipeline(pipeline: Pipeline) -> int` 函数
- [ ] 串行遍历并执行每个 stage
- [ ] 实现串行步骤执行：`execute_stage_sequential(stage)`
- [ ] 实现并行步骤执行：`execute_stage_parallel(stage)`
  - 使用 `concurrent.futures.ThreadPoolExecutor`
  - 线程池大小 = len(stage.steps)
- [ ] 实现单步骤执行：`execute_step(step, stage_name) -> dict`
  - 使用 `subprocess.Popen` 执行 shell 命令
  - 合并环境变量
  - 返回执行结果（name, returncode, stdout, stderr）
- [ ] 收集所有步骤执行结果
- [ ] 根据结果返回退出码（全部成功返回 0，否则返回非 0）

### 4.4 日志输出（`mini_ci/logger.py`）

- [ ] 实现 `log(stage_name, step_name, message)` 函数
- [ ] 时间戳格式：`datetime.now().strftime("%Y-%m-%d %H:%M:%S")`
- [ ] 输出格式：`{timestamp} [{stage_name}/{step_name}] {message}`
- [ ] 实时输出命令 stdout/stderr（逐行读取，不缓冲）

### 4.5 CLI 入口（`mini_ci/cli.py` 和 `mini_ci/__main__.py`）

- [ ] 实现 `python -m mini_ci run [--config .ci-pipeline.yml]` 命令
- [ ] 使用 argparse 解析命令行参数
- [ ] 调用配置加载和执行引擎
- [ ] 根据执行结果设置退出码

### 4.6 辅助工具（`mini_ci/utils.py`）

- [ ] 提供通用的工具函数（如路径处理等）

---

## 5. 验收标准

### 5.1 功能验收

| 编号 | 验收标准 | 验证方式 |
|------|----------|----------|
| AC-01 | 能够读取并解析合法的 `.ci-pipeline.yml` 文件 | 单元测试 + 集成测试 |
| AC-02 | 解析后的数据模型包含正确的 stage 和 step 信息 | 单元测试 |
| AC-03 | 阶段按顺序串行执行 | 集成测试（观察执行顺序） |
| AC-04 | `parallel=false`（默认）时，步骤串行执行 | 集成测试 |
| AC-05 | `parallel=true` 时，步骤并行执行 | 集成测试（观察执行顺序/时间） |
| AC-06 | 步骤的 stdout/stderr 实时输出到终端 | 手动验证 |
| AC-07 | 日志包含正确格式的时间戳和标签 | 单元测试（验证格式） |
| AC-08 | 步骤的 workdir 参数生效 | 集成测试 |
| AC-09 | 步骤的 env 参数生效（仅对当前步骤） | 集成测试 |
| AC-10 | 执行完成后输出成功/失败步骤摘要 | 集成测试 |
| AC-11 | 全部步骤成功时返回退出码 0 | 集成测试 |
| AC-12 | 有步骤失败时返回非 0 退出码 | 集成测试 |

### 5.2 代码质量验收

| 编号 | 验收标准 |
|------|----------|
| QC-01 | 代码符合 PEP 8 规范 |
| QC-02 | 关键函数有文档字符串（docstring） |
| QC-03 | 核心功能有单元测试覆盖 |
| QC-04 | 无硬编码路径或配置 |

### 5.3 跨平台验收

| 编号 | 验收标准 |
|------|----------|
| PC-01 | 在 Windows 上能正常执行 shell 命令 |
| PC-02 | 在 Linux/macOS 上能正常执行 shell 命令 |
| PC-03 | 路径处理使用 `pathlib.Path`，确保跨平台兼容 |

---

## 6. 交付物

### 6.1 代码文件

```
mini_ci/
├── __init__.py          # 包初始化
├── __main__.py          # python -m mini_ci 入口
├── cli.py               # CLI 命令解析（仅 run 命令）
├── config.py            # 配置加载与解析
├── pipeline.py          # Pipeline 执行引擎
├── models.py            # 数据模型（Stage, Step, Pipeline）
├── logger.py            # 日志输出
└── utils.py             # 工具函数
```

### 6.2 配置文件示例

`examples/sprint-01-example.yml` - 用于测试的配置示例：

```yaml
pipeline:
  name: sprint-01-test
  stages:
    - name: build
      steps:
        - name: echo-build
          cmd: echo "Building..."
          workdir: .
    - name: test
      parallel: true
      steps:
        - name: test-1
          cmd: echo "Test 1"
        - name: test-2
          cmd: echo "Test 2"
```

### 6.3 测试文件

```
tests/
├── __init__.py
├── test_models.py       # 数据模型测试
├── test_config.py       # 配置加载测试
├── test_pipeline.py     # 执行引擎测试
└── test_logger.py       # 日志输出测试
```

### 6.4 文档

- 代码文档字符串（docstring）
- 必要时添加代码注释

---

## 7. 依赖项

### 7.1 Python 包依赖

| 包名 | 版本要求 | 用途 |
|------|----------|------|
| PyYAML | >= 5.0 | YAML 配置文件解析 |

### 7.2 标准库依赖

- `argparse` - CLI 参数解析
- `subprocess` - Shell 命令执行
- `concurrent.futures` - 线程池（并行执行）
- `datetime` - 时间戳生成
- `pathlib` - 路径处理
- `os` - 环境变量操作
- `sys` - 退出码设置

---

## 8. 风险与假设

### 8.1 风险

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| Shell 命令跨平台兼容性 | 某些命令在 Windows/Linux 行为不同 | 使用 `shell=True`，让系统选择默认 shell；测试时使用跨平台命令 |
| 并行执行时的日志交错 | 输出混乱 | 本 Sprint 暂不处理，接受此限制（后续可加锁） |
| YAML 解析错误 | 程序崩溃 | 添加基本的异常处理，输出友好错误信息 |

### 8.2 假设

- 假设 `.ci-pipeline.yml` 文件存在且格式基本正确（完整验证在 Sprint 2）
- 假设 shell 命令可以在当前环境执行
- 假设不需要支持步骤间的依赖关系（并行步骤无依赖）

---

## 9. 完成定义（Definition of Done）

Sprint 1 被视为完成，当且仅当：

1. 所有代码文件已创建并实现上述功能
2. 所有验收标准（AC-01 至 AC-12）已通过验证
3. 代码已进行基本测试（单元测试 + 集成测试）
4. 能够成功运行示例配置文件
5. `python -m mini_ci run --config examples/sprint-01-example.yml` 能正确执行并输出结果

---

## 10. 合同签署

| 角色 | 姓名/标识 | 日期 | 签名 |
|------|----------|------|------|
| 起草人 | Generator Draft Contract Agent | 2026-04-25 | |
| 审核人 | - | - | |
| 批准人 | - | - | |

---

## 附录：参考配置示例

### A.1 串行执行示例

```yaml
pipeline:
  name: serial-example
  stages:
    - name: stage-1
      steps:
        - name: step-1
          cmd: echo "Step 1"
        - name: step-2
          cmd: echo "Step 2"
    - name: stage-2
      steps:
        - name: step-3
          cmd: echo "Step 3"
```

### A.2 并行执行示例

```yaml
pipeline:
  name: parallel-example
  stages:
    - name: build
      steps:
        - name: compile
          cmd: echo "Compiling..."
    - name: test
      parallel: true
      steps:
        - name: unit-test
          cmd: echo "Running unit tests..."
        - name: integration-test
          cmd: echo "Running integration tests..."
        - name: lint
          cmd: echo "Running linter..."
```

### A.3 带环境变量示例

```yaml
pipeline:
  name: env-example
  stages:
    - name: deploy
      steps:
        - name: deploy-to-dev
          cmd: echo "Deploying to $TARGET_ENV"
          env:
            TARGET_ENV: development
        - name: deploy-to-prod
          cmd: echo "Deploying to $TARGET_ENV"
          env:
            TARGET_ENV: production
```
