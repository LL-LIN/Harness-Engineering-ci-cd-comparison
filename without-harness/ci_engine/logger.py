"""日志系统 - 带时间戳和标签的输出"""

import sys
import time
from datetime import datetime


def _timestamp() -> str:
    """生成时间戳字符串"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_step_start(stage_name: str, step_name: str) -> None:
    """记录步骤开始"""
    print(f"[{_timestamp()}] [{stage_name}:{step_name}] 开始执行")


def log_step_output(line: str, stage_name: str, step_name: str) -> None:
    """记录步骤输出"""
    line = line.rstrip()
    if line:
        print(f"[{_timestamp()}] [{stage_name}:{step_name}] {line}")


def log_step_result(stage_name: str, step_name: str, success: bool, return_code: int = 0) -> None:
    """记录步骤执行结果"""
    status = "成功" if success else "失败"
    print(f"[{_timestamp()}] [{stage_name}:{step_name}] {status} (退出码: {return_code})")


def log_stage_start(stage_name: str) -> None:
    """记录阶段开始"""
    print(f"\n[{_timestamp()}] ========== 开始阶段: {stage_name} ==========\n")


def log_stage_end(stage_name: str, success: bool) -> None:
    """记录阶段结束"""
    status = "成功" if success else "失败"
    print(f"\n[{_timestamp()}] ========== 阶段 {stage_name} {status} ==========\n")


def log_pipeline_summary(results: list[dict]) -> None:
    """输出流水线执行摘要"""
    print(f"\n[{_timestamp()}] ========== 流水线执行摘要 ==========")

    total_steps = sum(len(stage_result["steps"]) for stage_result in results)
    success_steps = sum(
        1 for stage_result in results
        for step_result in stage_result["steps"]
        if step_result["success"]
    )

    print(f"总步骤数: {total_steps}")
    print(f"成功步骤: {success_steps}")
    print(f"失败步骤: {total_steps - success_steps}")

    print("\n各阶段详情:")
    for stage_result in results:
        stage_name = stage_result["stage"]
        print(f"\n  [{stage_name}]")
        for step_result in stage_result["steps"]:
            status = "[PASS]" if step_result["success"] else "[FAIL]"
            print(f"    {status} {step_result['step']} (退出码: {step_result.get('return_code', 'N/A')})")
            if not step_result["success"] and step_result.get("error"):
                print(f"      错误: {step_result['error']}")

    overall = "成功" if success_steps == total_steps else "失败"
    print(f"\n[{_timestamp()}] ========== 流水线执行{overall} ==========\n")


def log_info(message: str) -> None:
    """记录信息"""
    print(f"[{_timestamp()}] [INFO] {message}")


def log_error(message: str) -> None:
    """记录错误"""
    print(f"[{_timestamp()}] [ERROR] {message}", file=sys.stderr)
