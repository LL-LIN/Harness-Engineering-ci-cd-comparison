# Intake: 微型 CI/CD 流水线引擎

## 原始需求 Brief

**项目名称**: 微型 CI/CD 流水线引擎
**一句话需求**: 用 Python 实现一个可在本地运行的轻量 CI/CD 引擎，通过 YAML 配置文件定义流水线（pipeline），支持阶段（stages）、步骤（steps）、环境变量、条件执行和日志输出。

---

## Sprint 划分

### Sprint 1 - 核心执行引擎
- 读取 `.ci-pipeline.yml` 文件，解析成阶段和步骤的列表
- 每个步骤是一个 shell 命令（可指定 cmd、workdir、env）
- 串行执行阶段，同一阶段内的步骤可配置为串行或并行（多线程）
- 执行过程实时输出日志（带时间戳和阶段/步骤标签）
- 最后输出成功/失败步骤的摘要，返回非 0 退出码如果有失败

### Sprint 2 - 条件执行与增强功能
- 支持条件执行 `if: success() / if: failure() / if: always()`
- 支持简单的工件（artifacts）收集：将指定文件或目录复制到 `artifacts/` 目录
- 步骤超时控制
- 配置验证：在运行前检查 YAML 结构是否合法

### Sprint 3 - 扩展功能
- 支持包含子流水线（include 另一个 YAML）
- 触发模式：手动触发、定时触发（内置 cron 解析）
- 简单的 Web 界面查看运行历史和日志

---

## 澄清问卷（已回答）

### 一、YAML 配置格式

**Q1. 请确认 `.ci-pipeline.yml` 的配置结构是否符合以下格式？如果不是，请提供示例。**

**回答**: 保持原样不变，采用以下格式：

```yaml
pipeline:
  name: my-project-ci
  stages:
    - name: build
      steps:
        - name: install-deps
          cmd: pip install -r requirements.txt
          workdir: ./src
          env:
            PIP_INDEX_URL: https://mirrors.aliyun.com/pypi/simple/
        - name: compile
          cmd: python -m build
          workdir: ./src
    - name: test
      parallel: true  # 同一阶段内的步骤是否并行执行
      steps:
        - name: unit-test
          cmd: pytest tests/unit
        - name: integration-test
          cmd: pytest tests/integration
    - name: deploy
      if: success()  # 条件执行
      steps:
        - name: deploy-to-server
          cmd: ./deploy.sh
```

**Q2. 是否需要支持步骤级别的 `parallel` 配置？还是仅在阶段级别配置并行/串行？**

- [x] 仅在阶段级别配置（当前设计）
- [ ] 同时支持步骤级别配置
- [ ] 其他方案：___________

**回答**: 仅在阶段级别配置，步骤内继承阶段设置。

**Q3. 环境变量 `env` 的作用范围是什么？**

- [x] 仅对当前步骤生效
- [ ] 可配置为对整个阶段生效
- [ ] 可配置为对整个 pipeline 生效（全局环境变量）
- [ ] 其他方案：___________

**回答**: 仅对当前步骤生效。

---

### 二、执行引擎

**Q4. 并行执行时，线程池的大小应该如何确定？**

- [ ] 固定值（请指定：____ 线程）
- [x] 与步骤数量相同（每个步骤一个线程）
- [ ] 可配置（在 YAML 中指定）
- [ ] 根据 CPU 核心数自动确定

**回答**: 与步骤数相同，每个步骤一个线程。

**Q5. 并行执行的步骤之间如果有依赖关系，是否需要支持？如果需要，如何表达依赖？**

- [x] 不需要（并行步骤之间无依赖，当前设计）
- [ ] 需要，通过 `depends_on` 字段指定前置步骤
- [ ] 需要，其他方案：___________

**回答**: 不需要，并行步骤之间无依赖。

**Q6. 如果一个阶段内有并行步骤失败，该阶段内的其他并行步骤应该如何处理？**

- [x] 继续执行（当前设计，收集所有结果后报告）
- [ ] 立即中断该阶段内所有并行步骤
- [ ] 可配置（在 YAML 中指定）

**回答**: 继续执行，收集所有结果后报告。

---

### 三、日志输出

**Q7. 日志输出的时间戳格式应该是？**

- [ ] ISO 8601 格式（如 `2024-01-15T10:30:45.123Z`）
- [x] 本地时间格式（如 `2024-01-15 10:30:45`）
- [ ] 可配置
- [ ] 其他格式：___________

**回答**: 本地时间格式（`2024-01-15 10:30:45`）。

**Q8. 日志输出目标是什么？**

- [x] 仅标准输出（stdout/stderr）
- [ ] 同时输出到文件（请指定路径或规则：___________）
- [ ] 支持配置输出目标

**回答**: 仅标准输出，不写文件。

**Q9. 日志的详细程度是否需要分级（如 INFO、DEBUG、ERROR）？**

- [x] 不需要（当前设计，统一输出）
- [ ] 需要，可配置日志级别
- [ ] 其他方案：___________

**回答**: 不需要，统一输出。

---

### 四、条件执行（Sprint 2）

**Q10. 条件执行 `if` 字段除了 `success()`、`failure()`、`always()`，是否还需要支持其他条件？**

- [x] 不需要（当前设计）
- [ ] 需要，如 `if: branch == 'main'`
- [ ] 需要，如 `if: env.MY_VAR == 'true'`
- [ ] 其他条件：___________

**回答**: 仅 `success()` / `failure()` / `always()`，不加其他条件。

**Q11. `success()` 和 `failure()` 的判断粒度是什么？**

- [x] 整个 pipeline 级别（任一步骤失败则认为 failure）
- [ ] 阶段级别（同一阶段内的步骤结果）
- [ ] 步骤级别（可引用其他步骤的结果）
- [ ] 可配置

**回答**: 整个 pipeline 级别。

---

### 五、Artifacts 收集（Sprint 2）

**Q12. Artifacts 收集的配置格式应该是？**

```yaml
# 方案 A：在步骤内指定
steps:
  - name: build
    cmd: make build
    artifacts:
      paths:
        - dist/
        - build/output.bin
      expire_in: 1 week  # 可选

# 方案 B：独立的 artifacts 阶段/步骤
artifacts:
  - from: build
    paths: [dist/]
```

- [x] 方案 A
- [ ] 方案 B
- [ ] 其他方案：___________

**回答**: 采用方案 A，在步骤内指定。

**Q13. Artifacts 的存储位置和清理策略？**

- [x] 固定存储在 `./artifacts/` 目录
- [ ] 可配置存储路径
- [ ] 需要支持过期清理（如 `expire_in` 字段）
- [ ] 其他需求：___________

**回答**: 固定存储在 `./artifacts/` 目录。暂不实现过期清理。

---

### 六、超时控制（Sprint 2）

**Q14. 超时控制的配置方式和行为？**

```yaml
steps:
  - name: long-running-test
    cmd: pytest --slow
    timeout: 300s  # 或 5m
```

- [ ] 超时单位：秒
- [ ] 超时单位：分钟
- [x] 可配置单位（如 `300s`、`5m`）
- [x] 超时后的行为：立即终止进程
- [ ] 超时后的行为：优雅终止（发送 SIGTERM，等待后 SIGKILL）
- [ ] 其他需求：___________

**回答**: 可配置单位，默认秒。支持 `300s` / `5m` 格式。超时后立即终止进程。

---

### 七、配置验证（Sprint 2）

**Q15. 配置验证的范围是什么？**

- [x] 基本结构验证（必需字段存在、类型正确）
- [ ] 命令可执行性检查（命令是否存在）
- [ ] 路径可访问性检查（workdir、文件是否存在）
- [ ] 深度验证（语法检查、依赖检查）
- [ ] 其他需求：___________

**回答**: 基本结构验证。

---

### 八、子流水线 Include（Sprint 3）

**Q16. Include 功能的配置格式和路径解析规则？**

```yaml
# 方案 A：相对路径
include:
  - ./ci/build.yml
  - ./ci/test.yml

# 方案 B：支持远程 URL
include:
  - path: ./ci/build.yml
  - url: https://example.com/pipeline.yml
```

- [x] 方案 A（仅本地文件，相对路径）
- [ ] 方案 B（同时支持本地和远程）
- [ ] 需要支持通配符（如 `./ci/*.yml`）
- [ ] 其他方案：___________

**回答**: 仅支持本地文件，相对路径。

**Q17. 子流水线合并时的冲突处理策略？**

- [x] 报错（不允许重复的 stage 名称）
- [ ] 覆盖（后面的覆盖前面的）
- [ ] 追加（合并同名的 stage）
- [ ] 其他方案：___________

**回答**: 报错，不允许重复的 stage 名称。

---

### 九、触发模式（Sprint 3）

**Q18. 定时触发（cron）的配置格式？**

```yaml
# 方案 A：在 pipeline 配置中
trigger:
  schedule: "0 2 * * *"  # 每天凌晨 2 点

# 方案 B：独立的触发器配置
triggers:
  - type: cron
    schedule: "0 2 * * *"
    pipeline: .ci-pipeline.yml
```

- [x] 方案 A
- [ ] 方案 B
- [ ] 其他方案：___________

**回答**: 采用方案 A，在 pipeline 配置中。

**Q19. 定时触发需要支持哪些 cron 特性？**

- [x] 标准 5 位 cron 表达式
- [ ] 支持秒字段（6 位）
- [x] 支持特殊字符串（如 `@daily`、`@hourly`）
- [ ] 不需要内置 cron 解析，调用系统 cron
- [ ] 其他需求：___________

**回答**: 标准 5 位 + `@daily` / `@hourly` 等特殊字符串。

---

### 十、Web 界面（Sprint 3）

**Q20. Web 界面的技术栈偏好？**

- [ ] Python 内置（如 http.server，轻量但功能有限）
- [ ] Flask（轻量级 Web 框架）
- [x] FastAPI（现代异步 Web 框架）
- [ ] 其他：___________

**回答**: FastAPI。

**Q21. Web 界面需要展示哪些信息？**

- [x] 运行历史列表（时间、状态、耗时）
- [x] 每次运行的详细日志（可展开查看）
- [ ] Pipeline 配置可视化
- [ ] 实时查看正在运行的 pipeline
- [x] Artifacts 下载
- [ ] 其他：___________

**回答**: 运行历史列表、详细日志查看、Artifacts 下载。

**Q22. Web 界面的运行方式？**

- [x] 作为独立命令启动（如 `python -m mini_ci serve`）
- [ ] 在执行 pipeline 时自动启动
- [ ] 可选配置（可配置是否启动 Web 界面）
- [ ] 其他方案：___________

**回答**: 独立命令 `python -m mini_ci serve`。

---

### 十一、技术栈与兼容性

**Q23. Python 版本要求？**

- [ ] Python 3.8+
- [x] Python 3.9+
- [ ] Python 3.10+
- [ ] Python 3.11+
- [ ] 其他：___________

**回答**: Python 3.9+。

**Q24. 需要支持的操作系统？**

- [ ] Windows（当前运行环境）
- [ ] Linux
- [ ] macOS
- [x] 跨平台（全部支持）

**回答**: 跨平台（Windows + Linux + macOS）。

**Q25. 是否需要打包为可执行文件（如用 PyInstaller）？**

- [x] 不需要（直接用 Python 运行）
- [ ] 需要，打包为单文件可执行程序
- [ ] 可选

**回答**: 不需要，直接用 Python 运行。

---

### 十二、其他问题

**Q26. 项目的包名/模块名偏好？**

- [ ] `ci_cd`
- [x] `mini_ci`
- [ ] `pipeline_engine`
- [ ] 其他：___________

**回答**: `mini_ci`。

**Q27. CLI 命令的设计偏好？**

```bash
# 方案 A：python -m 方式
python -m mini_ci run
python -m mini_ci validate

# 方案 B：安装后直接命令
ci-cd run
ci-cd validate

# 方案 C：直接执行脚本
python run_pipeline.py
```

- [x] 方案 A
- [ ] 方案 B（需要配置 setup.py/pyproject.toml）
- [ ] 方案 C
- [ ] 其他：___________

**回答**: 方案 A，`python -m mini_ci run`。

**Q28. 是否需要支持插件机制（允许用户自定义步骤类型）？**

- [x] 不需要（当前设计，仅支持 shell 命令）
- [ ] 需要，简单的插件接口
- [ ] 需要，完整的插件系统
- [ ] 其他：___________

**回答**: 不需要，仅支持 shell 命令。

---

## 回答状态

**状态**: 已回答（Answered）
**回答日期**: 2026-04-25
**回答方式**: 直接提供澄清回答
