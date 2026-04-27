"""步骤执行器 - 执行单个步骤和整个阶段"""

import os
import subprocess
import threading
import time
from typing import Optional, Callable

from .models import Step, Stage
from .logger import log_step_start, log_step_output, log_step_result, log_error
from .conditions import evaluate_condition
from .artifacts import collect_artifacts


class StepResult:
    """步骤执行结果"""

    def __init__(self, step_name: str, success: bool, return_code: int = 0,
                 error: str = None, output: str = ""):
        self.step_name = step_name
        self.success = success
        self.return_code = return_code
        self.error = error
        self.output = output


def execute_step(step: Step, context: dict, stage_name: str) -> StepResult:
    """
    执行单个步骤

    Args:
        step: 步骤对象
        context: 执行上下文
        stage_name: 阶段名称

    Returns:
        StepResult: 执行结果
    """
    # 检查条件
    if not evaluate_condition(step.if_condition, context):
        return StepResult(
            step_name=step.name,
            success=True,
            return_code=0,
            output=f"跳过步骤 (条件不满足: {step.if_condition})"
        )

    log_step_start(stage_name, step.name)

    # 准备环境变量
    env = os.environ.copy()
    if step.env:
        env.update(step.env)

    # 准备工作目录
    workdir = step.workdir if os.path.isabs(step.workdir) else os.path.abspath(step.workdir)

    if not os.path.exists(workdir):
        error_msg = f"工作目录不存在: {workdir}"
        log_error(error_msg)
        return StepResult(step_name=step.name, success=False, error=error_msg)

    try:
        # 执行命令 - 使用二进制模式读取，手动处理编码
        process = subprocess.Popen(
            step.cmd,
            shell=True,
            cwd=workdir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )

        output_lines = []
        timeout = step.timeout

        def decode_line(line_bytes):
            """解码字节行，处理编码问题"""
            try:
                return line_bytes.decode('utf-8')
            except UnicodeDecodeError:
                try:
                    return line_bytes.decode('gbk', errors='replace')
                except UnicodeDecodeError:
                    return line_bytes.decode('utf-8', errors='replace')

        # 实时读取输出
        start_time = time.time()
        while True:
            # 检查超时
            if timeout and (time.time() - start_time) > timeout:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                error_msg = f"步骤超时 (>{timeout}秒)"
                log_error(error_msg)
                return StepResult(
                    step_name=step.name,
                    success=False,
                    return_code=-1,
                    error=error_msg,
                    output="\n".join(output_lines)
                )

            # 读取输出
            line_bytes = process.stdout.readline()
            if line_bytes:
                line = decode_line(line_bytes)
                output_lines.append(line.rstrip())
                log_step_output(line, stage_name, step.name)
            elif process.poll() is not None:
                break

            time.sleep(0.01)

        # 等待进程结束
        process.wait()

        # 读取剩余输出
        remaining = process.stdout.read()
        if remaining:
            for line_bytes in remaining.splitlines():
                line = decode_line(line_bytes)
                output_lines.append(line)
                log_step_output(line, stage_name, step.name)

        success = process.returncode == 0
        return_code = process.returncode or 0

        log_step_result(stage_name, step.name, success, return_code)

        # 收集工件（如果配置了）
        if success and step.artifacts:
            try:
                collected = collect_artifacts(step.artifacts, workdir)
                if collected:
                    log_step_output(f"收集了 {len(collected)} 个工件", stage_name, step.name)
            except Exception as e:
                log_error(f"收集工件失败: {e}")

        return StepResult(
            step_name=step.name,
            success=success,
            return_code=return_code,
            output="\n".join(output_lines)
        )

    except Exception as e:
        error_msg = str(e)
        log_error(f"执行步骤失败: {error_msg}")
        return StepResult(
            step_name=step.name,
            success=False,
            return_code=-1,
            error=error_msg
        )


def execute_stage(stage: Stage, context: dict) -> list[StepResult]:
    """
    执行整个阶段（支持并行执行）

    Args:
        stage: 阶段对象
        context: 执行上下文

    Returns:
        list[StepResult]: 执行结果列表
    """
    if stage.parallel:
        return _execute_stage_parallel(stage, context)
    else:
        return _execute_stage_sequential(stage, context)


def _execute_stage_sequential(stage: Stage, context: dict) -> list[StepResult]:
    """串行执行阶段内的步骤"""
    results = []

    for step in stage.steps:
        # 更新上下文
        context["last_success"] = len(results) == 0 or all(r.success for r in results)

        result = execute_step(step, context, stage.name)
        results.append(result)

        # 如果步骤失败且条件是 success()，可以决定是否继续
        if not result.success and step.if_condition == "success()":
            # 检查是否需要继续执行后续步骤
            # 这里可以根据需要决定是否中断
            pass

    return results


def _execute_stage_parallel(stage: Stage, context: dict) -> list[StepResult]:
    """并行执行阶段内的步骤"""
    results = []
    threads = []
    lock = threading.Lock()

    def _run_step(step, ctx):
        # 每个线程需要自己的上下文副本
        thread_ctx = ctx.copy()
        thread_ctx["last_success"] = len(results) == 0 or all(r.success for r in results)

        result = execute_step(step, thread_ctx, stage.name)
        with lock:
            results.append(result)

    for step in stage.steps:
        thread = threading.Thread(
            target=_run_step,
            args=(step, context)
        )
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join()

    return results
