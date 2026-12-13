# DataPrism 📸

DataPrism is a tool for managing photo EXIF metadata (元数据管理工具). It uses ExifTool to help you edit photo information in batches (调用 ExifTool 批量修改照片信息).

## 🖼️ UI Preview / 界面预览

| Chinese / 中文 | English / 英文 |
| :--- | :--- |
| ![CN 1](https://raw.githubusercontent.com/hugoxxxx/photos/main/DataPrism/ScreenShot_1.png) | ![EN 1](https://raw.githubusercontent.com/hugoxxxx/photos/main/DataPrism/ScreenShot_1_en.png) |
| ![CN 2](https://raw.githubusercontent.com/hugoxxxx/photos/main/DataPrism/ScreenShot_2.png) | ![EN 2](https://raw.githubusercontent.com/hugoxxxx/photos/main/DataPrism/ScreenShot_2_en.png) |
| ![CN 3](https://raw.githubusercontent.com/hugoxxxx/photos/main/DataPrism/ScreenShot_3.png) | ![EN 3](https://raw.githubusercontent.com/hugoxxxx/photos/main/DataPrism/ScreenShot_3_en.png) |

## 🌟 Features / 功能特点

- **Metadata Editing / 元数据编辑**: Batch edit Camera, Lens, Film stock, and Exposure data (批量修改相机、镜头、胶卷、曝光等数据).
- **JSON Import / 导入测量数据**: Support importing logs from apps like Lightme or Logbook (支持导入 Lightme、Logbook 等 App 的测量日志).
- **Smart Matching / 智能匹配**: Automatically link logs to photos by time or sequence (按时间或顺序自动将日志匹配到照片).
- **Log Management / 日志管理**: Control log file size and rotation (控制日志文件大小与自动清理).
- **Settings / 灵活配置**: Support for Portable or AppData storage modes (支持便携模式或系统路径存储配置).
- **Bilingual / 双语界面**: Full support for English and Simplified Chinese (完整支持中英文界面).
- **Core Stability / 核心稳定性**: Improved ExifTool robustness and parsing accuracy (增强了 ExifTool 的鲁棒性及元数据解析精度).

## 元数据导入 / Metadata import

1. 在左侧点击「获取导入模板」中的「JSON 模板 (.json)」，或使用[示例文件](src/resources/DataPrism-template.json)。示例为两张照片使用不同镜头的虚构记录，写入前请替换其中的器材、胶卷、地点、坐标和拍摄参数。 / Choose **Get Import Template** then **JSON Template (.json)** and replace the two example records with your own data.
2. 保留 `dataprism_version` 为数字 `1`。`defaults` 是整卷共用字段，`frames` 中每个对象对应一张照片。省略字段会继承默认值，显式填写 `null` 或空字符串会跳过该字段，保留照片原值。 / Omitted fields inherit defaults. Explicit null or empty strings skip the field without clearing EXIF.
3. 可在顶层填写卷名 `roll_name`。每张照片直接填写镜头品牌 `LensMake`、型号 `LensModel`、焦距 `FocalLength` 和等效焦距 `FocalLengthIn35mmFormat`。焦距以毫米为单位。 / Optionally set `roll_name` at the top level. Enter the lens make, model, focal length and 35 mm equivalent directly in each frame. Use millimetres for both focal lengths.
4. 添加照片，点击「导入元数据」。核对预览中的文件名、帧号和匹配数量，再确认写入。 / Add photos and import metadata. Check filenames, frame numbers and the match count before writing.

### 照片匹配 / Matching

- **自动匹配** 在记录有帧号且照片文件名有数字尾号时按编号匹配，否则按列表顺序匹配。/ Automatic mode uses filename suffixes when both sides supply numbers. Otherwise it uses list order.
- **文件名尾号** 取扩展名前最后一组连续数字，加上偏移量得到帧号。例如 `R001_04.jpg` 在偏移量为 0 时对应第 4 帧，即使第 3 帧未扫描，也不会顺移。文件名没有数字尾号或对应帧缺失时跳过该照片。重复尾号引起歧义或记录缺帧号时，请先修正或改用列表顺序。/ Filename matching adds the offset to the trailing number. Unmatched photos are skipped. Duplicate matches and missing record numbers block numbered writes.
- **列表顺序** 适合扫描文件已重新编号的情况。可拖动、倒序、调整偏移。偏移 +1 表示第一张照片使用第二条记录。按编号匹配时倒序仅改变显示顺序。/ Use list order for renumbered scans. Drag or reverse photos and adjust the offset. With +1, the first photo uses the second record.

| 模板字段 / Fields | 填写方式 / Values |
| --- | --- |
| `roll_name` | 顶层胶卷名称，存入 XMP-xmpDM:TapeName / Roll name |
| `frame_number` | 每张照片的非负整数帧号，支持 0、跳号和倒序，模板内不可重复。存入 XMP-aux:ImageNumber / Unique frame number, including zero |
| `Location` | 地点名称，存入 XMP-iptcCore:Location，无需坐标 / Place name independent of GPS |
| `GPSAltitude` | 海拔米数，可为 0 或负值，自动写入海平面上方或下方标记 / Signed meters relative to sea level |
| `Make`, `Model`, `LensMake`, `LensModel` | 相机和镜头的品牌、型号 / Camera and lens make and model |
| `Film`, `Notes` | 胶卷写入 ImageDescription，备注写入 UserComment / Film description and separate comment |
| `ISO`, `FNumber`, `ExposureTime` | 例如 `400`、`2.8`、`"1/125"` / ISO, aperture and shutter speed |
| `FocalLength`, `FocalLengthIn35mmFormat` | 实际焦距和 35 mm 等效焦距，单位为毫米 / Actual and equivalent focal lengths in mm |
| `DateTimeOriginal` | `"2026-10-01 09:30:00"` |
| `GPSLatitude`, `GPSLongitude` | 同时填写或同时省略。南纬、西经用负数 / Supply both coordinates. South and west are negative. |

### Excel 与其他格式 / Excel and other formats

在「获取导入模板」中选择「Excel 模板 (.xlsx)」，替换第 2、3 行示例，每张照片一行。只读取第一张工作表，首行为列名，空行跳过。快门填文本（如 1/125），焦距用毫米，海拔用米。请将公式粘贴为值。保存后直接选择「导入元数据」，核对列映射和照片匹配。旧版 .xls 请先另存为 .xlsx。

Choose **Get Import Template** then **Excel Template (.xlsx)**. Replace both sample rows with your own photos. Keep the headers in row 1 of the first worksheet. Use text for shutter speeds, millimetres for focal lengths and metres for altitude. Paste formulas as values. Import the saved workbook and check column and photo matching.

[Excel 模板](src/resources/DataPrism-template.xlsx) · [TSV 表格示例](docs/import-examples/frames.tsv) · [JSONL 示例](docs/import-examples/frames.jsonl)

JSON 模板使用 UTF-8，字段名区分大小写。报错中的 `frames[0]` 指第一张。普通 JSON 支持单条对象、数组以及原有的胶卷日志结构。JSONL 和 NDJSON 每个非空行放一个独立照片对象，不能把带整卷默认值的模板拆成多行记录。CSV、TSV 和分隔文本 TXT 在首行填写列名，可在导入界面修改映射。

Use UTF-8 and exact template field names. Ordinary JSON can contain a single photo, an array or an existing film log. JSONL and NDJSON take one photo object per nonblank line. CSV, TSV and delimited TXT use a header row and editable column mapping.

## v1.3.0 · 自动调度 / Automatic scheduling

- 程序根据批次规模、CPU、可用内存、最大文件和相似批次吞吐量选择 1–4 个 ExifTool 进程，忽略旧配置中的 `worker_threads`。缩略图单独调度。 / DataPrism chooses 1–4 ExifTool processes automatically and schedules previews separately.
- 同一照片的表格编辑在最后一次更改后约 300 毫秒合并保存。按 Ctrl+S 可立即提交。批量写入、刷新和退出前会先提交待保存的编辑。 / Inline edits coalesce per photo for 300 ms. Ctrl+S, batch writes, refresh and exit flush pending edits.
- 写入后回读一次，核对字段并更新表格。若响应中断，程序只读回现场，不自动重写。 / A single readback verifies writes and updates the table. Interrupted writes are never replayed automatically.
- [Windows 实测和限制 / Windows measurements and limitations](docs/audit/RETEST_1.3.0.md)

## v1.2.1 · 写入核对 / Write verification

- 每批新增照片按文件名排序，追加到现有列表后。可在编辑器拖放或倒序，取消不改变主表。 / Each import appends files in filename order. Reordering in the editor leaves the main table unchanged.
- 关闭“覆盖原文件”后，新提交的任务保留 ExifTool 原件备份。快速写入胶卷会按设计更新备注与描述。 / Disable overwrite to keep ExifTool backups. Quick film edits intentionally replace comments and descriptions.
- 按文件回读核对。失败或未确认时先检查日志和磁盘内容，再决定是否重试。 / Check the log and disk before retrying failed or unverified files.
- Windows 在装好开发依赖后运行 `python docs/audit/evidence/run.py`。附加 `--bench` 测试 36、100、500 张。macOS 另需原生 ExifTool。 / With development dependencies installed, use the Windows runner above. macOS requires native ExifTool.

## 🆕 What's New in v1.2.0
- **📦 Zero-Dependency / 零依赖内置引擎**:
  - **Embedded ExifTool**: Bundled the ExifTool engine directly into the binary (内置 ExifTool 引擎，真正实现“开箱即用”，无需手动安装配置).
  - **Portable Excellence**: Perfected dynamic path resolution for ultimate portability (优化了路径溯源逻辑，确保在不同电脑上都能稳定运行).
- **🧹 Optimized Repository / 仓库持续优化**:
  - **Clean Sync**: Refined `.gitignore` to balance core binary tracking with local noise isolation (精细化 Git 管理，确保核心引擎被追踪的同时保持仓库整洁).

## 🆕 What's New in v1.1.0
- **⚡ Supercharged Performance / 性能飞跃**:
  - **21x Speedup**: Multi-core parallel processing for massive batches (多核并发引擎，大批量处理速度提升 21 倍).
  - **Turbo Preview**: Support for 500MB+ TIFF thumbnails (支持亿级像素超大 TIFF 秒开预览).
- **💎 Visual Refinement / 视觉重塑**:
  - **New Icon**: Frameless, transparent "Prism" design (全新无边框透底“棱镜”图标).
  - **UI Polish**: Perfected alignment and "Cinema Padding" (影院级边距与像素级对齐).
- **🔧 Deep Compatibility / 深度兼容**:
  - **JSON Probe**: Recursive parsing for complex log formats (深度递归解析复杂 JSON 结构).
  - **Smart Fixes**: Auto-correction for dates and GPS coordinates (自动纠正日期与 GPS 格式).
- **🎮 Interaction & Usability / 交互与体验**:
  - **Sequence Reordering**: Drag-and-drop to reorder photos in Metadata Studio (支持照片序列自由拖拽重排).
  - **Interactive Columns**: Customizable table column widths and layout memory (全交互式自定义表头列宽与记忆).

## 🚀 Getting Started / 快速上手

### Prerequisites / 环境要求
- Python 3.10+
- **ExifTool (Now Bundled! / 已内置！)**: No manual installation required for end-users (普通用户无需手动安装配置).

### Installation / 安装
1. Clone / 克隆: `git clone https://github.com/your-username/DataPrism.git`
2. Venv / 虚拟环境: `python -m venv venv`
3. Activate / 激活: `.\venv\Scripts\activate` (Windows)
4. Dependencies / 依赖: `pip install -r requirements.txt`

### Running / 运行
`python main.py`

## 📄 License
MIT License
