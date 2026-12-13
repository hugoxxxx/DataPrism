# 数据安全 / Data safety

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

**建议暂停原件批量写入。** 同一会话中，关闭覆盖选项后仍可能直接写入。若必须使用当前版本，先独立复制整卷并保留原件，写后逐文件核对备注、相机和坐标。不要依赖完成弹窗确认成功。

**Pause batch writes to originals.** Keep an independent copy of the roll and check comments, camera and coordinates per file. The completion dialog can be wrong.

## 从用户动作到磁盘 / From UI to disk

|操作 / Action|已核实的结果 / Observed effect|
|---|---|
|设置窗口关闭覆盖，保存，再写 Model / Disable overwrite and save|Model 已更新，未生成原件备份。直接修改写入器所持配置的对照组连续两次写入仍保留最初字节。 / The UI change failed to create a backup. Changing the worker’s own option preserved the original bytes across two writes.|
|仅传 Film=Gold / Set film only|已有 UserComment=Caption、ImageDescription=Title 变成 Film: Gold、Gold，默认没有备份。 / Both existing fields were replaced without a default backup.|
|编辑器默认映射 Model=Body、LensModel=Optic / Use default mapping|任务仅含 Model=Optic，Pillow 回读也为 Optic。 / The lens name became the camera model on disk.|
|负数经纬度，保留默认方向 / Signed coordinates with default directions|输入 −31.2、−120.5，回读 North、East。手动选方向可以避开此例，界面未提示符号冲突。 / South and west became north and east. Manual selection can avoid this case.|
|一张可写，一张缺失 / One valid and one missing|有效文件已更新，汇总却是 0/2。 / The valid file changed despite a zero success count.|
|有效 Model 和无效 ISO / Valid model and invalid ISO|Model 落盘、ISO 缺失，任务报成功。 / The write was reported as successful with ISO absent.|

## 建议的保存流程 / Proposed save protocol

1. 生成不可变的逐文件变更清单，列出覆盖和删除的旧值，拒绝路径重复及字段冲突。 / Freeze the per-file change list and show replaced or removed values. Reject duplicates and conflicts.
2. 在同一卷创建临时副本，先查可用空间，给原件建立可验证的独立备份。 / Check available space, stage on the same volume and verify a separate backup.
3. 写入副本后按字段回读。区分成功、部分成功、失败和未知，记录未修改字段及像素抽检结果。 / Verify fields on staged copies and distinguish partial writes and uncertain outcomes.
4. 提交前确认原件未被外部修改，逐文件原子替换，保留可恢复记录。重启后只对未知项重新核对。 / Check for concurrent edits, replace each file atomically and reconcile incomplete jobs after restart.

**验证边界 / Limits** 小样本 JPEG、TIFF、PNG 重复写入后检查了解码像素。636 张批量校验仅检查 Model 和 Artist。未证明任意 RAW、厂商私有标签、ICC 或断电恢复无损。 / Small samples used decoded pixel checks. The batch checked two tags only. RAW, maker notes, ICC and power-loss recovery remain unverified.
