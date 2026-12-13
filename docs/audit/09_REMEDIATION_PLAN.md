# 修复路线图 / Remediation plan

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

建议每阶段独立提交，保持同一份合成数据和字段比对。 / Keep stages independently reviewable and compare the same synthetic data.

|顺序 / Stage|范围 / Scope|通过条件 / Exit criteria|
|---|---|---|
|1 原件保护 / Originals|DP-01、18、20、23|备份设置当次生效，坏配置不静默覆盖，改胶卷更新备注，验证脚本不碰原件。 / Verify original bytes and verify film edits.|
|2 正确映射 / Mapping|DP-03、04、08、09、10、12、13、21、22、27、28、33|逐行预览和落盘相同，歧义或非法值阻止提交，无静默截断。 / Confirm field and row identity through disk readback.|
|3 结果可信 / Results|DP-05、06、07、11、14、19、24、26|混合批次、重复路径、空字段和无效标签均逐项核对，失败保留草稿。 / Reconcile mixed batches and retain failed drafts.|
|4 异步状态 / Async|DP-15、16、17、25、32|每个任务一个终态，旧回调无影响，关闭不遗留工作线程。 / Finalize once and join workers safely.|
|5 发布 / Release|DP-29、30、31|安装 wheel 后启动，上传产物存在，两个平台可读取合成图。 / Test installed packages and native engines.|
|6 维护和性能 / Maintenance|DP-34、路径索引、类型与重复逻辑|先测连续浏览，再优化缓存。沿用三档对照，检查逐文件结果。 / Profile full browsing and compare all three workloads.|

**建议发布条件 / Recommended release criteria** 所有 P0 关闭，高风险写入场景逐文件通过，备份可恢复。将已确认的失败用例变成正式回归测试。排序、GBK 支持和覆盖策略应先写成产品规则，避免为通过测试改变业务语义。 / Close P0 issues, verify recovery and promote confirmed cases to regression tests. Define ordering, encoding and overwrite policy explicitly.

本次只交付审核报告和复测工具，未实施上述修复。 / This audit delivers evidence and a plan. Product fixes are pending.
