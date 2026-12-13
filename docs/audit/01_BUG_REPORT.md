# 问题清单 / Findings

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

[总览 / Summary](00_EXECUTIVE_SUMMARY.md) · [复现用例 / Probes](evidence/audit_cases.py)

**R** 已复现 / reproduced · **C** 代码确认 / confirmed by inspection · **V** 风险待验证 / potential risk。编号按根因或同一修复范围合并。R 表示观察到了该行为，兼容性和历史约定需结合产品目标判断。 / R includes observed compatibility gaps. Confirm expected behavior before changing policies.

成本与回归风险分别用 L、M、H 表示低、中、高。P0 为可能无备份丢失用户元数据，P1 为核心错误，P2 为条件性缺陷或兼容性差距，P3 为维护风险。路径 core、ui、utils 均相对 src。 / Cost and regression risk use low, medium and high. P0 covers potential unbacked metadata loss, P1 core failures, P2 conditional issues, P3 maintainability. Source paths are relative to src.

### DP-01 · P0 · R · M/H

关闭覆盖后仍无备份。模块缓存旧配置，入口重新初始化。 / Worker retains stale overwrite settings.

- 位置 / Location　`core/exif_worker.py:28,268,331` · `main.py:17` · `ui/settings_dialog.py:272`　·　test_dialog_backup
- 修复与验收 / Fix and acceptance　单一配置源，任务冻结选项。关闭覆盖后单写和批写都须保留原始字节。 / Snapshot settings and verify byte-identical backups.

### DP-02 · 预期行为 / Intended behavior

改胶卷替换原备注和描述，默认无备份。 / Film edits replace unrelated metadata.

- 位置 / Location　`core/photo_model.py:160,648` · `ui/metadata_editor_dialog.py:741`　·　test_film
- 验收 / Acceptance　快速设置胶卷时更新备注与描述。 / Quick film edits replace both fields.

### DP-03 · P0 · R · M/H

Model、LensModel 同时映射到 Model，后者覆盖机身并落盘。ExposureTime 误作日期，FNumber 被忽略。 / Header collisions overwrite the camera model.

- 位置 / Location　`ui/metadata_editor_dialog.py:465` · `core/csv_converter.py:52`　·　test_csv_disk
- 修复与验收 / Fix and acceptance　精确匹配优先，阻止重复目标。三字段分别回读。 / Reject duplicate targets and verify each tag.

### DP-04 · P1 · R · M/H

负坐标取绝对值，默认北、东，实写反向。 / Negative coordinates flip under default directions.

- 位置 / Location　`core/csv_converter.py:63,149` · `utils/gps_utils.py:105`　·　test_csv_gps
- 修复与验收 / Fix and acceptance　由符号推导方向，冲突必须提示。四象限回读一致。 / Resolve signs and round-trip all quadrants.

### DP-05 · P1 · R · H/H

同块共用退出码。一张缺失使已更新文件也报失败。 / Chunk status masks individual writes.

- 位置 / Location　`core/exif_worker.py:363,393`　·　test_mixed
- 修复与验收 / Fix and acceptance　逐文件关联结果，未知先读回再重试。混合输入须为 1/2。 / Reconcile each file before retry.

### DP-06 · P1 · R · M/H

返回码为零时丢弃告警，有效 Model 和非法 ISO 被报完整成功。 / Warnings and partial writes disappear.

- 位置 / Location　`core/exif_worker.py:364` · `ui/main_window.py:1136`　·　test_warning
- 修复与验收 / Fix and acceptance　保留告警并比较请求字段。缺 ISO 必须报部分完成。 / Check requested fields and flag partial results.

### DP-07 · P1 · R · M/H

零成功也标记全表，快速写入提前改缓存并清空输入。 / All rows marked even on total failure.

- 位置 / Location　`ui/main_window.py:1101,1136,1314,1374`　·　test_summary
- 修复与验收 / Fix and acceptance　分离草稿与已保存状态。失败保留输入，未选行不得变更。 / Preserve drafts and commit only confirmed rows.

### DP-08 · P1 · R · M/H

多行备注只写第一行，后续行被解释为独立参数。 / Newlines split one value into multiple arguments.

- 位置 / Location　`utils/argfile_util.py:91,96`　·　test_multiline
- 修复与验收 / Fix and acceptance　采用支持多行的值传递或拒绝该输入。两行完整保留且任务数不变。 / Use multiline-safe transport or reject before writing.

### DP-09 · P1 · R · L/M

删除或反转后取消仍改变主表，绕过模型通知。 / Cancel leaks list mutations into the table.

- 位置 / Location　`ui/metadata_editor_dialog.py:56,790,829` · `ui/main_window.py:1064,1093`　·　test_cancel
- 修复与验收 / Fix and acceptance　编辑器持有独立顺序快照，取消后行数、顺序和选中项不变。 / Isolate editing order and preserve selection.

### DP-10 · P1 · R · M/H

两行一图只保留一行，偏移无法使用第二行。计数包含 file_name，忽略偏移。 / Truncation hides unmatched records.

- 位置 / Location　`core/csv_converter.py:38` · `ui/metadata_editor_dialog.py:692,705`　·　test_count
- 修复与验收 / Fix and acceptance　保留全量，按最终非空任务显示匹配数。偏移 +1 可选第二行。 / Count actual tasks after offset.

### DP-11 · P1 · R · L/M

加载中编辑品牌触发 NoneType 异常。 / Editing a pending row raises TypeError.

- 位置 / Location　`core/photo_model.py:27,91,124`　·　test_pending
- 修复与验收 / Fix and acceptance　加载完成前禁用或排队，慢读期间编辑无异常且值不丢。 / Gate edits until loaded.

### DP-12 · P1 · R · M/M

校验失败继续发送 1/0。日期校验接受 2 月 31 日。 / Invalid values reach the writer.

- 位置 / Location　`core/photo_model.py:139,205,246` · `utils/validators.py:174`　·　test_invalid
- 修复与验收 / Fix and acceptance　统一校验并使用日历解析。非法输入无写信号，合法值使用归一化结果。 / Reject invalid edits before dispatch.

### DP-13 · P1 · R · M/M

0.8 秒变 1/1，27.5 mm 变 27 mm。 / Parsing changes exposure and focal length.

- 位置 / Location　`core/metadata_parser.py:416,437` · `utils/validators.py:133`　·　test_json
- 修复与验收 / Fix and acceptance　保留精确数值，显示格式不回写。往返误差在格式精度内。 / Preserve source precision.

### DP-14 · P1 · R · M/M

一个缺失路径导致同批有效结果被弃用。 / One missing file drops valid reads.

- 位置 / Location　`core/exif_worker.py:119,144`　·　test_partial_read
- 修复与验收 / Fix and acceptance　解析有效 JSON 并逐条标错。正常行加载、坏行可重试。 / Return partial results.

### DP-15 · P1 · R · L/M

异常只发错误和结束信号，刷新标志和进度框未复位。 / Timeout leaves refresh busy.

- 位置 / Location　`core/exif_worker.py:147` · `ui/main_window.py:694,734,766`　·　test_timeout
- 修复与验收 / Fix and acceptance　所有终态统一清理。超时后可再次刷新。 / Finalize all outcomes.

### DP-16 · P1 · R · M/M

连续提交两批只有一次结果提示。首批断开共享槽。 / Overlapping jobs lose a summary.

- 位置 / Location　`ui/main_window.py:1125,1133`　·　test_overlap
- 修复与验收 / Fix and acceptance　常驻连接按批次 ID 分发，连续提交得到两份摘要。 / Route results by job ID.

### DP-17 · P1 · R · M/H

等待超时后线程仍运行。崩溃仅为风险。 / Shutdown returns with a live thread.

- 位置 / Location　`ui/main_window.py:682,944`　·　test_shutdown
- 修复与验收 / Fix and acceptance　关闭时延迟销毁，确认任务终止再退出。 / Join before destruction.

### DP-18 · P1 · R · M/H

损坏配置被默认覆盖策略重写，合法 JSON 数组又会阻断启动。 / Bad settings restore overwrite or break startup.

- 位置 / Location　`core/config.py:206,227,239,256`　·　test_config_corruption
- 修复与验收 / Fix and acceptance　校验结构，保留损坏源，原子保存，异常默认保护原件。 / Validate and recover with backups enabled.

### DP-19 · P1 · R · M/M

刷新后缺失 ISO 仍显示 400，日期修改仍显示旧值。 / Stale display after refresh or date edit.

- 位置 / Location　`core/photo_model.py:399,424,459,193`　·　test_stale
- 修复与验收 / Fix and acceptance　用读回结果重建字段。删除值应清空，成功日期同步刷新。 / Rebuild derived state from verified data.

### DP-20 · P1 · C · L/L

手动验证脚本直接向项目照片写测试作者及版权，若命令可用就可能污染原件。未执行。 / Legacy verification targets real files.

- 位置 / Location　`verify_v1_1.py:21,49,65`
- 修复与验收 / Fix and acceptance　全部改临时复制品，执行前后原件哈希相同。 / Use temporary copies and compare hashes.

### DP-21 · P2 · R · M/M

空文件、多列、少列触发类型错误，BOM 残留，GBK 解码失败。 / Empty or ragged rows fail and encoding handling is narrow.

- 位置 / Location　`core/csv_parser.py:41,73,83` · `core/csv_converter.py:52`　·　test_rows
- 修复与验收 / Fix and acceptance　按行报告错误，支持 utf-8-sig 并提供编码选择。 / Report row numbers and offer encoding selection.

### DP-22 · P2 · R · M/M

零坐标丢失，越界值通过，度分秒丢精度。 / Zero, bounds and DMS precision mishandled.

- 位置 / Location　`utils/gps_utils.py:23,86,161` · `core/metadata_parser.py:519`　·　test_zero
- 修复与验收 / Fix and acceptance　区分零和缺失，检查范围，保留小数秒。reproduce_issue.py 通过。 / Validate and retain fractional seconds.

### DP-23 · P2 · R · M/M

退出便携模式后旧文件优先，重置引用不存在的 DEFAULT_CONFIG。 / Old config wins after migration and reset raises.

- 位置 / Location　`core/config.py:174,278,312,327`　·　test_migration
- 修复与验收 / Fix and acceptance　迁移成功才切换优先级，用统一模板重置。重启路径一致。 / Verify restart and reset.

### DP-24 · P2 · R · L/M

同批重复路径入表两次，刷新只更新首项。 / Duplicate rows leave one pending.

- 位置 / Location　`ui/main_window.py:600` · `core/photo_model.py:386,410`　·　test_duplicate
- 修复与验收 / Fix and acceptance　规范化路径后稳定去重，重复导入仅一行。 / Deduplicate before enqueue.

### DP-25 · P2 · R · L/L

旧预览失败清掉新图片。 / Stale errors clear current preview.

- 位置 / Location　`ui/metadata_editor_dialog.py:653`　·　test_delayed_preview
- 修复与验收 / Fix and acceptance　核对当前请求，新预览不受旧失败影响。 / Ignore stale callbacks.

### DP-26 · P2 · R · M/M

Emoji 文件批读可用，同步读未取回 Model。 / Emoji path works in batch but fails in sync read.

- 位置 / Location　`core/exif_worker.py:155`　·　test_roundtrip
- 修复与验收 / Fix and acceptance　统一路径传递，单读与批读一致。 / Use the same path handling.

### DP-27 · P2 · R · M/M

ISO 时间戳先改 T 再匹配含 T 模板，UTC 时间未解析。 / ISO UTC timestamp parsing fails.

- 位置 / Location　`core/metadata_parser.py:468,477,492`　·　test_tz
- 修复与验收 / Fix and acceptance　保留时区后解析，测试 Z、正负偏移。 / Parse offsets before presentation.

### DP-28 · P2 · R · L/H

02、01 输入保持原序，与 README_FOR_AI 的文件名排序约定不同。是否按导入顺序需确认。 / Input order differs from the legacy filename rule.

- 位置 / Location　`core/photo_model.py:386` · `ui/main_window.py:598`　·　test_sequence
- 修复与验收 / Fix and acceptance　明确排序来源，预览和写入完全一致。 / Specify order and verify the preview.

### DP-29 · P2 · R · M/M

wheel 声明 main:main 却缺 main.py 与资源，版本为 1.0.0。 / Wheel lacks its entry module and assets.

- 位置 / Location　`setup.py:10,13,27`　·　wheel
- 修复与验收 / Fix and acceptance　入口移进包，声明资源并统一版本。新环境安装启动。 / Smoke-test an installed wheel.

### DP-30 · P2 · C · L/L

本地改动产出带版本名，上传仍找 DataPrism.exe。 / Working-tree build and upload names disagree.

- 位置 / Location　`build.py:38` · `.github/workflows/package.yml:57`　·　build
- 修复与验收 / Fix and acceptance　统一路径，缺件报错，检查上传包名。 / Assert artifact exists before upload.

### DP-31 · P2 · C · M/M

macOS 资源也含 Windows exe，解析器仅检查存在性。 / macOS can select a bundled Windows executable.

- 位置 / Location　`utils/resource_mgr.py:29` · `.github/workflows/package.yml:46`
- 修复与验收 / Fix and acceptance　按平台选程序并验证可运行，在干净 Mac 读写样本。 / Select a native executable.

### DP-32 · P2 · C · M/M

超时、并发、退出确认及完成提示未按设置执行。 / Several preferences have no runtime effect.

- 位置 / Location　`ui/settings_dialog.py:266` · `core/exif_worker.py:108,320,358` · `main.py:72`
- 修复与验收 / Fix and acceptance　逐项接入或隐藏，变更后验证实际参数和弹窗。 / Honor or remove inactive controls.

### DP-33 · P2 · V · L/H

拖放后 100 ms 内写入可能使用旧顺序。 / Delayed reorder may race submission.

- 位置 / Location　`ui/metadata_editor_dialog.py:849,706`
- 修复与验收 / Fix and acceptance　提交前同步列表，立即写入也与可见顺序一致。 / Flush pending order before dispatch.

### DP-34 · P3 · V · M/L

两个预览缓存未见容量限制，持续浏览可能增长。 / Preview caches may grow across browsing.

- 位置 / Location　`ui/main_window.py:844` · `ui/metadata_editor_dialog.py:603,645`
- 修复与验收 / Fix and acceptance　按字节淘汰，全卷反复浏览测峰值和回落。 / Bound and measure caches.
