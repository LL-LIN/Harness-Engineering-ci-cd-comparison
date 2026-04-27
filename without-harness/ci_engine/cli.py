"""命令行入口"""

import sys
import argparse
import os

from .config import load_pipeline, validate_config
from .pipeline import run_pipeline
from .logger import log_info, log_error


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        prog="ci_engine",
        description="微型 CI/CD 流水线引擎"
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # run 命令
    run_parser = subparsers.add_parser("run", help="运行流水线")
    run_parser.add_argument(
        "-c", "--config",
        default=".ci-pipeline.yml",
        help="配置文件路径 (默认: .ci-pipeline.yml)"
    )

    # validate 命令
    validate_parser = subparsers.add_parser("validate", help="验证配置文件")
    validate_parser.add_argument(
        "-c", "--config",
        default=".ci-pipeline.yml",
        help="配置文件路径 (默认: .ci-pipeline.yml)"
    )

    # cron 命令
    cron_parser = subparsers.add_parser("cron", help="定时运行流水线")
    cron_parser.add_argument(
        "-c", "--config",
        default=".ci-pipeline.yml",
        help="配置文件路径 (默认: .ci-pipeline.yml)"
    )
    cron_parser.add_argument(
        "--cron",
        help="Cron 表达式 (覆盖配置文件中的设置)"
    )

    # web 命令
    web_parser = subparsers.add_parser("web", help="启动 Web 界面")
    web_parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="监听地址 (默认: 127.0.0.1)"
    )
    web_parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="监听端口 (默认: 5000)"
    )

    return parser


def cmd_run(args: argparse.Namespace) -> int:
    """运行流水线命令"""
    config_path = args.config

    if not os.path.exists(config_path):
        log_error(f"配置文件不存在: {config_path}")
        return 1

    try:
        pipeline = load_pipeline(config_path)
        log_info(f"已加载流水线: {pipeline.name}")
    except Exception as e:
        log_error(f"加载流水线失败: {e}")
        return 1

    return run_pipeline(pipeline)


def cmd_validate(args: argparse.Namespace) -> int:
    """验证配置文件命令"""
    config_path = args.config

    if not os.path.exists(config_path):
        log_error(f"配置文件不存在: {config_path}")
        return 1

    try:
        import yaml
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        is_valid, error_msg = validate_config(config)

        if is_valid:
            print(f"配置文件 {config_path} 验证通过")
            return 0
        else:
            log_error(f"配置验证失败: {error_msg}")
            return 1

    except yaml.YAMLError as e:
        log_error(f"YAML 解析失败: {e}")
        return 1
    except Exception as e:
        log_error(f"验证失败: {e}")
        return 1


def cmd_cron(args: argparse.Namespace) -> int:
    """定时运行流水线命令"""
    config_path = args.config

    if not os.path.exists(config_path):
        log_error(f"配置文件不存在: {config_path}")
        return 1

    try:
        import yaml
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        pipeline_config = config.get("pipeline", {})
        trigger = pipeline_config.get("trigger", {})

        # 使用命令行参数或配置文件中的 cron 表达式
        cron_expr = args.cron or trigger.get("cron")

        if not cron_expr:
            log_error("未找到 cron 表达式，请在配置文件中设置 trigger.cron 或使用 --cron 参数")
            return 1

        # 导入 cron 模块
        from .cron import run_with_cron

        # 定义运行函数
        def run_func():
            pipeline = load_pipeline(config_path)
            run_pipeline(pipeline)

        # 启动 cron 调度
        run_with_cron(cron_expr, run_func)

        return 0

    except KeyboardInterrupt:
        print("\n收到中断信号，退出...")
        return 0
    except Exception as e:
        log_error(f"定时运行失败: {e}")
        return 1


def cmd_web(args: argparse.Namespace) -> int:
    """启动 Web 界面"""
    try:
        from .web import start_web_server
        start_web_server(host=args.host, port=args.port)
        return 0
    except Exception as e:
        log_error(f"启动 Web 服务器失败: {e}")
        return 1


def main() -> int:
    """主入口函数"""
    parser = create_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "run":
        return cmd_run(args)
    elif args.command == "validate":
        return cmd_validate(args)
    elif args.command == "cron":
        return cmd_cron(args)
    elif args.command == "web":
        return cmd_web(args)
    else:
        log_error(f"未知命令: {args.command}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
