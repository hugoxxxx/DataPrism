# 架构与边界 / Architecture and boundaries

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

## 当前调用路径 / Active paths

- main.py → MainWindow → PhotoDataModel.setData → dataChangedForWrite → ExifToolWorker.write_exif。单元格编辑先改缓存。 / Cell edits change cached state first.
- MainWindow.on_quick_apply 与 on_quick_apply_selected → _apply_metadata_internal → batch_write_exif。快速写入在请求完成前清空输入。 / Quick write clears inputs before completion.
- import_metadata → CSVParser 或 MetadataParser → MetadataEditorDialog → CSVConverter 或 JSON 记录 → _build_exif_dict → batch_write_exif。 / Imports rebuild EXIF changes through a separate converter.
- 工作线程 → ArgfileManager → ExifTool → 结果信号 → 主窗口。 / Worker output drives both summaries and refresh.

## 推荐按风险拆分 / Refactor by risk

|边界 / Boundary|责任 / Responsibility|首个回归测试 / First regression|
|---|---|---|
|配置 / Settings|入口只创建一次，提交时冻结本批选项。 / One instance and a snapshot per job.|test_dialog_backup|
|编辑计划 / Edit plan|保留原始值、用户输入、待写值和清空意图。三条入口共用字段转换。 / Keep source, draft, normalized value and explicit deletion distinct.|test_film, test_csv_disk|
|映射 / Matching|完整保留行号和文件标识，预览与执行使用同一张映射表。 / Preserve row identity and share one plan between preview and execution.|test_count, test_offset|
|文件服务 / File service|每个文件返回字段差异、告警和可重试状态。 / Return per-file diffs, warnings and retry state.|test_mixed, test_warning|
|展示 / Presentation|主窗口只显示已确认结果，失败保留草稿。 / Commit verified state and retain failed drafts.|test_summary, test_overlap|

先给现有接口补行为测试，再逐步提取服务，无需一次重写 UI。 / Add behavior tests around current interfaces before extracting services.

## 旁路代码 / Secondary paths

- json_parser.py、json_matcher.py、match_dialog.py 保留另一套入口。旧对话框 rematch_with_offset 修改时间后调用默认顺序匹配，主导入窗口未调用此路径。README 的按时间匹配说明应与可达功能核对。 / Legacy rematching adjusts timestamps but defaults to sequence. Verify the documented time-based route.
- command_history.py 的内存撤销和重做通过测试，主窗口未接入，不能恢复磁盘。integration_example.py 第 49 行引用不存在的 result_ready。 / History passed in memory only. The example refers to a missing signal.
- app_context.py 提供全局服务表，未承担当前配置生命周期。先统一显式依赖，再决定是否保留。 / The service registry does not manage active settings. Resolve ownership first.
- borderless_table_view.py 自绘可见区域，borderless_delegate.py 每个单元格重建字体。低优先级优化应由滚动性能数据驱动。 / Profile scrolling before caching fonts or changing the custom paint path.
