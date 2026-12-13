# DataPrism v1.3.0 · Windows 复测 / Retest

2026-12-13 · Python 3.13.11 · PySide6 6.10.1 · 16 个可用逻辑处理器

## 最终代码实测 / Final measurements

| 照片 | 自动进程数 | 读入秒数 | 写入、核验及表格更新秒数 | 含子进程峰值 MiB | 独立核对 |
|---:|---:|---:|---:|---:|---:|
| 36 | 2 | 0.293 | 0.404 | 216 | 36/36 |
| 100 | 4 | 0.254 | 0.512 | 371 | 100/100 |
| 500 | 4 | 0.472 | 1.589 | 384 | 500/500 |

每档新建窗口，使用 1600 × 1066、每张 1,126,901 字节的合成 JPEG。读入包含首张预览。写入在读入后复用已启动的进程，每张写入不同的 Model。计时结束后用 Pillow 独立核对 Model 和原有 Artist。内存每 50 毫秒采样一次，主进程和子进程的 RSS 相加可能重复计算共享内存。每档列出最后一次运行数据。

36 张测试后连续 10 次立即提交单张写入，中位数 15.1 毫秒，最大 16.1 毫秒，不含 300 毫秒合并等待。500 张时峰值约 384 MiB，[上一版](RETEST_1.2.1.md)约 243 MiB。上一版计时未覆盖最后的界面刷新，进程数也不同。数据仅代表本机合成 JPEG，未测试真实大幅 TIFF、RAW、网络盘、其他操作系统或超过 500 张的批次。

## 验证范围 / Checks

- 运行 `python docs/audit/evidence/run.py`，81 项通过，src 语句覆盖率 66%。追加 `--bench` 可复测上表。使用临时目录及隔离的应用配置。
- 验证旧线程配置忽略、模拟低内存和大文件降并发、吞吐量反馈、进程复用与回收、启动探测失败回退、写入响应丢失后只读核实、连续编辑顺序和旧读取结果丢弃。空闲回收测试使用缩短的计时器。
- Windows EXE 与独立安装的 wheel 均通过离屏启动检查，包括 ExifTool 常驻会话版本查询。完整回归与性能测试使用源码。
- Ruff 的 F 规则及 Git 空白检查通过。Pyright 仍报告 3 条既有 PySide6 类型信息缺失，位于 `borderless_table_view.py` 的 `QStyleOptionViewItem.rect` 和 `state`。两个属性均通过运行时读写检查。

The Windows benchmark covers synthetic JPEGs only. Timings include readback and table refresh. All 81 regression checks passed. Both packages passed startup checks. Three pre-existing PySide6 type diagnostics remain.
