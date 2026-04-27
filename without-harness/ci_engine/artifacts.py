"""工件收集功能"""

import os
import shutil
import glob
from typing import Optional


def collect_artifacts(artifacts_config: dict, workdir: str = ".") -> list[str]:
    """
    收集工件到目标目录

    Args:
        artifacts_config: 工件配置，包含 paths 和 output
        workdir: 工作目录

    Returns:
        list[str]: 收集的工件路径列表
    """
    if not artifacts_config:
        return []

    paths = artifacts_config.get("paths", [])
    output_dir = artifacts_config.get("output", "artifacts")

    # 确保输出目录存在
    output_path = os.path.abspath(os.path.join(workdir, output_dir))
    os.makedirs(output_path, exist_ok=True)

    collected = []

    for pattern in paths:
        # 在工作目录中查找匹配的文件
        search_path = os.path.join(workdir, pattern)

        # 使用 glob 匹配文件
        matched_files = glob.glob(search_path, recursive=True)

        for src_file in matched_files:
            if os.path.isfile(src_file):
                # 计算相对路径以保持目录结构
                rel_path = os.path.relpath(src_file, workdir)
                dst_file = os.path.join(output_path, rel_path)
                dst_dir = os.path.dirname(dst_file)

                if dst_dir:
                    os.makedirs(dst_dir, exist_ok=True)

                shutil.copy2(src_file, dst_file)
                collected.append(dst_file)
            elif os.path.isdir(src_file):
                # 如果是目录，复制整个目录
                dir_name = os.path.basename(src_file)
                dst_dir = os.path.join(output_path, dir_name)

                if os.path.exists(dst_dir):
                    shutil.rmtree(dst_dir)

                shutil.copytree(src_file, dst_dir)
                collected.append(dst_dir)

    return collected
