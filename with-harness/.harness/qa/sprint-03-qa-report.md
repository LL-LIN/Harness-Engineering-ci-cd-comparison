# Sprint 3 QA Report: Extended Features

## Sprint Information

| Item | Value |
|------|-------|
| Sprint | 3 |
| Sprint Name | Extended Features |
| Date | 2026-04-25 |
| QA Evaluator | Evaluator Write QA Agent |
| Result | **FAIL** |

---

## Executive Summary

Sprint 3 实现了微型 CI/CD 流水线引擎的扩展功能，包括 include 子流水线、cron 触发、allow_failure、when: manual、depends_on 和报告生成。核心功能基本实现，但存在一个严重问题：**报告生成功能失败**，原因是 `pipeline.py` 和 `reporter.py` 之间的数据格式不匹配。此外，**Sprint 3 的测试文件完全缺失**，导致代码覆盖率不达标。

---

## Acceptance Criteria Verification

### 5.1 功能验收

#### Include 子流水线功能

| ID | Criteria | Status | Evidence |
|----|----------|--------|----------|
| AC-01 | `include` 字段正确加载子流水线 YAML 文件 | **PASS** | `include.py` 实现了 `load_included_pipeline()`，测试显示能正确加载 `examples/includes/build-steps.yml` |
| AC-02 | Included stages 合并到主流水线 stages 前面 | **PASS** | 测试显示合并后 stages 顺序为 `[build, deploy]`，build 是 include 的子流水线 |
| AC-03 | Include 合并后检测并拒绝重复的 stage 名称 | **PASS** | 测试显示当 include 的 stage 名称与主流水线重复时，正确抛出 `ValueError: Duplicate stage names found after include merge` |
| AC-04 | 支持嵌套 include（子流水线也包含 include） | **PASS** | `include.py` 中 `load_included_pipeline()` 递归调用自身处理嵌套 include，有 MAX_INCLUDE_DEPTH = 5 限制 |
| AC-05 | 检测并拒绝循环 include（A -> B -> A） | **PASS** | 使用 `visited` set 跟踪已处理的文件，检测到循环时抛出 `ValueError: Circular include detected` |
| AC-06 | Include 文件路径不存在时报错 | **PASS** | `include.py` 第 56-57 行检查文件存在性，不存在时抛出 `FileNotFoundError` |

#### Cron 触发功能

| ID | Criteria | Status | Evidence |
|----|----------|--------|----------|
| AC-07 | `trigger.schedule` 支持标准 5 位 cron 表达式 | **PASS** | `trigger.py` 使用 `croniter` 库解析标准 cron 表达式 |
| AC-08 | `trigger.schedule` 支持特殊字符串（`@daily`、`@hourly` 等） | **PASS** | `trigger.py` 第 16-25 行定义了 `SPECIAL_STRINGS` 映射，测试显示正确扩展 `@daily` -> `0 0 * * *` |
| AC-09 | `should_trigger()` 函数在触发时间返回 True | **PASS** | `trigger.py` 第 41-81 行实现，检查当前时间是否在触发时间的 1 分钟内 |

#### allow_failure 功能

| ID | Criteria | Status | Evidence |
|----|----------|--------|----------|
| AC-10 | `allow_failure: true` 步骤失败不影响流水线结果 | **PASS** | 测试显示：failing-step 失败（exit code 1）但流水线退出码为 0，日志显示 `Step failed but allow_failure is set` |
| AC-11 | `allow_failure: true` 步骤在日志中标记为 allowed failure | **PASS** | 执行摘要显示 `FAILED (ALLOWED)`，明确标记了 allowed failure |
| AC-12 | `allow_failure: false`（默认）步骤失败导致流水线失败 | **PASS** | 默认步骤失败时，`failure_count` 增加，流水线返回退出码 1 |

#### when: manual 功能

| ID | Criteria | Status | Evidence |
|----|----------|--------|----------|
| AC-13 | `when: manual` 步骤默认不自动执行，等待确认 | **PASS** | `pipeline.py` 第 492-525 行实现，检查 `should_execute_manual_step()` 返回值 |
| AC-14 | `MINI_CI_SKIP_MANUAL=true` 时跳过所有 manual 步骤 | **PASS** | 测试使用 `MINI_CI_SKIP_MANUAL=true` 运行，日志显示 `Manual step 'xxx' skipped (MINI_CI_SKIP_MANUAL=true or non-interactive)` |
| AC-15 | `MINI_CI_CONFIRM_MANUAL=true` 时自动确认所有 manual 步骤 | **PASS** | `pipeline.py` 第 139-140 行检查环境变量，存在时返回 "execute" |
| AC-16 | 非交互式环境中 manual 步骤默认跳过并警告 | **PASS** | `pipeline.py` 第 143-145 行检查 `sys.stdin.isatty()`，非 TTY 时返回 "skip" |

#### depends_on 功能

| ID | Criteria | Status | Evidence |
|----|----------|--------|----------|
| AC-17 | `depends_on` 正确解析步骤依赖顺序 | **PASS** | 测试显示 `resolve_step_order()` 返回正确顺序 `[compile, test, deploy]` |
| AC-18 | `depends_on` 依赖的步骤失败时，当前步骤跳过 | **PASS** | `pipeline.py` 第 345-370 行检查依赖失败，失败时跳过步骤并标记 `skipped: True` |
| AC-19 | 检测并拒绝循环依赖（A 依赖 B，B 依赖 A） | **PASS** | 测试显示循环依赖时 `validate_step_dependencies()` 返回错误：`Circular dependency detected` |
| AC-20 | `depends_on` 引用不存在的步骤时报错 | **PASS** | `pipeline.py` 第 46-52 行检查依赖是否存在，不存在时返回错误消息 |

#### 执行报告功能

| ID | Criteria | Status | Evidence |
|----|----------|--------|----------|
| AC-21 | 执行完成后生成 `pipeline-report.json` 文件 | **FAIL** | **报告生成失败**。错误：`Warning: Failed to generate report: 'name'`。原因：`pipeline.py` 的 `execute_step()` 返回 `step_name` 键，但 `reporter.py` 期望 `name` 键 |
| AC-22 | 报告包含正确的流水线信息（名称、时间、状态） | **FAIL** | 由于报告生成失败，无法验证。代码审查显示 `reporter.py` 正确实现，但数据格式不匹配 |
| AC-23 | 报告包含每个步骤的详细执行信息 | **FAIL** | 由于报告生成失败，无法验证 |
| AC-24 | 报告包含正确的统计信息（成功、失败、跳过数） | **FAIL** | 由于报告生成失败，无法验证 |
| AC-25 | 可通过 `MINI_CI_REPORT_DIR` 环境变量自定义报告目录 | **PASS** | `reporter.py` 第 14-28 行实现 `get_report_dir()`，读取环境变量 `MINI_CI_REPORT_DIR` |

#### 配置验证功能

| ID | Criteria | Status | Evidence |
|----|----------|--------|----------|
| AC-26 | `validate` 命令验证 Sprint 3 新增字段的有效性 | **PASS** | 测试显示 `python -m mini_ci validate --config examples/sprint-03-example.yml` 成功，显示 pipeline 名称、trigger、stages 数量 |
| AC-27 | 配置验证检测 `when` 字段非法值 | **PASS** | `config.py` 第 206-212 行验证 `when` 值必须为 "always" 或 "manual" |
| AC-28 | 配置验证检测 `depends_on` 类型错误 | **PASS** | `config.py` 第 214-227 行验证 `depends_on` 必须为列表，且元素必须为字符串 |

---

## Code Quality Verification (QC)

| ID | Criterion | Status | Notes |
|----|-----------|--------|-------|
| QC-01 | 代码符合 PEP 8 规范 | **PASS** | 代码格式基本符合 PEP 8，使用 4 空格缩进，命名规范 |
| QC-02 | 关键函数有完整的文档字符串（docstring） | **PASS** | 所有新函数都有完整的 docstring，包含 Args、Returns、Raises |
| QC-03 | 核心功能有单元测试覆盖（目标覆盖率 > 80%） | **FAIL** | **Sprint 3 测试文件完全缺失**：`test_include.py`、`test_trigger.py`、`test_reporter.py`、`test_manual.py` 不存在。现有 88 个测试仅覆盖 Sprint 1 和 Sprint 2 功能 |
| QC-04 | 无硬编码路径或配置 | **PASS** | 所有路径使用 `pathlib.Path` 处理，配置通过参数传递 |
| QC-05 | 使用 `pathlib.Path` 进行所有路径处理 | **PASS** | `include.py`、`config.py`、`reporter.py` 都正确使用 `pathlib.Path` |
| QC-06 | Include 处理使用递归但有深度限制 | **PASS** | `include.py` 第 17 行定义 `MAX_INCLUDE_DEPTH = 5`，递归时检查深度 |
| QC-07 | Cron 触发使用可靠的 `croniter` 库 | **PASS** | `trigger.py` 使用成熟的 `croniter` 库解析 cron 表达式 |
| QC-08 | 错误处理完善，验证错误提供清晰的位置信息 | **PASS** | 错误消息包含 stage 名称和 step 名称，如 `[Stage 'test', Step 'xxx']` |
| QC-09 | 遵循模块结构（include.py、trigger.py、reporter.py） | **PASS** | 所有必需模块已创建：`mini_ci/include.py`、`mini_ci/trigger.py`、`mini_ci/reporter.py` |
| QC-10 | Manual 步骤处理考虑非交互式环境 | **PASS** | `pipeline.py` 第 143-145 行检查 `sys.stdin.isatty()`，非交互环境自动跳过 |

---

## Cross-Platform Verification (PC)

| ID | Criterion | Status | Notes |
|----|-----------|--------|-------|
| PC-01 | Include 子流水线在 Windows 上正常工作 | **PASS** | 本次测试在 Windows 平台进行，include 功能正常工作 |
| PC-02 | Include 子流水线在 Linux/macOS 上正常工作 | **NOT TESTED** | 未在其他平台测试 |
| PC-03 | Cron 触发在所有平台上正确解析 | **PASS** | `croniter` 库是跨平台的，本次 Windows 测试通过 |
| PC-04 | Manual 步骤提示在所有平台上正确显示 | **PASS** | 代码使用标准 input() 函数，跨平台兼容 |
| PC-05 | 报告生成在所有平台上输出正确的 JSON 格式 | **FAIL** | 报告生成功能失败，无法验证输出格式 |
| PC-06 | 路径处理在所有平台上使用正确的分隔符 | **PASS** | 使用 `pathlib.Path`，自动处理平台差异 |
| PC-07 | 环境变量读取在所有平台上正常工作 | **PASS** | 使用 `os.environ.get()`，跨平台兼容 |
| PC-08 | `pipeline-report.json` 在所有平台上正确生成 | **FAIL** | 报告生成功能失败 |

---

## Test Results

### Existing Tests

```
============================= test session starts =============================
platform win32 -- Python 3.12.9, pytest-9.0.3
collected 88 items

tests/test_artifacts.py::... PASSED (8 tests)
tests/test_conditions.py::... PASSED (8 tests)
tests/test_config.py::... PASSED (8 tests)
tests/test_logger.py::... PASSED (4 tests)
tests/test_models.py::... PASSED (7 tests)
tests/test_pipeline.py::... PASSED (8 tests)
tests/test_timeout.py::... PASSED (12 tests)
tests/test_validate.py::... PASSED (13 tests)

============================= 88 passed in 1.14s =============================
```

### Missing Sprint 3 Tests

| Test File | Status | Priority |
|-----------|--------|----------|
| `tests/test_include.py` | **MISSING** | High - 测试 include 功能 |
| `tests/test_trigger.py` | **MISSING** | High - 测试 cron 触发功能 |
| `tests/test_reporter.py` | **MISSING** | High - 测试报告生成功能 |
| `tests/test_manual.py` | **MISSING** | Medium - 测试 manual 步骤功能 |

### Code Coverage

- **Current Coverage**: Unknown (Sprint 3 代码未测试)
- **Target Coverage**: > 80%
- **Status**: **FAIL** - Sprint 3 新增代码完全没有测试覆盖

---

## Critical Issues Found

### Issue 1: Report Generation Failure (Severity: Critical)

**Problem**: `pipeline.py` 的 `execute_step()` 函数返回的 step 结果字典使用 `step_name` 作为键，但 `reporter.py` 的 `generate_report()` 函数期望使用 `name` 作为键。这导致报告生成时抛出 `KeyError: 'name'`。

**Location**:
- `mini_ci/pipeline.py` 第 652-664 行: 返回 `step_name` 而不是 `name`
- `mini_ci/reporter.py` 第 117 行: 访问 `step_result["name"]` 但键是 `step_name`

**Impact**: AC-21, AC-22, AC-23, AC-24 全部失败

**Fix Required**:
```python
# In pipeline.py execute_step(), change:
"step_name": step.name,
# To:
"name": step.name,

# Also change "stage_name" to "stage" if reporter expects that
```

### Issue 2: Missing Test Files (Severity: High)

**Problem**: Sprint 3 的测试文件完全缺失，导致代码覆盖率不达标。

**Missing Files**:
- `tests/test_include.py`
- `tests/test_trigger.py`
- `tests/test_reporter.py`
- `tests/test_manual.py`

**Impact**: QC-03 失败，代码覆盖率 < 80%

**Fix Required**: 创建上述测试文件，覆盖 Sprint 3 所有新功能。

---

## Verification of Implementation Against Contract

### Files Created/Modified

| File | Status | Contract Requirement |
|------|--------|---------------------|
| `mini_ci/__init__.py` | Exists | Required |
| `mini_ci/__main__.py` | Exists | Required |
| `mini_ci/cli.py` | Exists, Updated | Required - Added `trigger` command |
| `mini_ci/config.py` | Exists, Updated | Required - Parse all new fields |
| `mini_ci/pipeline.py` | Exists, Updated | Required - Handle new features |
| `mini_ci/models.py` | Exists, Updated | Required - New fields added |
| `mini_ci/logger.py` | Exists | Required |
| `mini_ci/include.py` | **Exists** | **NEW - Sprint 3** |
| `mini_ci/trigger.py` | **Exists** | **NEW - Sprint 3** |
| `mini_ci/reporter.py` | **Exists** | **NEW - Sprint 3** |
| `mini_ci/conditions.py` | Exists | From Sprint 2 |
| `mini_ci/artifacts.py` | Exists | From Sprint 2 |
| `mini_ci/timeout.py` | Exists | From Sprint 2 |
| `mini_ci/utils.py` | Exists | Required |

### Examples Created

| File | Status |
|------|--------|
| `examples/sprint-03-example.yml` | Exists |
| `examples/includes/build-steps.yml` | Exists |

---

## Pre-existing Test Results

All 88 pre-existing tests pass:

```
tests/test_artifacts.py::... PASSED
tests/test_conditions.py::... PASSED
tests/test_config.py::... PASSED
tests/test_logger.py::... PASSED
tests/test_models.py::... PASSED
tests/test_pipeline.py::... PASSED
tests/test_timeout.py::... PASSED
tests/test_validate.py::... PASSED
```

---

## Functional Test Results (Manual Testing)

### Include Functionality
- **Test**: Load and merge include files
- **Result**: PASS
- **Evidence**: `merge_pipeline_config()` correctly merges stages from `examples/includes/build-steps.yml` into `examples/sprint-03-example.yml`

### Trigger Functionality
- **Test**: Parse cron expressions and special strings
- **Result**: PASS
- **Evidence**: `expand_special_string("@daily")` returns `"0 0 * * *"`, `should_trigger("@reboot")` returns `True`

### allow_failure Functionality
- **Test**: Pipeline succeeds even with failing step (allow_failure=True)
- **Result**: PASS
- **Evidence**: Test pipeline with `allow_failure: true` on failing step returned exit code 0

### when: manual Functionality
- **Test**: Manual steps skipped with MINI_CI_SKIP_MANUAL=true
- **Result**: PASS
- **Evidence**: Running with `MINI_CI_SKIP_MANUAL=true` correctly skipped manual steps

### depends_on Functionality
- **Test**: Step order resolution and circular dependency detection
- **Result**: PASS
- **Evidence**: `resolve_step_order()` returns correct order, `validate_step_dependencies()` detects circular dependencies

### Report Generation
- **Test**: Generate pipeline-report.json after execution
- **Result**: **FAIL**
- **Evidence**: Error `Warning: Failed to generate report: 'name'` due to key mismatch between `pipeline.py` and `reporter.py`

---

## Definition of Done Checklist

| Item | Status | Notes |
|------|--------|-------|
| 1. 所有代码文件已创建/修改并实现上述功能 | **PASS** | 所有必需文件已创建 |
| 2. 所有验收标准（AC-01 至 AC-28）已通过验证 | **FAIL** | AC-21 至 AC-24 失败 |
| 3. 代码质量验收（QC-01 至 QC-10）已满足 | **FAIL** | QC-03 失败 |
| 4. 跨平台验收（PC-01 至 PC-08）已验证 | **PARTIAL** | 仅在 Windows 测试，PC-05/PC-08 失败 |
| 5. 所有测试已通过（单元测试 + 集成测试） | **FAIL** | Sprint 3 测试缺失 |
| 6. `python -m mini_ci validate --config examples/sprint-03-example.yml` | **PASS** | 正确验证配置 |
| 7. `python -m mini_ci run --config examples/sprint-03-example.yml` | **PARTIAL** | 执行成功但报告生成失败 |
| 8. Include 子流水线正确合并 stages | **PASS** | 测试验证通过 |
| 9. Cron 触发配置正确解析 | **PASS** | 测试验证通过 |
| 10. `allow_failure` 和 `when: manual` 正确工作 | **PASS** | 测试验证通过 |
| 11. `depends_on` 正确解析步骤依赖 | **PASS** | 测试验证通过 |
| 12. 执行完成后生成 `pipeline-report.json` | **FAIL** | 报告生成失败 |
| 13. 代码覆盖率 > 80% | **FAIL** | Sprint 3 代码未测试 |

---

## Recommendations

### Immediate Fixes Required

1. **Fix Report Generation Bug** (Priority: Critical)
   - Update `pipeline.py` `execute_step()` to return `"name"` instead of `"step_name"`
   - Update `execute_stage_sequential()` and `execute_stage_parallel()` to use consistent key names
   - Test report generation end-to-end

2. **Create Sprint 3 Test Files** (Priority: High)
   - Create `tests/test_include.py` with tests for:
     - Loading include files
     - Merging stages
     - Duplicate stage detection
     - Circular include detection
     - Nested includes
   - Create `tests/test_trigger.py` with tests for:
     - Cron expression parsing
     - Special string expansion
     - should_trigger() function
     - get_next_run_time() function
   - Create `tests/test_reporter.py` with tests for:
     - Report structure
     - Step status determination
     - Summary statistics
     - Custom report directory
   - Create `tests/test_manual.py` with tests for:
     - should_execute_manual_step() logic
     - Environment variable handling

### Future Improvements

1. Add integration tests that run full pipelines
2. Test on Linux/macOS platforms
3. Add more edge case tests
4. Consider adding type checking with mypy

---

## Final Result

```
Result: FAIL
```

### Summary of Failures

1. **AC-21 to AC-24**: Report generation fails due to data format mismatch between `pipeline.py` and `reporter.py`
2. **QC-03**: Test coverage < 80% (Sprint 3 tests missing)
3. **Definition of Done**: Items 2, 3, 5, 12, 13 not met

### Conditions for PASS

To achieve PASS status, the following MUST be fixed:

1. Fix the `step_name` vs `name` key mismatch bug in report generation
2. Create all missing Sprint 3 test files (`test_include.py`, `test_trigger.py`, `test_reporter.py`, `test_manual.py`)
3. Achieve > 80% code coverage for Sprint 3 code
4. Verify report generation works correctly (AC-21 through AC-24 PASS)

---

## QA Signature

| Role | Name/ID | Date |
|------|---------|------|
| QA Evaluator | Evaluator Write QA Agent | 2026-04-25 |
| Result | **FAIL** | |

---

## Appendix: Code Review Notes

### Positive Findings

1. Code structure follows the contract's module design
2. Docstrings are complete with Args/Returns/Raises sections
3. Path handling uses `pathlib.Path` consistently
4. Error messages include contextual information (stage/step names)
5. Circular dependency detection implemented for both includes and step dependencies
6. MAX_INCLUDE_DEPTH limit prevents infinite recursion
7. Environment variable handling for manual steps is well implemented

### Negative Findings

1. **Critical**: Key name mismatch between `pipeline.py` and `reporter.py`
2. **High**: No tests for Sprint 3 features
3. **Medium**: Some duplicated code in `execute_stage_sequential()` and `execute_stage_parallel()` for dependency checking
