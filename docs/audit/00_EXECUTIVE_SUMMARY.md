# DataPrism 1.2.0 代码审计 / Code audit

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

2026-12-13 · 85b40a1 + 本地 build.py 改动 / working-tree build change · Windows

**暂缓发布，暂勿用唯一原件批写。** 关闭覆盖选项后仍可能没有备份，仅改胶卷名会覆盖既有备注和描述，默认 CSV 映射可将镜头型号写成相机型号。三项均以临时照片实写确认。 / **Hold release and keep independent copies.** Disk tests confirmed missing backups after changing settings, overwritten captions and a lens name saved as the camera model.

本次核查 41 个基线 Python 文件，共 8526 行。全量静态扫描，重点跟踪导入、编辑、读写、设置、线程及发布路径。未逐行验证每个分支。 / All 41 baseline Python files were scanned, with focused tracing of active workflows. Branch coverage is incomplete.

|级别 / Priority|项数 / Count|范围 / Scope|
|---|---:|---|
|P0|3|原始元数据与备份 / Original metadata and backups|
|P1|17|功能、部分失败、线程、工具脚本 / Core behavior, job status, threads and verification|
|P2|13|兼容性、设置和发布 / Compatibility, settings and packaging|
|P3|1|缓存增长风险 / Cache growth risk|

共 34 项，28 项观察到对应行为，4 项由代码确认，2 项为待验证风险。排序及编码等属于兼容性或约定差异。61 项针对性检查中 19 项通过，42 项未达预期。多个用例可能对应同一问题。 / Of 34 findings, 28 were observed, four confirmed by inspection and two remain risks. The 42 unmet expectations among 61 checks include overlapping cases and policy assumptions.

**性能 / Performance** 500 张合成 JPEG 两轮读入 1.23–1.80 秒，批写 1.42–1.89 秒。每轮三档合计 636 张的 Model 和 Artist 回读正确。混合错误与复杂映射需要优先处理。 / Each measured run verified two fields on 636 files. Prioritize mixed failures and mapping accuracy.

## 质量评估 / Engineering assessment

评分为本次按风险作出的工程判断，按各维度满分直接扣分，未实测场景不作通过推断。 / Scores are reviewer judgments against the agreed weights. Untested scenarios remain open.

|维度 / Area|得分 / Points|扣分依据 / Deductions|
|---|---:|---|
|功能 / Correctness|10/20|映射、精度、旧值残留 / Mapping, precision, stale state|
|数据安全 / Data protection|6/20|备份失效、备注覆盖、结果误报 / Backup, caption loss, misreporting|
|鲁棒性 / Resilience|7/15|坏配置、缺列、超时 / Settings, malformed rows, timeout|
|Python 实践 / Practices|6/10|空值契约、异常处理 / Nullability and errors|
|Qt 与线程 / Threading|5/10|任务串扰、退出等待 / Job routing and shutdown|
|架构 / Architecture|6/10|转换重复、界面与状态耦合 / Duplicate conversion and state coupling|
|性能 / Performance|8/10|重复扫描与缓存容量 / Repeated scans and cache bounds|
|测试与发布 / Tests and release|1/5|基线缺自动回归、打包缺件 / Missing regression suite and packaging gaps|
|**合计 / Total**|**49/100**|优先处理前三项 / Start with DP-01 to DP-03|

## 导航 / Contents

1. [问题清单和验收条件 / Findings](01_BUG_REPORT.md)
2. [数据安全与写入证据 / Data protection](02_DATA_SAFETY.md)
3. [Python 实践与扫描输出 / Python practices](03_PYTHON_PRACTICES.md)
4. [鲁棒性矩阵 / Resilience](04_ROBUSTNESS.md)
5. [线程与预览 / Qt](05_QT_THREADING.md)
6. [性能与优化 / Performance](06_PERFORMANCE.md)
7. [架构边界 / Architecture](07_ARCHITECTURE.md)
8. [测试、覆盖与构建 / Verification](08_TEST_COVERAGE.md)
9. [修复顺序 / Remediation](09_REMEDIATION_PLAN.md)

**执行记录 / Execution note** 采用 Codex 和本地工具，从已配置的 Python 镜像安装临时依赖。未请求外部模型，未上传项目源码。首次虚拟环境路径错误导致根目录生成文件并覆盖 .gitignore，已按初始 Git 状态恢复并移出误生成文件。生产代码与真实照片未改。 / Temporary tools came from the configured Python mirror. No third-party model received source code. A misplaced virtual environment was moved out and the original ignore file restored. Application code and user photos were unchanged.
