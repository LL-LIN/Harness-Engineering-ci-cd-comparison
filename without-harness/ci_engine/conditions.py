"""条件执行逻辑"""

from typing import Callable


def success(context: dict = None) -> bool:
    """之前所有步骤成功"""
    if context is None:
        return True
    return context.get("last_success", True)


def failure(context: dict = None) -> bool:
    """之前有步骤失败"""
    if context is None:
        return False
    return not context.get("last_success", True)


def always(context: dict = None) -> bool:
    """总是执行"""
    return True


def evaluate_condition(condition: str, context: dict) -> bool:
    """
    评估条件表达式

    Args:
        condition: 条件表达式字符串，如 "success()", "failure()", "always()"
        context: 执行上下文，包含 last_success 等信息

    Returns:
        bool: 条件是否满足
    """
    condition = condition.strip()

    # 简单条件解析
    if condition == "success()":
        return success(context)
    elif condition == "failure()":
        return failure(context)
    elif condition == "always()":
        return always(context)
    else:
        # 默认为 success()
        return success(context)
