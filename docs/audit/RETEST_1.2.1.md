# DataPrism v1.2.1 · 复测 / Retest

2026-12-13 · Windows · Python 3.13.11 · PySide6 6.10.1 · ExifTool 13.43

## 行为与证据 / Behavior and evidence

- **DP-02 已撤销。** 快速写入和表格编辑胶卷时继续把 Gold 写成 UserComment = Film: Gold 和 ImageDescription = Gold。导入时显式 Notes 保持优先。 / Quick and inline film edits intentionally replace both fields. Explicit imported notes retain priority.
- DP-01、18、23、32 统一配置、备份开关和坏文件恢复。正常默认仍为覆盖原件，损坏配置恢复时关闭覆盖。 / Normal defaults still overwrite originals. Recovery disables overwrite after malformed settings.
- DP-03、04、08–10、12、13、21、22、27、28、33 修正映射、坐标、精度与取消，按每批文件名排序。负坐标符号优先。 / Mapping, coordinate signs, precision and draft order are checked. Each import is sorted independently.
- DP-05–07、11、14–17、19、24–26、34 逐文件检查返回标记和标签、按任务完成、限制预览缓存。 / Per-file status and tag checks, queued completion and bounded previews.
- DP-20、29–31 验证脚本改用临时样本，打包使用统一版本、引擎按平台选择。 / Isolated verification, shared version and platform-specific engine lookup.

[回归用例 / Cases](evidence/audit_cases.py) 在独立目录执行，68 项通过，src 语句覆盖率 63%。原 61 项中调整了胶卷预期、无效输入前置状态和异步等待，新增七项。旧版扫描和失败清单用于历史比较。 / All 68 checks passed with 63% statement coverage. Seven tests were added. Historical diagnostics refer to the older revision.

## 实测 / Measurements

|照片 / Files|读入 s / Load|写入含核对 s / Write and verify|含子进程峰值 MiB / Sampled RSS|独立回读 / Verified|
|---:|---:|---:|---:|---:|
|36|0.291|0.931|215|36/36|
|100|0.407|1.177|227|100/100|
|500|1.259|3.037|243|500/500|

单轮合成 JPEG，写入耗时新增回读核对，默认写入并发按设置为 2。旧版用最多 4 个进程且未计逐字段核对，不能直接比较吞吐量。 / One synthetic run. The new write timer includes verification and uses two workers by default. The previous run used up to four without verification.

## 可复测范围 / Scope

使用 Windows 开发环境安装项目及开发依赖后执行下列命令。 / From an installed Windows development environment run

```powershell
python docs/audit/evidence/run.py
python docs/audit/evidence/run.py --bench
python build.py
```

Windows EXE 与临时安装的 wheel 均完成离屏启动和引擎版本检查。基线文件加新入口，Ruff 441 → 102，Pyright 186 → 3，剩余类型诊断位于 borderless_table_view.py 的 Qt 样式属性。 / Both Windows launch checks passed. Three type diagnostics remain on Qt style attributes. Static checks cover baseline Python paths plus the new app entry.

**限制 / Limits** 结果核对发生于实际写入之后，部分写入或超时不会自动回滚。关闭覆盖可保留 ExifTool 备份。未验证掉电恢复、真实 DNG、长期连续浏览、macOS、远程 CI 和 Python 3.10。 / Verification follows writes. Partial or uncertain changes are not automatically rolled back. Disable overwrite for backups. Power loss, DNG, sustained browsing, macOS, hosted CI and Python 3.10 remain untested.
