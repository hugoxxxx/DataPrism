#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Internationalization (i18n) manager for DataPrism
DataPrism 的国际化管理器
"""

import locale


class TranslationManager:
    """
    Centralized translation manager with locale detection
    集中式翻译管理器，支持语言环境检测
    """
    
    def __init__(self):
        """Initialize with system locale / 使用系统语言环境初始化"""
        self.current_lang = self._detect_system_language()
        self.translations: dict[str, dict[str, str]] = {
            "Images (*.jpg *.jpeg *.png *.tif *.tiff *.dng)": {"zh": "图片 (*.jpg *.jpeg *.png *.tif *.tiff *.dng)", "en": "Images (*.jpg *.jpeg *.png *.tif *.tiff *.dng)"},
            "Metadata Files (*.json *.jsonl *.ndjson *.xlsx *.csv *.tsv *.txt)": {"zh": "元数据文件 (*.json *.jsonl *.ndjson *.xlsx *.csv *.tsv *.txt)", "en": "Metadata Files (*.json *.jsonl *.ndjson *.xlsx *.csv *.tsv *.txt)"},
            "Initiating batch metadata write...": {"zh": "正在批量写入元数据…", "en": "Writing metadata…"},
            "Settings updated": {"zh": "设置已保存", "en": "Settings saved"},
            "Reading EXIF data...": {"zh": "正在读取 EXIF 数据…", "en": "Reading EXIF data…"},
            " (Modified)": {"zh": "（已修改）", "en": " (Modified)"},
            "No preview": {"zh": "暂无预览", "en": "No preview"},
            "No photos imported": {"zh": "尚未添加照片", "en": "No photos imported"},
            "Please import photos first": {"zh": "请先添加照片。", "en": "Please import photos first"},
            "Confirm Deletion": {"zh": "确认移除", "en": "Confirm Deletion"},
            "No photos selected": {"zh": "未选择照片", "en": "No photos selected"},
            "Please select photos first": {"zh": "请先选择照片。", "en": "Please select photos first"},
            "Removed selected photos.": {"zh": "已从列表移除所选照片。", "en": "Removed selected photos."},
            "No photos to refresh": {"zh": "暂无可刷新的照片", "en": "No photos to refresh"},
            "Parsing metadata...": {"zh": "正在解析元数据…", "en": "Parsing metadata…"},
            "Remove '{text}'": {"zh": "移除“{text}”", "en": "Remove '{text}'"},
            "No data found in file": {"zh": "文件中没有数据", "en": "No data found in file"},
            "Are you sure you want to remove '{text}' from history?": {"zh": "从历史记录中移除“{text}”？", "en": "Are you sure you want to remove '{text}' from history?"},
            "Error importing metadata: {msg}": {"zh": "元数据导入失败，{msg}", "en": "Error importing metadata: {msg}"},
            "Photo File": {"zh": "照片文件", "en": "Photo File"},
            "Photo Date": {"zh": "拍摄日期", "en": "Photo Date"},
            "→": {"zh": "→", "en": "→"},
            "Log Camera": {"zh": "记录中的相机", "en": "Log Camera"},
            "Log Lens": {"zh": "记录中的镜头", "en": "Log Lens"},
            "Log Date": {"zh": "记录日期", "en": "Log Date"},
            "Reverse photo sequence order": {"zh": "反转照片顺序", "en": "Reverse photo order"},
            "DateTimeOriginal": {"zh": "拍摄时间", "en": "Capture time"},
            "GPSLatitude": {"zh": "纬度", "en": "Latitude"},
            "GPSLongitude": {"zh": "经度", "en": "Longitude"},
            "Make": {"zh": "相机品牌", "en": "Camera Make"},
            "Model": {"zh": "相机型号", "en": "Camera Model"},
            "LensModel": {"zh": "镜头型号", "en": "Lens Model"},
            "LensMake": {"zh": "镜头品牌", "en": "Lens Make"},
            "FocalLengthIn35mmFormat": {"zh": "等效焦距", "en": "35 mm equivalent"},
            "FNumber": {"zh": "光圈", "en": "Aperture"},
            "ExposureTime": {"zh": "快门速度", "en": "Shutter speed"},
            "Preview Failed": {"zh": "预览加载失败", "en": "Preview unavailable"},
            "Cannot remove the last photo": {"zh": "至少保留一张照片", "en": "Cannot remove the last photo"},
            "Cannot remove the last record": {"zh": "至少保留一条记录", "en": "Cannot remove the last record"},
            "Reverse": {"zh": "倒序", "en": "Reverse"},
            "No Photo Linked": {"zh": "未关联照片", "en": "No linked photo"},
            "Matched": {"zh": "已匹配", "en": "Matched"},
            "Portable Mode": {"zh": "便携模式", "en": "Portable Mode"},
            "Store config/history locally next to EXE": {"zh": "将设置和历史记录保存在程序所在目录。", "en": "Keep settings and history next to the application."},
            "Quit DataPrism?": {"zh": "确认退出 DataPrism？", "en": "Quit DataPrism?"},
            "Failed or unverified: {count}": {"zh": "失败或未确认 {count} 个文件", "en": "Failed or unverified: {count}"},
            "Unexpected field count: {rows}": {"zh": "以下行的列数不符：{rows}", "en": "Unexpected field count: {rows}"},
            "No valid entries found in file": {"zh": "未找到有效的元数据记录。", "en": "No valid entries found in file"},
            "Duplicate target: {field}": {"zh": "多个源字段映射到了“{field}”", "en": "Duplicate target: {field}"},
            "Invalid coordinates: {error}": {"zh": "坐标无效，{error}", "en": "Invalid coordinates: {error}"},
            "No matching edits": {"zh": "没有可写入的匹配记录", "en": "No matching edits"},
            "Executable (*.exe);;All Files (*)": {"zh": "可执行文件 (*.exe);;所有文件 (*)", "en": "Executable (*.exe);;All Files (*)"},
            "Save failed: {error}": {"zh": "保存失败，{error}", "en": "Save failed: {error}"},
            "Read failed ({count}): {path}": {"zh": "{count} 个文件读取失败，首个文件为 {path}", "en": "Read failed ({count}): {path}"},
            "Duplicate path": {"zh": "文件路径重复", "en": "Duplicate path"},
            "No completion marker": {"zh": "未收到完成标记", "en": "No completion marker"},
            "Mismatch: {tags}": {"zh": "核验不一致：{tags}", "en": "Mismatch: {tags}"},
            "Empty or duplicate header": {"zh": "列名为空或重复", "en": "Empty or duplicate header"},
            "Invalid GPS coordinates": {"zh": "GPS 坐标无效", "en": "Invalid GPS coordinates"},
            "Unsupported format: {ext}": {"zh": "不支持的格式：{ext}", "en": "Unsupported format: {ext}"},
            "Unknown JSON structure: Could not find metadata list": {"zh": "未在 JSON 中找到元数据列表", "en": "Unknown JSON structure: Could not find metadata list"},
            "JSON must be array or object": {"zh": "JSON 顶层必须是数组或对象", "en": "JSON must be array or object"},
            "Invalid JSON at line {line}, column {col}": {"zh": "JSON 格式错误，位于第 {line} 行第 {col} 列", "en": "Invalid JSON at line {line}, column {col}"},
            "Photos: {count} · Selected: {selected}": {"zh": "共 {count} 张 · 已选 {selected} 张", "en": "Photos: {count} · Selected: {selected}"},
            "Add photos to begin": {"zh": "添加照片，开始编辑", "en": "Add photos to begin"},
            "Select a photo to preview": {"zh": "选择照片以预览", "en": "Select a photo to preview"},
            "Double-click a cell to edit": {"zh": "双击单元格即可编辑", "en": "Double-click a cell to edit"},
            "Show activity": {"zh": "展开操作记录", "en": "Show activity"},
            "Hide activity": {"zh": "收起操作记录", "en": "Hide activity"},
            "success": {"zh": "已写入", "en": "Saved"},
            "unknown": {"zh": "未确认", "en": "Unverified"},
            "partial": {"zh": "部分写入", "en": "Partially saved"},
            "See the log for details.": {"zh": "请查看日志了解详情。", "en": "See the log for details."},
            "Could not save language preference": {"zh": "无法保存语言偏好", "en": "Could not save language preference"},
            "DEBUG": {"zh": "调试", "en": "Debug"},
            "INFO": {"zh": "信息", "en": "Info"},
            "WARNING": {"zh": "警告", "en": "Warning"},
            "ERROR": {"zh": "错误", "en": "Error"},
            "Aperture value cannot be empty": {"zh": "光圈值不能为空", "en": "Aperture value cannot be empty"},
            "Aperture must be between 0.5 and 64: {value}": {"zh": "光圈值超出合理范围 (0.5-64)：{value}", "en": "Aperture must be between 0.5 and 64: {value}"},
            "Invalid aperture value: {value}": {"zh": "无效的光圈值：{value}", "en": "Invalid aperture value: {value}"},
            "Shutter speed cannot be empty": {"zh": "快门速度不能为空", "en": "Shutter speed cannot be empty"},
            "Invalid shutter speed format: {value}": {"zh": "无效的快门速度格式：{value}", "en": "Invalid shutter speed format: {value}"},
            "Shutter speed denominator cannot be 0": {"zh": "快门速度分母不能为0", "en": "Shutter speed denominator cannot be 0"},
            "Invalid shutter speed: {value}": {"zh": "无效的快门速度：{value}", "en": "Invalid shutter speed: {value}"},
            "ISO value cannot be empty": {"zh": "ISO 值不能为空", "en": "ISO value cannot be empty"},
            "ISO must be between 1 and 409600: {value}": {"zh": "ISO 值超出合理范围 (1-409600)：{value}", "en": "ISO must be between 1 and 409600: {value}"},
            "Invalid ISO value: {value}": {"zh": "无效的 ISO 值：{value}", "en": "Invalid ISO value: {value}"},
            "Focal length cannot be empty": {"zh": "焦距不能为空", "en": "Focal length cannot be empty"},
            "Focal length must be between 1 and 2000 mm: {value}": {"zh": "焦距超出合理范围 (1-2000mm)：{value}", "en": "Focal length must be between 1 and 2000 mm: {value}"},
            "Invalid focal length: {value}": {"zh": "无效的焦距值：{value}", "en": "Invalid focal length: {value}"},
            "Invalid datetime format: {value}": {"zh": "无效的日期时间格式，请使用 YYYY-MM-DD HH:MM:SS：{value}", "en": "Invalid datetime format: {value}"},
            "Camera model cannot be empty": {"zh": "相机型号不能为空", "en": "Camera model cannot be empty"},
            "Camera model too long (max 100 chars)": {"zh": "相机型号过长 (最多100字符)", "en": "Camera model too long (max 100 chars)"},
            "Camera model contains invalid characters": {"zh": "相机型号包含非法字符", "en": "Camera model contains invalid characters"},
            "Lens model cannot be empty": {"zh": "镜头型号不能为空", "en": "Lens model cannot be empty"},
            "Lens model too long (max 150 chars)": {"zh": "镜头型号过长 (最多150字符)", "en": "Lens model too long (max 150 chars)"},
            "Lens model contains invalid characters": {"zh": "镜头型号包含非法字符", "en": "Lens model contains invalid characters"},
            "Application error": {"zh": "程序错误", "en": "Application error"},
            "An unexpected error occurred. See the log for details.": {"zh": "程序发生意外错误，详情已记录到日志。", "en": "An unexpected error occurred. See the log for details."},
            "Import failed": {"zh": "导入失败", "en": "Import failed"},
            "Details in log": {"zh": "详情见日志", "en": "See log for details"},
            "Workbook too large": {"zh": "工作簿过大，请拆分后导入", "en": "Split the workbook into smaller files."},
            "Invalid Excel workbook": {"zh": "无法读取 Excel 文件，请另存为 .xlsx", "en": "Invalid workbook. Save as .xlsx."},
            "Use plain values at {cell}": {"zh": "请将 {cell} 中的公式或错误替换为实际值", "en": "Replace the formula or error at {cell} with a value."},
            "Get Import Template": {"zh": "获取导入模板", "en": "Get Import Template"},
            "Excel Template (.xlsx)": {"zh": "Excel 模板 (.xlsx)", "en": "Excel Template (.xlsx)"},
            "JSON Template (.json)": {"zh": "JSON 模板 (.json)", "en": "JSON Template (.json)"},
            "Template saved": {"zh": "模板已保存", "en": "Template saved"},
            "Expected .{ext} filename": {"zh": "请使用以 .{ext} 结尾的文件名", "en": "Expected .{ext} filename"},
            "Fill in the template, then open it with Import Metadata.": {
                "zh": "获取元数据填写模板，填写完成后通过「导入元数据」导入。",
                "en": "Fill in the template, then open it with Import Metadata.",
            },
            "Expected one photo object": {"zh": "需要一条照片对象记录", "en": "Expected one photo object"},
            "No recognized metadata fields": {"zh": "没有可识别的元数据字段", "en": "No recognized metadata fields"},
            "Line {line}: {error}": {"zh": "第 {line} 行：{error}", "en": "Line {line}: {error}"},
            "Unsupported DataPrism template version": {"zh": "不支持此 DataPrism 模板版本", "en": "Unsupported DataPrism template version"},
            "Expected a nonempty frames array": {"zh": "frames 必须为非空数组", "en": "Expected a nonempty frames array"},
            "Unknown template field: {field}": {"zh": "未知的模板字段：{field}", "en": "Unknown template field: {field}"},
            "Provide both latitude and longitude": {"zh": "请同时提供纬度和经度", "en": "Provide both latitude and longitude"},
            "Expected text or a number": {"zh": "请填写文本或数字", "en": "Expected text or a number"},
            "Duplicate JSON field: {field}": {"zh": "JSON 字段重复：{field}", "en": "Duplicate JSON field: {field}"},
            "RollName": {"zh": "胶卷名称", "en": "Roll name"},
            "FrameNumber": {"zh": "帧号", "en": "Frame number"},
            "Coordinates": {"zh": "坐标", "en": "Coordinates"},
            "GPSAltitude": {"zh": "海拔（米）", "en": "Altitude (m)"},
            "Latitude, longitude": {"zh": "纬度, 经度", "en": "Latitude, longitude"},
            "Invalid frame number: {value}": {"zh": "帧号无效：{value}", "en": "Invalid frame number: {value}"},
            "Invalid altitude: {value}": {"zh": "海拔无效：{value}", "en": "Invalid altitude: {value}"},
            "Missing frame number. Fill it in or choose list order.": {"zh": "帧号缺失，请补齐或按列表顺序匹配。", "en": "Missing frame number. Fill it in or choose list order."},
            "Duplicate frame number: {number}": {"zh": "帧号重复：{number}", "en": "Duplicate frame number: {number}"},
            "Duplicate filename number: {number}": {"zh": "文件名尾号重复：{number}", "en": "Duplicate filename number: {number}"},
            "Invalid roll name": {"zh": "胶卷名称无效", "en": "Invalid roll name"},
            "Invalid lens library": {"zh": "镜头库格式无效", "en": "Invalid lens library"},
            "Unknown lens: {name}": {"zh": "找不到镜头：{name}", "en": "Unknown lens: {name}"},
            "Automatic": {"zh": "自动匹配", "en": "Automatic"},
            "Filename number": {"zh": "文件名尾号", "en": "Filename number"},
            "List order": {"zh": "列表顺序", "en": "List order"},
            "Offset": {"zh": "偏移", "en": "Offset"},
            "Filename number + offset = frame number": {"zh": "文件名尾号 + 偏移量 = 帧号", "en": "Filename number + offset = frame number"},
            "Invalid record: {error}": {"zh": "记录无效：{error}", "en": "Invalid record: {error}"},
            "Skipped photos: {photos}. Unused records: {records}.": {"zh": "跳过 {photos} 张照片，未使用 {records} 条记录。", "en": "Skipped photos: {photos}. Unused records: {records}."},
            # UI Elements / UI 元素
            "Imported Photos": {"zh": "已导入照片", "en": "Imported Photos"},
            "Browse files…": {"zh": "添加照片...", "en": "Add Photos..."},
            "Add Photos": {"zh": "添加照片", "en": "Add Photos"},
            "Remove": {"zh": "移除", "en": "Remove"},
            "Remove selected photos?": {"zh": "是否移除选中的照片？", "en": "Remove selected photos?"},
            "Browse": {"zh": "浏览", "en": "Browse"},
            "Rotate Left": {"zh": "向左旋转", "en": "Rotate Left"},
            "Rotate Right": {"zh": "向右旋转", "en": "Rotate Right"},
            "Click 'Add Photos' button to import photos": {
                "zh": "点击'添加照片'按钮导入照片",
                "en": "Click 'Add Photos' button to import photos"
            },
            "EN": {"zh": "EN", "en": "EN"},
            "中": {"zh": "中", "en": "中"},
            "Settings": {"zh": "设置", "en": "Settings"},
            
            # Sidebar & Inspector Common Fields / 侧边栏与检查器通用字段
            "Camera Make": {"zh": "相机品牌", "en": "Camera Make"},
            "Camera Model": {"zh": "相机型号", "en": "Camera Model"},
            "Lens Make": {"zh": "镜头品牌", "en": "Lens Make"},
            "Lens Model": {"zh": "镜头型号", "en": "Lens Model"},
            "Film Stock": {"zh": "胶卷型号", "en": "Film Stock"},
            "Focal Length": {"zh": "焦距", "en": "Focal Length"},
            "Focal Length (35mm)": {"zh": "等效焦距 (35mm)", "en": "Focal Length (35mm)"},
            "Aperture": {"zh": "光圈", "en": "Aperture"},
            "Shutter": {"zh": "快门", "en": "Shutter"},
            "ISO": {"zh": "ISO", "en": "ISO"},
            "Location": {"zh": "位置", "en": "Location"},
            "Date": {"zh": "日期", "en": "Date"},
            "Notes": {"zh": "备注", "en": "Notes"},
            
            # Form Label Versions (with colon) / 表单标签版本（带冒号）
            "Camera Make:": {"zh": "相机品牌：", "en": "Camera Make:"},
            "Camera Model:": {"zh": "相机型号：", "en": "Camera Model:"},
            "Lens Make:": {"zh": "镜头品牌：", "en": "Lens Make:"},
            "Lens Model:": {"zh": "镜头型号：", "en": "Lens Model:"},
            "Film Stock:": {"zh": "胶卷型号：", "en": "Film Stock:"},
            "Focal Length:": {"zh": "焦距：", "en": "Focal Length:"},
            "Focal Length (35mm):": {"zh": "等效焦距：", "en": "35 mm equiv.:"},
            "Aperture:": {"zh": "光圈：", "en": "Aperture:"},
            "Shutter:": {"zh": "快门：", "en": "Shutter:"},
            "ISO:": {"zh": "ISO：", "en": "ISO:"},
            "Film": {"zh": "胶卷", "en": "Film"},
            "FocalLength": {"zh": "焦距", "en": "Focal Length"},
            "Location:": {"zh": "位置：", "en": "Location:"},
            "Date:": {"zh": "日期：", "en": "Date:"},
            "Status:": {"zh": "状态：", "en": "Status:"},
            "File:": {"zh": "文件：", "en": "File:"},
            "Notes:": {"zh": "备注：", "en": "Notes:"},
            "Shot Date:": {"zh": "拍摄日期：", "en": "Shot Date:"},

            # Section Headers & UI Layout / 区域标题与 UI 布局
            "Filters & Presets": {"zh": "过滤器与预设", "en": "Filters & Presets"},
            "Inspector": {"zh": "照片详情", "en": "Photo Details"},
            "Basic Info": {"zh": "基本信息", "en": "Metadata"},
            "Gear Info": {"zh": "器材信息", "en": "Gear Info"},
            "Context": {"zh": "环境信息", "en": "Context"},
            "Exposure": {"zh": "曝光参数", "en": "Exposure"},
            "Quick Write": {"zh": "快速写入", "en": "Quick Write"},
            "Batch Modify": {"zh": "批量修改", "en": "Batch Modify"},
            "Apply": {"zh": "应用", "en": "Apply"},
            "Digital Back Display": {"zh": "曝光参数", "en": "Exposure"},
            "Process Status / Log": {"zh": "执行状态 / 日志", "en": "Process Status / Log"},
            "Process Status": {"zh": "操作记录", "en": "Activity"},
            "Metadata Studio": {"zh": "元数据工作室", "en": "Metadata Studio"},
            "Records": {"zh": "数据记录", "en": "Records"},
            "Photos": {"zh": "照片", "en": "Photos"},
            "Preview": {"zh": "预览", "en": "Preview"},
            "Time Offset": {"zh": "时间偏移", "en": "Time Offset"},
            "Match Statistics": {"zh": "匹配统计", "en": "Match Statistics"},
            "Mapping Configuration": {"zh": "映射配置", "en": "Mapping Configuration"},
            "Correlate Data": {"zh": "列映射", "en": "Column Mapping"},

            # Table Columns / 表格列 (Exact Match with PhotoDataModel.COLUMNS)
            "File": {"zh": "文件", "en": "File"},
            "C-Make": {"zh": "相机品牌", "en": "Camera Make"},
            "C-Model": {"zh": "相机型号", "en": "Camera Model"},
            "L-Make": {"zh": "镜头品牌", "en": "Lens Make"},
            "L-Model": {"zh": "镜头型号", "en": "Lens Model"},
            "Focal": {"zh": "焦距", "en": "Focal"},
            "F35mm": {"zh": "等效焦距", "en": "35 mm equiv."},
            "Status": {"zh": "状态", "en": "Status"},
            "Ignore": {"zh": "忽略", "en": "Ignore"},
            "ID Source": {"zh": "ID 来源", "en": "ID Source"},
            
            # Status Messages / 状态消息
            "Loading...": {"zh": "加载中...", "en": "Loading..."},
            "Pending EXIF read": {"zh": "等待读取 EXIF", "en": "Pending EXIF read"},
            "EXIF loaded": {"zh": "EXIF 已加载", "en": "EXIF loaded"},
            "Modified": {"zh": "已修改", "en": "Modified"},
            "Error loading EXIF": {"zh": "加载 EXIF 出错", "en": "Error loading EXIF"},
            "pending": {"zh": "待处理", "en": "Pending"},
            "pending_save": {"zh": "待保存", "en": "Pending save"},
            "saving": {"zh": "保存中", "en": "Saving"},
            "saved": {"zh": "已保存", "en": "Saved"},
            "save_failed": {"zh": "保存未确认", "en": "Save unconfirmed"},
            "loaded": {"zh": "已加载", "en": "Loaded"},
            "error": {"zh": "出错", "en": "Error"},
            "modified": {"zh": "已修改", "en": "Modified"},
            
            # Interaction & Logic / 交互与逻辑
            "Apply to All": {"zh": "写入全部", "en": "Apply to All"},
            "Apply to Selected": {"zh": "写入所选", "en": "Apply to Selected"},
            "Cancel": {"zh": "取消", "en": "Cancel"},
            "Save": {"zh": "保存", "en": "Save"},
            "Rematch": {"zh": "重新匹配", "en": "Rematch"},
            "Refresh": {"zh": "刷新", "en": "Refresh"},
            "Refresh EXIF": {"zh": "刷新 EXIF", "en": "Refresh EXIF"},
            "Write All Files": {"zh": "写入匹配照片", "en": "Write Matched Photos"},
            "Write Metadata": {"zh": "写入元数据", "en": "Write Metadata"},
            "Match Preview": {"zh": "匹配预览", "en": "Match Preview"},
            "Metadata Editor": {"zh": "元数据编辑器", "en": "Metadata Editor"},
            "Import Metadata": {"zh": "导入元数据", "en": "Import Metadata"},
            "Import JSON": {"zh": "导入 JSON", "en": "Import JSON"},
            "Select photos": {"zh": "选择照片", "en": "Select photos"},
            "Select JSON file": {"zh": "选择 JSON 文件", "en": "Select JSON file"},
            "Select metadata file": {"zh": "选择元数据文件", "en": "Select metadata file"},
            "Sequence Offset": {"zh": "序列偏移", "en": "Sequence Offset"},
            "Adjust by (minutes):": {"zh": "调整 (分钟)：", "en": "Adjust by (minutes):"},

            # Multi-parameter & Template Strings / 带参数与模板字符串
            "Matched: {matched}/{total}": {"zh": "已匹配：{matched}/{total}", "en": "Matched: {matched}/{total}"},
            "Imported {count} file(s).": {"zh": "已导入 {count} 个文件。", "en": "Photos added: {count}"},
            "Successfully wrote metadata to {file}": {"zh": "成功将元数据写入 {file}", "en": "Successfully wrote metadata to {file}"},
            "Quick write applied to {count} photos.": {"zh": "一键写入已应用到 {count} 张照片。", "en": "Quick write applied to {count} photos."},
            "Quick write applied to {count} selected photos.": {"zh": "一键写入已应用到 {count} 张选中的照片。", "en": "Quick write applied to {count} selected photos."},
            "Error: {msg}": {"zh": "错误：{msg}", "en": "Error: {msg}"},
            "Successfully loaded EXIF data for {count} file(s)": {"zh": "成功读取了 {count} 个文件的 EXIF 数据", "en": "Successfully loaded EXIF data for {count} file(s)"},
            "Successfully wrote metadata to {count} file(s)": {"zh": "成功写入元数据到 {count} 个文件", "en": "Photos updated: {count}"},
            "This will modify EXIF data in all {count} photos. Continue?": {"zh": "将修改 {count} 张匹配照片的 EXIF 数据，是否继续？", "en": "Update EXIF data for {count} matched photos?"},
            "Batch update {count} files?": {"zh": "是否批量修改 {count} 个文件的元数据？", "en": "Batch update {count} files?"},
            "Photo {num}": {"zh": "照片 {num}", "en": "Photo {num}"},
            "{meta} records loaded for {photo} photos": {"zh": "成功加载了 {photo} 张照片的 {meta} 条记录", "en": "{meta} records loaded for {photo} photos"},
            "Warning: Only {meta} records for {photo} photos": {"zh": "仅 {meta} 条记录对 {photo} 张照片", "en": "Warning: Only {meta} records for {photo} photos"},
            "Warning: {meta} records but {photo} photos": {"zh": "记录不匹配：{meta} 记录 / {photo} 照片", "en": "Warning: {meta} records but {photo} photos"},

            # Settings Options / 设置选项
            "ExifTool Path": {"zh": "ExifTool 路径", "en": "ExifTool Path"},
            "ExifTool Timeout": {"zh": "ExifTool 超时", "en": "ExifTool Timeout"},
            "Auto Save Changes": {"zh": "自动保存修改", "en": "Auto Save Changes"},
            "Confirm on Exit": {"zh": "退出时确认", "en": "Confirm on Exit"},
            "Show Completion Dialog": {"zh": "显示完成对话框", "en": "Show Completion Dialog"},
            "Overwrite Original Files": {"zh": "覆盖原始文件", "en": "Overwrite Original Files"},
            "Preserve File Modify Date": {"zh": "保持文件修改日期", "en": "Preserve File Modify Date"},
            "Log Max Size (MB)": {"zh": "日志最大容量 (MB)", "en": "Log Max Size (MB)"},
            "Log Backup Count": {"zh": "日志备份数量", "en": "Log Backup Count"},
            "Log Level": {"zh": "日志细节级别", "en": "Log Level"},
            "Engine & System": {"zh": "引擎与系统", "en": "Engine & System"},
            "Workflow & Behavior": {"zh": "工作流与行为", "en": "Workflow & Behavior"},
            "S": {"zh": "秒", "en": "s"},
            "Switch to Chinese": {"zh": "切换至中文", "en": "Switch to Chinese"},
            "Switch to English": {"zh": "切换至英文", "en": "Switch to English"},
            "About": {"zh": "关于", "en": "About"},
            "About DataPrism": {"zh": "关于 DataPrism", "en": "About DataPrism"},
            "Smart Match By Filename": {"zh": "智能序号对齐", "en": "Smart Match By Filename"},
            "Remove Photo": {"zh": "移除这张照片", "en": "Remove Photo"},
            "Remove Record": {"zh": "移除这条记录", "en": "Remove Record"},
            "Exclude '{name}' from this task?": {"zh": "本轮任务是否剔除照片 '{name}'？", "en": "Exclude '{name}' from this task?"},
            "Delete this metadata record?": {"zh": "是否删除这条元数据记录？", "en": "Delete this metadata record?"},
            "Matched {count} records based on filename numbers": {"zh": "已根据文件名序号自动对齐 {count} 条记录", "en": "Matched {count} records based on filename numbers"},
            "No frame numbers found in metadata. Try mapping 'Frame Number' first.": {"zh": "未发现帧编号，请先映射帧编号字段。", "en": "No frame numbers found in metadata. Try mapping 'Frame Number' first."},
            "Loading preview...": {"zh": "正在载入预览...", "en": "Loading preview..."},
            "DataPrism v{version}\nA professional EXIF metadata editor.": {
                "zh": "DataPrism v{version}\n基于 ExifTool 的元数据编辑器。\n\nGitHub: https://github.com/hugoxxxx/DataPrism\n电子邮箱：xjames007@gmail.com",
                "en": "DataPrism v{version}\nA metadata editor based on ExifTool.\n\nGitHub: https://github.com/hugoxxxx/DataPrism\nEmail: xjames007@gmail.com"
            },

            # Detailed Descriptions / 详细说明
            "Specify the path to exiftool executable": {"zh": "默认使用内置 ExifTool，也可选择其他版本。", "en": "Use the bundled ExifTool or choose another executable."},
            "Detail level of log records": {"zh": "日常使用建议选择“信息”。", "en": "Choose Info for everyday use."},
            "Max time to wait for ExifTool (seconds)": {"zh": "ExifTool 操作的最大等待时间（秒）", "en": "Max time to wait for ExifTool (seconds)"},
            "Automatically save changes to config.json": {"zh": "自动将修改保存至 config.json", "en": "Automatically save changes to config.json"},
            "Show confirmation dialog before exiting": {"zh": "退出程序前弹出确认对话框", "en": "Show confirmation dialog before exiting"},
            "Show summary after batch operations": {"zh": "批量操作完成后显示摘要对话框", "en": "Show summary after batch operations"},
            "Overwrite photos directly or keep backups": {"zh": "关闭后会保留带 _original 后缀的原件。", "en": "Turn off to keep an _original backup."},
            "Keep original file system 'Modify Date'": {"zh": "写入元数据后保持文件的系统修改时间不变", "en": "Keep original file system 'Modify Date'"},
            "Maximum size of a single log file in megabytes": {"zh": "单个日志文件的最大容量（MB）", "en": "Maximum size of a single log file in megabytes"},
            "Number of old log files to keep": {"zh": "保留的历史日志文件数量", "en": "Number of old log files to keep"},
        }
    
    def _detect_system_language(self) -> str:
        """
        Detect system language
        检测系统语言
        
        Returns:
            'zh' for Chinese, 'en' for English / 中文返回 'zh'，英文返回 'en'
        """
        try:
            system_locale = locale.getlocale()[0]
            if system_locale and system_locale.lower().startswith(("zh", "chinese")):
                return 'zh'
        except (ValueError, locale.Error):
            return "en"
        return 'en'
    
    def tr(self, text: str, **kwargs) -> str:
        """
        Translate text to current language
        将文本翻译为当前语言
        
        Args:
            text: Text to translate / 要翻译的文本
            **kwargs: Format parameters / 格式化参数
        
        Returns:
            Translated text / 翻译后的文本
        """
        if text not in self.translations:
            return text.format(**kwargs) if kwargs else text
        
        translation_dict = self.translations[text]
        translated = translation_dict.get(self.current_lang, text)
        
        return translated.format(**kwargs) if kwargs else translated
    
    def set_language(self, lang: str) -> None:
        """
        Set current language
        设置当前语言
        
        Args:
            lang: 'zh' for Chinese, 'en' for English / 'zh' 表示中文，'en' 表示英文
        """
        if lang in ['zh', 'en']:
            self.current_lang = lang
    
    def get_current_language(self) -> str:
        """Get current language / 获取当前语言"""
        return self.current_lang
    
    def toggle_language(self) -> str:
        """
        Toggle between Chinese and English
        在中文和英文之间切换
        
        Returns:
            New language code / 新的语言代码
        """
        self.current_lang = 'en' if self.current_lang == 'zh' else 'zh'
        return self.current_lang


# Global instance / 全局实例
_translator = TranslationManager()


def tr(text: str, **kwargs) -> str:
    """
    Global translation function
    全局翻译函数
    
    Args:
        text: Text to translate / 要翻译的文本
        **kwargs: Format parameters / 格式化参数
    
    Returns:
        Translated text / 翻译后的文本
    """
    return _translator.tr(text, **kwargs)


def set_language(lang: str) -> None:
    """Set global language / 设置全局语言"""
    _translator.set_language(lang)


def get_current_language() -> str:
    """Get current language / 获取当前语言"""
    return _translator.get_current_language()


def toggle_language() -> str:
    """Toggle language / 切换语言"""
    return _translator.toggle_language()
