# Qt 与线程 / Qt and threading

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

主窗口用信号将读写交给 QThread，缩略图后台生成 QImage，主线程创建 QPixmap。这两项设计可以保留。 / Keep signal-based worker dispatch and GUI-side pixmap creation.

|事件 / Event|实测或代码证据 / Evidence|验收目标 / Acceptance|
|---|---|---|
|读超时 / Read timeout|模拟 TimeoutExpired 后 finished 到达，刷新标志仍为真，进度窗口未清理。 / The terminal signal left the refresh flag set.|每个请求只完成一次，异常后可刷新。 / Finalize once and allow retries.|
|连续两批 / Adjacent batches|两次提交收到一次摘要，首批处理后断开共用连接。 / Two submissions produced one summary.|每批独立 ID，常驻连接，每批一个结果。 / Persistent connection and one result per job ID.|
|关闭 / Shutdown|模拟 2.3 秒阻塞，停止函数 2 秒返回时线程仍在运行。测试随后等待线程结束。 / The thread was still running when the stop helper returned. The test then joined it.|关闭事件延迟销毁，停止接收新任务，等子进程和线程结束。 / Defer destruction until workers exit.|
|切换预览 / Preview change|切换到第二张并完成预览后注入第一张的失败回调，第二张预览消失。 / An old error cleared the new image.|成功与失败都校验路径和请求代次。 / Check path and request generation on both outcomes.|

进一步风险在于 main_window.py 的 destroyed 信号才发起停止，批写超时可远超两秒。尚未观察到进程崩溃或文件损坏。另有 metadata_editor_dialog.py 第 851 行延迟 100 ms 更新拖放顺序，写入前应同步最终顺序。 / Shutdown currently starts at destruction. A crash or damaged file was not demonstrated. Synchronize the delayed drag order before committing.

内存方面，主窗口将预览存到 PhotoItem，编辑器另有 thumb_cache。两处未见按 max_cache_size 淘汰。对话框由父窗口持有，关闭后未显式释放。用限字节 LRU 和关闭时释放策略，再做多轮遍历验证。 / Two preview caches lack visible eviction. Measure repeated browsing with a byte-bounded LRU and explicit dialog cleanup before concluding there is a leak.
