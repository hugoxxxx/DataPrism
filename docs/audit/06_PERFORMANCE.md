# 性能基准 / Performance baseline

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

仅测试 **36、100、500 张**。Windows，离屏 Qt，Python 3.13.11，PySide6 6.10.1，ExifTool 13.43。相同的 1600 × 1066 合成噪声 JPEG，每份 1,126,901 字节。每张写唯一 Model，并用 Pillow 核对 Model 与原 Artist。 / Three sizes only. Identical synthetic JPEG copies received distinct camera models. Pillow verified each model and the preserved artist.

|张数 / Files|导入至读完 s / Load|批写 s / Write|最终轮窗口 ms / Window|首张预览 ms / Preview|最大计时器间隔 ms / Gap|主进程及含子进程峰值 MiB / RSS|回读 / Verified|
|---:|---:|---:|---:|---:|---:|---:|---:|
|36|0.289–0.341|0.484–0.686|72|23|17|81 / 352|36/36|
|100|0.370–0.524|0.647–0.828|59|21|18|93 / 363|100/100|
|500|1.227–1.801|1.421–1.888|50|23|28|110 / 379|500/500|

读写列为两轮正常退出的最小值和最大值，其余列为最终轮。首次调试的临时目录清理失败，排除该轮。最终轮与打包有时间重叠，勿用差值断言回退。 / Ranges cover two clean runs. Other columns use the last run, which overlapped packaging. A discarded pilot had a cleanup error.

- 窗口耗时从构造开始，不含解释器和依赖加载。首张为选中首行至缓存可用。读耗时包含入队和应用结果，写耗时从发信号到结果，不含弹窗、写后刷新和独立校验。 / Times exclude process startup, write confirmation and post-write verification.
- 10 ms GUI 定时器记录最大相邻间隔。每 50 ms 采样 RSS，总和可能重复计算共享页，也会漏掉短峰值。主进程 CPU 时间分别为 0.219、0.328、0.688 秒，不含子进程。 / Timer gaps and sampled RSS are approximate. CPU times exclude children.
- 每批按当前代码发起一次批读，批写最多四个 ExifTool 进程，数量按代码推算。500 张最终轮约 278 张/秒读、265 张/秒写。 / Process count is inferred. Last-run throughput was about 278 reads and 265 writes per second.
- cProfile 单独测 500 次模型更新共 11 ms。tracemalloc 三次重建后记录 104832、104932、105032 字节，仅代表这个模型片段。 / Model updates took 11 ms. Tracing excludes native Qt allocations and external tools.

## 优化顺序 / Optimization order

1. exif_worker.py 第 130 行对每条返回值反复遍历并解析绝对路径，500 张顺序匹配约 125250 次比较。先建规范化路径索引，再查表。 / Index normalized paths once.
2. main_window.py 第 600 行将既有文件集合移出推导式，同时对新批次去重。photo_model.py 第 410、670 行也可用索引，删除行时同步更新。 / Deduplicate at ingress and keep model indices consistent.
3. 先按 DP-34 验证全卷预览内存，再考虑提高线程数。真实大幅 TIFF、RAW、网络盘以及连续浏览未做性能外推。 / Measure preview memory before adding workers. No claims for large TIFF, RAW or network storage.
