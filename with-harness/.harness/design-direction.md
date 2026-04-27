# Design Direction: 微型 CI/CD 流水线引擎

## 1. 项目概述

设计一个轻量级、可本地运行的 CI/CD 流水线引擎，通过 YAML 配置文件定义流水线，支持阶段、步骤、环境变量、条件执行和日志输出。

**核心原则**：简单、跨平台、易用

---

## 2. 技术选型

### 2.1 核心技术栈

| 组件 | 技术选型 | 理由 |
|------|----------|------|
| 编程语言 | Python 3.9+ | 项目要求，跨平台支持好 |
| YAML 解析 | PyYAML | Python 生态标准库 |
| Web 框架（Sprint 3） | FastAPI | 现代异步框架，自动生成 API 文档 |
| ASGI 服务器（Sprint 3） | Uvicorn | FastAPI 推荐配套 |
| Cron 解析（Sprint 3） | croniter | 轻量级 cron 表达式解析库 |

### 2.2 项目结构

```
mini_ci/
├── __init__.py
├── __main__.py          # python -m mini_ci 入口
├── cli.py               # CLI 命令解析
├── config.py            # 配置加载与验证
├── pipeline.py          # Pipeline 执行引擎
├── models.py            # 数据模型（Stage, Step 等）
├── logger.py            # 日志输出
├── conditions.py        # 条件执行判断（success/failure/always）
├── artifacts.py         # Artifacts 收集（Sprint 2）
├── timeout.py           # 超时控制（Sprint 2）
├── include.py           # Include 子流水线（Sprint 3）
├── trigger.py           # Cron 触发（Sprint 3）
├── web/
│   ├── __init__.py
│   ├── app.py          # FastAPI 应用
│   ├── routes.py       # API 路由
│   └── static/         # 前端静态文件（可选）
└── utils.py             # 工具函数
```

---

## 3. 核心设计

### 3.1 数据模型

使用 Python dataclass 或 Pydantic 模型定义配置结构：

```python
from dataclasses import dataclass, field
from typing import Optional, List, Dict

@dataclass
class Step:
    name: str
    cmd: str
    workdir: str = "."
    env: Dict[str, str] = field(default_factory=dict)
    if_condition: Optional[str] = None
    timeout: Optional[str] = None
    artifacts: Optional['Artifacts'] = None

@dataclass
class Artifacts:
    paths: List[str]

@dataclass
class Stage:
    name: str
    steps: List[Step]
    parallel: bool = False
    if_condition: Optional[str] = None

@dataclass
class Trigger:
    schedule: str

@dataclass
class Pipeline:
    name: Optional[str] = None
    stages: List[Stage] = field(default_factory=list)
    trigger: Optional[Trigger] = None
    include: List[str] = field(default_factory=list)
```

### 3.2 配置加载与验证

**流程**：
1. 读取 YAML 文件
2. 解析 include 文件（递归）
3. 合并 stages（检查重复名称）
4. 验证结构（必需字段、类型）
5. 返回 Pipeline 对象

**验证规则**：
- `stages` 存在且为数组
- 每个 stage 有唯一的 `name`
- 每个 step 有 `name` 和 `cmd`
- `if` 条件值只能是 `success()` / `failure()` / `always()`
- `timeout` 格式正确（数字或带单位字符串）
- include 文件存在

### 3.3 执行引擎

**执行流程**：

```
加载配置 → 验证配置 → 串行执行 stages
                              ↓
                    对每个 stage:
                    - 检查 if 条件
                    - 如果 parallel=false: 串行执行 steps
                    - 如果 parallel=true: 并行执行 steps（线程池=步骤数）
                              ↓
                    收集所有结果 → 输出摘要 → 返回退出码
```

**并行执行实现**：

```python
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

def execute_stage_parallel(stage):
    """并行执行阶段内的所有步骤"""
    with ThreadPoolExecutor(max_workers=len(stage.steps)) as executor:
        futures = {executor.submit(execute_step, step): step for step in stage.steps}
        results = []
        for future in as_completed(futures):
            results.append(future.result())
        return results
```

**条件执行判断**：

```python
def evaluate_condition(condition: str, pipeline_state: dict) -> bool:
    """评估条件函数"""
    if condition == "success()":
        return pipeline_state["status"] == "success"
    elif condition == "failure()":
        return pipeline_state["status"] == "failure"
    elif condition == "always()":
        return True
    return False
```

### 3.4 日志输出

**实现要点**：
- 使用 `print()` 输出到 stdout
- 时间戳使用 `datetime.now().strftime("%Y-%m-%d %H:%M:%S")`
- 实时输出：使用 `subprocess.Popen` 并实时读取 stdout/stderr

```python
import subprocess
from datetime import datetime

def log(stage_name, step_name, message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"{timestamp} [{stage_name}/{step_name}] {message}")

def execute_step(step):
    log(stage.name, step.name, "Starting step...")
    process = subprocess.Popen(
        step.cmd,
        shell=True,
        cwd=step.workdir,
        env={**os.environ, **step.env},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True
    )
    # 实时输出
    for line in process.stdout:
        print(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} [{stage.name}/{step.name}] {line.rstrip()}")
    process.wait()
    return process.returncode
```

### 3.5 超时控制

**解析超时字符串**：

```python
import re

def parse_timeout(timeout_str: str) -> int:
    """解析超时字符串，返回秒数"""
    if isinstance(timeout_str, (int, float)):
        return int(timeout_str)

    match = re.match(r'^(\d+)(s|m|h)?$', str(timeout_str))
    if not match:
        raise ValueError(f"Invalid timeout format: {timeout_str}")

    value = int(match.group(1))
    unit = match.group(2) or 's'

    if unit == 's':
        return value
    elif unit == 'm':
        return value * 60
    elif unit == 'h':
        return value * 3600
```

**超时执行**：使用 `threading.Timer` 或 `subprocess` 的 timeout 参数

```python
def execute_step_with_timeout(step):
    """带超时的步骤执行"""
    timeout_seconds = parse_timeout(step.timeout) if step.timeout else None

    try:
        result = subprocess.run(
            step.cmd,
            shell=True,
            cwd=step.workdir,
            env={**os.environ, **step.env},
            timeout=timeout_seconds,
            capture_output=True,
            text=True
        )
        return result.returncode
    except subprocess.TimeoutExpired:
        log(stage.name, step.name, f"Step timed out after {timeout_seconds}s")
        return -1
```

### 3.6 Artifacts 收集

**实现**：

```python
import shutil

def collect_artifacts(step, pipeline_name):
    """收集步骤产生的 artifacts"""
    if not step.artifacts:
        return

    artifact_dir = Path("artifacts") / pipeline_name / stage.name / step.name
    artifact_dir.mkdir(parents=True, exist_ok=True)

    for path_pattern in step.artifacts.paths:
        src = Path(step.workdir) / path_pattern
        if src.exists():
            if src.is_dir():
                shutil.copytree(src, artifact_dir / src.name, dirs_exist_ok=True)
            else:
                shutil.copy2(src, artifact_dir)
```

---

## 4. CLI 设计

### 4.1 命令结构

使用 `argparse` 实现 CLI：

```python
# mini_ci/cli.py
import argparse
import sys

def main():
    parser = argparse.ArgumentParser(description="Mini CI/CD Pipeline Engine")
    subparsers = parser.add_subparsers(dest="command")

    # run 命令
    run_parser = subparsers.add_parser("run", help="Run the pipeline")
    run_parser.add_argument("--config", default=".ci-pipeline.yml", help="Config file path")

    # validate 命令
    validate_parser = subparsers.add_parser("validate", help="Validate config file")
    validate_parser.add_argument("--config", default=".ci-pipeline.yml", help="Config file path")

    # serve 命令（Sprint 3）
    serve_parser = subparsers.add_parser("serve", help="Start web server")
    serve_parser.add_argument("--host", default="127.0.0.1", help="Host to bind")
    serve_parser.add_argument("--port", type=int, default=8000, help="Port to bind")

    args = parser.parse_args()

    if args.command == "run":
        run_pipeline(args.config)
    elif args.command == "validate":
        validate_config(args.config)
    elif args.command == "serve":
        start_web_server(args.host, args.port)
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()
```

### 4.2 __main__.py

```python
# mini_ci/__main__.py
from .cli import main
main()
```

---

## 5. Web 界面设计（Sprint 3）

### 5.1 API 设计

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 首页（HTML） |
| GET | `/api/runs` | 获取运行历史列表 |
| GET | `/api/runs/{run_id}` | 获取某次运行的详情 |
| GET | `/api/runs/{run_id}/logs` | 获取某次运行的日志 |
| GET | `/api/artifacts/{run_id}/{stage}/{step}` | 下载 artifacts |

### 5.2 数据存储

简单实现：使用文件存储运行记录

```
.mini_ci/
├── runs/
│   ├── run_20240115_103045.json
│   ├── run_20240115_113022.json
│   └── ...
└── artifacts/
    └── (artifacts 存储)
```

### 5.3 前端页面

简单的 HTML + JavaScript：
- 运行历史列表页面
- 运行详情页面（显示日志）
- Artifacts 下载链接

---

## 6. Include 子流水线实现（Sprint 3）

### 6.1 加载流程

```python
def load_pipeline(config_path: str) -> Pipeline:
    """加载 pipeline 配置，处理 include"""
    base_dir = Path(config_path).parent
    config = load_yaml(config_path)

    # 处理 include
    if "include" in config.get("pipeline", {}):
        included_stages = []
        for include_path in config["pipeline"]["include"]:
            full_path = base_dir / include_path
            if not full_path.exists():
                raise FileNotFoundError(f"Include file not found: {full_path}")
            included = load_yaml(full_path)
            included_stages.extend(included.get("pipeline", {}).get("stages", []))

        # 合并：included stages 在前，主配置 stages 在后
        main_stages = config["pipeline"].get("stages", [])
        all_stages = included_stages + main_stages

        # 检查重复
        stage_names = [s["name"] for s in all_stages]
        if len(stage_names) != len(set(stage_names)):
            raise ValueError("Duplicate stage names found")

        config["pipeline"]["stages"] = all_stages

    return parse_pipeline(config)
```

---

## 7. Cron 触发实现（Sprint 3）

### 7.1 使用 croniter

```python
from croniter import croniter
from datetime import datetime

def should_run(schedule: str) -> bool:
    """检查是否应该运行（简化版，实际需要持久化上次运行时间）"""
    # 解析特殊字符串
    schedule = expand_special_string(schedule)

    # 使用 croniter 计算下次运行时间
    now = datetime.now()
    cron = croniter(schedule, now)
    next_run = cron.get_next(datetime)

    # 简化判断：如果下次运行时间在过去 1 分钟内
    return (next_run - now).total_seconds() < 60
```

### 7.2 触发服务

简单的轮询服务：

```python
import time

def trigger_service():
    """定时检查并触发 pipeline"""
    while True:
        config = load_config()
        if config.trigger:
            if should_run(config.trigger.schedule):
                run_pipeline(config)
        time.sleep(60)  # 每分钟检查一次
```

---

## 8. 跨平台考虑

### 8.1 Shell 命令执行

- 使用 `subprocess` 模块，设置 `shell=True`
- Windows 下使用 `cmd.exe`，Linux/macOS 下使用 `/bin/sh`
- 注意路径分隔符：`Path` 模块自动处理

### 8.2 环境变量

- 使用 `os.environ` 获取当前环境变量
- 步骤执行时合并 `step.env`

---

## 9. 错误处理

### 9.1 配置验证错误

- 输出清晰的错误信息
- 指出具体的问题位置和原因
- 退出码 1

### 9.2 执行错误

- 步骤失败不影响其他步骤（根据 parallel 设置）
- 收集所有错误后统一报告
- 返回非 0 退出码

### 9.3 超时处理

- 超时后终止进程
- 记录超时事件到日志

---

## 10. 测试策略

### 10.1 单元测试

- 配置解析测试
- 条件判断测试
- 超时解析测试
- Include 合并测试

### 10.2 集成测试

- 完整 pipeline 执行测试
- 并行执行测试
- Artifacts 收集测试

---

## 11. 后续扩展方向

以下功能不在当前范围内，但可为未来版本考虑：

- 插件机制
- 远程 include
- 分布式执行
- Web 界面认证
- 实时日志（WebSocket）
- Pipeline 可视化
- 邮件/Slack 通知
- 缓存机制
