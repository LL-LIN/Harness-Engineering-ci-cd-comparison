"""Cron 定时触发功能"""

import re
import time
from datetime import datetime, timedelta
from typing import Optional


def parse_cron_expression(cron_expr: str) -> dict:
    """
    解析 cron 表达式

    Cron 格式: minute hour day month day_of_week
    支持: * (任意), */n (步长), 1,2,3 (列表), 1-5 (范围)

    Args:
        cron_expr: cron 表达式字符串，如 "0 * * * *"

    Returns:
        dict: 包含各字段解析结果的字典
    """
    parts = cron_expr.strip().split()
    if len(parts) != 5:
        raise ValueError(f"无效的 cron 表达式: {cron_expr}")

    return {
        "minute": parts[0],
        "hour": parts[1],
        "day": parts[2],
        "month": parts[3],
        "day_of_week": parts[4],
    }


def _match_field(field: str, value: int, max_val: int = 59) -> bool:
    """
    检查字段是否匹配

    Args:
        field: cron 字段值
        value: 当前值
        max_val: 最大值（用于 */n 的计算）

    Returns:
        bool: 是否匹配
    """
    if field == "*":
        return True

    # 处理步长: */n
    if field.startswith("*/"):
        step = int(field[2:])
        return value % step == 0

    # 处理列表: 1,3,5
    if "," in field:
        return value in [int(v) for v in field.split(",")]

    # 处理范围: 1-5
    if "-" in field:
        start, end = map(int, field.split("-"))
        return start <= value <= end

    # 精确匹配
    return value == int(field)


def should_run(cron_expr: str, dt: Optional[datetime] = None) -> bool:
    """
    检查在指定时间是否应该运行

    Args:
        cron_expr: cron 表达式
        dt: 检查的时间，默认为当前时间

    Returns:
        bool: 是否应该运行
    """
    if dt is None:
        dt = datetime.now()

    cron = parse_cron_expression(cron_expr)

    # 检查各字段
    if not _match_field(cron["minute"], dt.minute):
        return False
    if not _match_field(cron["hour"], dt.hour, 23):
        return False
    if not _match_field(cron["day"], dt.day, 31):
        return False
    if not _match_field(cron["month"], dt.month, 12):
        return False
    if not _match_field(cron["day_of_week"], dt.weekday(), 6):
        return False

    return True


def get_next_run_time(cron_expr: str, dt: Optional[datetime] = None) -> datetime:
    """
    获取下次运行时间

    Args:
        cron_expr: cron 表达式
        dt: 起始时间，默认为当前时间

    Returns:
        datetime: 下次运行时间
    """
    if dt is None:
        dt = datetime.now()

    # 从下一分钟开始检查
    check_time = dt + timedelta(minutes=1)
    check_time = check_time.replace(second=0, microsecond=0)

    # 最多检查未来一年
    max_time = dt + timedelta(days=365)

    while check_time < max_time:
        if should_run(cron_expr, check_time):
            return check_time

        check_time += timedelta(minutes=1)

    raise ValueError("无法找到下次运行时间")


def run_with_cron(cron_expr: str, run_func, stop_event=None) -> None:
    """
    根据 cron 表达式定时运行函数

    Args:
        cron_expr: cron 表达式
        run_func: 要运行的函数
        stop_event: 可选，threading.Event 用于停止定时任务
    """
    print(f"启动 cron 调度: {cron_expr}")
    print(f"下次运行时间: {get_next_run_time(cron_expr)}")

    while True:
        now = datetime.now()

        if should_run(cron_expr, now):
            print(f"\n[{now}] 触发定时执行...")
            run_func()

            # 避免同一分钟内重复执行
            time.sleep(60)

        # 检查是否需要停止
        if stop_event and stop_event.is_set():
            print("收到停止信号，退出 cron 调度")
            break

        # 每分钟检查一次
        time.sleep(30)
