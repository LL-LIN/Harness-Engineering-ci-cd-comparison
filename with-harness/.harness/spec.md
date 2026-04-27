# Spec: 微型 CI/CD 流水线引擎

## 元信息

| 项目 | 值 |
|------|-----|
| 项目名称 | 微型 CI/CD 流水线引擎 |
| 包名/模块名 | `mini_ci` |
| Python 版本要求 | 3.9+ |
| 操作系统支持 | Windows, Linux, macOS（跨平台） |
| CLI 入口 | `python -m mini_ci run` |
| Web 界面入口 | `python -m mini_ci serve` |
| Web 框架 | FastAPI |

---

## 1. 配置文件格式

### 1.1 主配置文件

文件路径：`.ci-pipeline.yml`

```yaml
pipeline:
  name: my-project-ci

  # 可选：定时触发配置（Sprint 3）
  trigger:
    schedule: "0 2 * * *"  # 标准 5 位 cron 或 @daily/@hourly 等特殊字符串

  # 可选：包含其他流水线配置（Sprint 3）
  include:
    - ./ci/build.yml
    - ./ci/test.yml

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
          timeout: 300s  # 或 5m
          artifacts:
            paths:
              - dist/
              - build/output.bin
```

### 1.2 配置字段说明

#### pipeline 根对象

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | string | 否 | 流水线名称 |
| `trigger` | object | 否 | 定时触发配置 |
| `include` | array | 否 | 包含的其他 YAML 文件路径列表 |
| `stages` | array | **是** | 阶段列表 |

#### trigger 对象

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `schedule` | string | **是** | Cron 表达式（5 位）或特殊字符串（`@daily`、`@hourly`、`@weekly`、`@monthly`、`@yearly`、`@reboot`） |

#### include 数组元素

| 类型 | 说明 |
|------|------|
| string | 本地文件路径（相对路径） |

#### stage 对象

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `name` | string | **是** | - | 阶段名称（必须唯一） |
| `parallel` | boolean | 否 | `false` | 同一阶段内的步骤是否并行执行 |
| `if` | string | 否 | - | 条件执行：`success()` / `failure()` / `always()` |
| `steps` | array | **是** | - | 步骤列表 |

#### step 对象

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `name` | string | **是** | - | 步骤名称 |
| `cmd` | string | **是** | - | 要执行的 shell 命令 |
| `workdir` | string | 否 | `.` | 工作目录 |
| `env` | object | 否 | `{}` | 环境变量（仅对当前步骤生效） |
| `if` | string | 否 | - | 条件执行：`success()` / `failure()` / `always()` |
| `timeout` | string/number | 否 | - | 超时时间，支持 `300s`、`5m` 格式，默认单位为秒 |
| `artifacts` | object | 否 | - | Artifacts 配置 |

#### artifacts 对象

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `paths` | array | **是** | 要收集的文件或目录路径列表 |

---

## 2. 执行引擎

### 2.1 执行模型

- **阶段执行**：串行执行，一个阶段完成后才执行下一个阶段
- **步骤执行**：
  - 默认串行执行
  - 当 `stage.parallel = true` 时，该阶段内的所有步骤并行执行
  - 并行执行的线程池大小 = 该阶段的步骤数量
  - 并行步骤之间无依赖关系

### 2.2 条件执行

支持以下条件函数：

| 条件 | 说明 |
|------|------|
| `success()` | 当 pipeline 中所有之前的步骤都成功时为真 |
| `failure()` | 当 pipeline 中有任何步骤失败时为真 |
| `always()` | 始终为真 |

- 判断粒度：整个 pipeline 级别（任一步骤失败则认为 failure）
- 条件可应用于阶段级别或步骤级别

### 2.3 环境变量

- `env` 仅在当前步骤生效
- 步骤执行时，将 env 中的变量合并到进程环境变量中
- 不支持阶段级别或全局级别的环境变量

### 2.4 超时控制

- 超时单位可配置，默认为秒
- 支持的格式：
  - `300` 或 `300s` - 300 秒
  - `5m` - 5 分钟（300 秒）
  - `1h` - 1 小时
- 超时后立即终止进程

### 2.5 并行步骤失败处理

- 当一个阶段内有并行步骤失败时，**继续执行**其他并行步骤
- 收集所有步骤的执行结果后，再报告失败状态
- 不立即中断该阶段内的其他并行步骤

### 2.6 退出码

- 如果所有步骤都成功，返回退出码 `0`
- 如果有任何步骤失败，返回非 `0` 退出码

---

## 3. 日志输出

### 3.1 日志格式

```
2024-01-15 10:30:45 [build/install-deps] Starting step...
2024-01-15 10:30:46 [build/install-deps] Downloading packages...
2024-01-15 10:31:02 [build/install-deps] Step completed successfully
2024-01-15 10:31:02 [build/compile] Starting step...
```

- 时间戳格式：本地时间，`YYYY-MM-DD HH:MM:SS`
- 标签格式：`[stage_name/step_name]`
- 实时输出命令的 stdout/stderr

### 3.2 日志输出目标

- 仅标准输出（stdout/stderr）
- 不写入日志文件

---

## 4. Artifacts 收集（Sprint 2）

### 4.1 配置方式

在步骤内指定 artifacts：

```yaml
steps:
  - name: build
    cmd: make build
    artifacts:
      paths:
        - dist/
        - build/output.bin
```

### 4.2 存储位置

- 固定存储在 `./artifacts/` 目录
- 目录结构：`artifacts/{stage_name}/{step_name}/`
- 暂不实现过期清理

---

## 5. 配置验证（Sprint 2）

### 5.1 验证范围

基本结构验证：

- `pipeline.stages` 存在且为数组
- 每个 stage 有 `name` 字段（字符串，唯一）
- 每个 stage 有 `steps` 字段（数组）
- 每个 step 有 `name` 字段（字符串）和 `cmd` 字段（字符串）
- `parallel` 字段（如果存在）为布尔值
- `timeout` 格式正确
- `if` 条件值只能是 `success()` / `failure()` / `always()`
- `include` 文件路径存在（仅本地文件）

### 5.2 验证时机

在流水线执行前进行验证，验证失败时输出错误信息并退出。

---

## 6. Include 子流水线（Sprint 3）

### 6.1 配置格式

```yaml
pipeline:
  include:
    - ./ci/build.yml
    - ./ci/test.yml
  stages:
    - name: deploy
      steps:
        - name: deploy
          cmd: ./deploy.sh
```

### 6.2 路径解析规则

- 仅支持本地文件
- 路径相对于主配置文件所在目录
- 不支持远程 URL
- 不支持通配符

### 6.3 合并策略

- 子流水线的 stages 合并到主流水线的 stages 前面
- 不允许重复的 stage 名称，发现重复时报错

---

## 7. 定时触发（Sprint 3）

### 7.1 Cron 格式支持

- 标准 5 位 cron 表达式：`分 时 日 月 周`
- 特殊字符串：
  - `@daily` 或 `@midnight` - 每天凌晨
  - `@hourly` - 每小时
  - `@weekly` - 每周日凌晨
  - `@monthly` - 每月 1 日凌晨
  - `@yearly` 或 `@annually` - 每年 1 月 1 日凌晨
  - `@reboot` - 启动时执行一次

### 7.2 配置位置

在 pipeline 配置文件中：

```yaml
pipeline:
  trigger:
    schedule: "0 2 * * *"  # 每天凌晨 2 点
```

---

## 8. Web 界面（Sprint 3）

### 8.1 技术栈

- FastAPI（后端）
- 简单的 HTML + JavaScript（前端，可选）

### 8.2 功能

- 运行历史列表（时间、状态、耗时）
- 每次运行的详细日志查看（可展开查看）
- Artifacts 下载

### 8.3 运行方式

独立命令启动：

```bash
python -m mini_ci serve
```

默认监听 `http://localhost:8000`

---

## 9. CLI 命令

### 9.1 可用命令

```bash
# 运行流水线
python -m mini_ci run [--config .ci-pipeline.yml]

# 验证配置文件
python -m mini_ci validate [--config .ci-pipeline.yml]

# 启动 Web 界面（Sprint 3）
python -m mini_ci serve [--host 0.0.0.0] [--port 8000]
```

### 9.2 默认配置

- 默认配置文件：`.ci-pipeline.yml`（当前工作目录）

---

## 10. Sprint 划分与交付

### Sprint 1 - 核心执行引擎

- [ ] 读取 `.ci-pipeline.yml` 文件，解析成阶段和步骤的列表
- [ ] 每个步骤是一个 shell 命令（可指定 cmd、workdir、env）
- [ ] 串行执行阶段，同一阶段内的步骤可配置为串行或并行（多线程）
- [ ] 执行过程实时输出日志（带时间戳和阶段/步骤标签）
- [ ] 最后输出成功/失败步骤的摘要，返回非 0 退出码如果有失败

### Sprint 2 - 条件执行与增强功能

- [ ] 支持条件执行 `if: success() / if: failure() / if: always()`
- [ ] 支持简单的工件（artifacts）收集：将指定文件或目录复制到 `artifacts/` 目录
- [ ] 步骤超时控制
- [ ] 配置验证：在运行前检查 YAML 结构是否合法

### Sprint 3 - 扩展功能

- [ ] 支持包含子流水线（include 另一个 YAML）
- [ ] 触发模式：手动触发、定时触发（内置 cron 解析）
- [ ] 简单的 Web 界面查看运行历史和日志

---

## 11. 非功能需求

### 11.1 性能

- 并行步骤使用多线程执行
- 线程池大小 = 步骤数量

### 11.2 兼容性

- Python 3.9+
- Windows、Linux、macOS 跨平台支持
- 使用 `subprocess` 模块执行 shell 命令，注意跨平台兼容性

### 11.3 依赖

- `pyyaml` - YAML 配置文件解析
- `fastapi` - Web 界面（Sprint 3）
- `uvicorn` - ASGI 服务器（Sprint 3）
- `croniter` - Cron 表达式解析（Sprint 3，可选）

---

## 12. 不包含的功能

- 插件机制
- 远程 include（仅本地文件）
- 复杂的依赖管理
- 分布式执行
- 用户认证（Web 界面）
- 实时日志查看（Web 界面）
- Pipeline 配置可视化（Web 界面）
- 过期清理（Artifacts）
- 日志文件输出
- 日志级别分级
