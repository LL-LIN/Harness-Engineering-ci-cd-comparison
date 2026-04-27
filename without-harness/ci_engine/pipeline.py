"""主引擎 - 流水线执行"""

from typing import Optional

from .models import Pipeline, Stage
from .executor import execute_stage
from .logger import log_pipeline_summary, log_stage_start, log_stage_end, log_info, log_error
from .config import load_include_pipelines


class PipelineResult:
    """流水线执行结果"""

    def __init__(self, pipeline_name: str):
        self.pipeline_name = pipeline_name
        self.stage_results = []
        self.success = True

    def add_stage_result(self, stage_name: str, step_results: list) -> None:
        """添加阶段结果"""
        stage_success = all(r.success for r in step_results)
        self.stage_results.append({
            "stage": stage_name,
            "steps": [
                {
                    "step": r.step_name,
                    "success": r.success,
                    "return_code": r.return_code,
                    "error": r.error,
                }
                for r in step_results
            ],
            "success": stage_success,
        })
        if not stage_success:
            self.success = False

    def get_exit_code(self) -> int:
        """获取退出码"""
        return 0 if self.success else 1


def run_pipeline(pipeline: Pipeline) -> int:
    """
    运行流水线

    Args:
        pipeline: 流水线对象

    Returns:
        int: 退出码 (0=成功, 非0=有失败)
    """
    log_info(f"开始执行流水线: {pipeline.name}")

    result = PipelineResult(pipeline.name)

    # 执行每个阶段
    for stage in pipeline.stages:
        log_stage_start(stage.name)

        # 执行阶段（串行执行阶段）
        step_results = execute_stage(stage, context={"last_success": True})

        result.add_stage_result(stage.name, step_results)

        stage_success = all(r.success for r in step_results)
        log_stage_end(stage.name, stage_success)

        # 如果阶段失败，可以根据需要决定是否继续
        # 这里选择继续执行后续阶段

    # 执行 include 的子流水线
    if pipeline.include:
        base_dir = "."  # 可以根据需要调整
        log_info(f"加载 {len(pipeline.include)} 个子流水线")
        sub_pipelines = load_include_pipelines(base_dir, pipeline.include)
        for sub_pipeline in sub_pipelines:
            log_info(f"执行子流水线: {sub_pipeline.name}")
            sub_exit_code = run_pipeline(sub_pipeline)
            if sub_exit_code != 0:
                result.success = False

    # 输出摘要
    log_pipeline_summary(result.stage_results)

    return result.get_exit_code()
