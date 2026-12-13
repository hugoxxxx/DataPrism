# 测试与发布核验 / Test and release evidence

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

2026-12-13 · Windows · 代码基线 85b40a1 + 原有 build.py 工作区修改。基线 tests 为空。审计脚本独立放在 evidence，未接入默认 pytest 发现或更改 CI。 / Baseline tests were empty. The new probes are separate from the product suite.

**61 项，19 通过，42 未达预期，1 条警告。** 两次最终用例集均得到相同总数。src 共 4171 条语句，执行 2396，覆盖率 57%。失败路径也计算执行覆盖，未合并基准测试。不代表用户遇错概率。 / 61 targeted checks, 19 passed and 42 unmet expectations. Both final runs agreed. Coverage counts executed lines, including failures, and excludes benchmarking.

|模块 / Module|语句覆盖 / Coverage|
|---|---:|
|settings_dialog|98%|
|metadata_editor_dialog|84%|
|exif_worker|79%|
|main_window|57%|
|photo_model|40%|
|metadata_parser|36%|
|match_dialog、integration_example、app_context、debug_delegate|0%|

[用例 / Cases](evidence/audit_cases.py) · [覆盖和失败列表 / Results](evidence/results.txt) · [基准 / Benchmark](evidence/bench.py) · [记录 / Timings](evidence/timings.txt)

## 复测 / Reproduction

在 Windows 项目根目录，使用具备 PySide6、Pillow、piexif、pytest、pytest-cov、pytest-qt、Hypothesis、psutil 的隔离 Python 环境。run.py 将用例复制到临时目录，隔离 APPDATA、工作目录和临时文件，使用仓库内 ExifTool。 / Run from the project root with the listed packages and the bundled ExifTool. The launcher isolates settings and files.

```powershell
python docs/audit/evidence/run.py
python docs/audit/evidence/run.py --bench
```

当前第一条应返回非零。不要用 verify_v1_1.py 替代，它直接选择仓库照片。 / Expect a nonzero test exit on this revision. The legacy verification script targets repository photos.

本次使用项目 venv 的 PySide6 6.10.1、Pillow 12.1.0、pytest-cov 7.0.0 及临时环境的 pytest 9.2.0、pytest-qt 4.5.0、Hypothesis 6.173.2、psutil 7.2.2。 / Python 3.13.11 used project dependencies plus temporary tooling.

## 打包 / Packaging

- 独立临时副本用 PyInstaller 6.18.0 构建得到 DataPrism_v1.2.0.exe，61,334,324 字节。工作流第 57 行仍上传 dist/DataPrism.exe。该差异与本地未提交的 build.py 有关。 / Windows build succeeded locally. The workflow targets a different name when paired with the working-tree change.
- 在临时副本运行 setup.py bdist_wheel 并检查 ZIP，版本 1.0.0，入口 main:main，缺少 main.py，资源条目为 0。 / The wheel omits the entry module and assets.
- 未运行远程 CI、macOS、Python 3.10、干净系统安装及成品 EXE 全流程。代码中 macOS 选择 Windows 引擎的风险详见 DP-31。 / Remote CI, macOS, minimum runtime and clean-machine launch remain untested.
