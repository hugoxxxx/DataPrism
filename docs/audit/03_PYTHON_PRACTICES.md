# Python 工程实践 / Python practices

> **历史基线 / Historical baseline · v1.2.0**
> 本页保留修复前的代码位置和统计。DP-02 经确认属于预期行为，已撤销缺陷评级。当前结论见 [v1.2.1 复测 / Retest](RETEST_1.2.1.md)。
> Original locations and counts predate the fixes. DP-02 is intentional and no longer classified as a defect.

**部分符合。** 已有 dataclass、类型注解、分层模块、日志轮转和 finally 清理临时参数文件。主要差距是声明与实际值不符、校验后继续写入、配置生命周期混乱。 / Useful foundations include data classes, rotating logs and cleanup. Runtime contracts, validation and configuration ownership need work.

|工具 / Tool|结果 / Result|解读 / Interpretation|
|---|---:|---|
|[Ruff 0.17.7](evidence/ruff.txt)|441|含 UP006 98、UP045 57、F401 50、I001 40、BLE001 23、E722 20。先处理异常与错误变量。 / Prioritize exception handling over modernization.|
|[Pyright 1.1.414](evidence/types.txt)|186|含 Qt 枚举、重载、存根差异和真实空值问题。 / Includes Qt stub mismatches and real nullability defects.|
|[Radon 6.0.1](evidence/radon.txt)|3 F|PhotoDataModel.data 84、MetadataParser._parse_entry 66、PhotoDataModel._parse_exposure_data 45。 / Highest cyclomatic complexity.|
|[Vulture 2.16](evidence/vulture.txt)|13|置信阈值 80%，含槽函数签名所需参数。 / Some parameters are required by signal signatures.|

范围为 git ls-files '*.py' 在基线返回的 41 个文件，含根目录脚本。Ruff 使用 check --isolated --no-cache --target-version py310 --output-format concise。Pyright 使用项目虚拟环境解释器并指定 --pythonversion 3.10。Radon 使用 cc -s -n C。 / All 41 baseline Python files were scanned. Diagnostics overlap across tools. No automatic fixes were applied to application code.

## 优先处理 / Priorities

1. PhotoItem.exif_data 注解为字典却默认 None。明确使用可空类型与状态约束，避免简单改成空字典后破坏 Loading 语义。 / Model the pending state explicitly.
2. 用 dataclass 或 TypedDict 定义批次、文件和字段结果，限制 status 取值。Qt 信号边界校验结构。 / Specify result types and check signal payloads.
3. 将 setData 和编辑器中的裸 except 收窄为预期错误，记录字段与行号。避免把校验异常变成写入许可。 / Narrow exception handlers and refuse invalid writes.
4. 将重复的列分支拆为列元信息和纯转换函数。style_manager.py 第 82–132 行的属性被同名常量覆盖，保留单一主题来源。 / Extract pure column converters and remove shadowed theme properties.
5. utils/logger.py 导入即打开相对日志文件。建议配置初始化后才创建处理器，在不可写目录降级。i18n.py 第 216 行运行时产生 locale.getdefaultlocale 弃用警告。 / Defer log setup, handle unwritable directories and replace the deprecated locale call.
6. generate_icon.py 和 reproduce_issue.py 导入即执行。给工具添加 main 入口。build.py、build_debug.py 按工作目录清空 build 和 dist，应限制在专属构建目录。 / Guard script entry points and scope build cleanup.

建议逐次合并改动，先锁定高风险回归测试，再让 CI 拦截新增诊断。 / Gate new diagnostics after establishing behavioral tests.
