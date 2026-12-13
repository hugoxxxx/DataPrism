# 鲁棒性矩阵 / Robustness matrix

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

|输入或事件 / Input|结果 / Observation|关联 / Reference|
|---|---|---|
|CSV 逗号、制表符、分号 / Three delimiters|普通两列样本通过。 / Two-column samples passed.|test_rows|
|空文件、缺列、多列 / Empty or uneven input|分别遇到 None 不可迭代、None.strip、list.strip。 / Raw type errors.|DP-21|
|UTF-8 BOM、GBK|BOM 进入首列名。GBK 无法解码，编码支持范围需明确。 / BOM retained and GBK rejected.|DP-21|
|JSON 小数、UTC / Numeric precision and UTC|曝光和焦距精度丢失，Z 时间戳未填充。 / Precision loss and missing timestamp.|DP-13、27|
|GPS 原点及边界 / Zero and bounds|Hypothesis 找到零纬度样本，91、181 未拒绝。 / Zero suppressed and out-of-range values accepted.|DP-04、22|
|正负一帧和零偏移 / Offsets −1, 0, +1|两图两记录时任务对应正确。 / Equal-size mapping passed.|test_offset|
|中文空格、长路径 / Chinese, spaces, long paths|合成 JPEG 及 210 字符文件名前缀往返通过。 / Round trips passed.|test_roundtrip|
|Emoji|批写、Pillow、批读通过，同步读取缺字段。 / Batch succeeded, sync lookup failed.|DP-26|
|损坏 JPEG、只读文件、Windows 独占锁 / Damaged, read-only, locked|三项返回失败，损坏文件原字节未改，其余未写入目标值。 / Failure detected, no target value added.|test_corrupted, test_readonly, test_locked|
|临时文件创建报空间或内存不足 / Temp allocation failure|模拟 errno 28、12，单项失败且原字节不变。 / Simulated failures preserved original bytes.|test_resources|
|工具缺失、读超时 / Missing tool and timeout|缺失时发出结束信号，超时后主窗口未复位。 / Completion emitted but UI cleanup incomplete.|DP-15|
|配置为空数组、截断 JSON / Array or truncated config|前者初始化异常，后者重存默认覆盖设置。 / Invalid shape prevents startup, damaged JSON restores unsafe defaults.|DP-18|
|撤销与重做 / Undo and redo|仅验证内存中 ISO 100 → 200 → 100 → 200。 / In-memory test only.|test_history|

## 仍需覆盖 / Remaining coverage

真实写入过程中断电或强制退出、物理磁盘写满、持续内存压力、DNG 与厂商标签、网络共享、多显示器和高 DPI 未实测。Qt 采用离屏事件循环及受控回调，不能代替真机交互验收。 / Power loss, forced exit mid-write, physical resource exhaustion, DNG, maker notes, network shares and display scaling require separate validation.

额外代码观察：metadata_parser.py 第 139–142 行的容错清理正则不区分字符串与注释，带 URL 的非标准 JSON 可能二次解析失败。应在语法错误时提示位置并保留输入。 / Regex-based JSON repair may damage URLs. Preserve the input and report the parse location.
