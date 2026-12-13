# DataPrism 📸

DataPrism v1.3.0 uses ExifTool to write camera, lens, exposure and location data to batches of photos. You can record a whole roll of film and change lenses between frames.

DataPrism v1.3.0 使用 ExifTool 批量写入照片元数据。可以为整卷胶片设置相机、胶卷和感光度，再逐张填写镜头、曝光参数和拍摄地点。

**[Windows 下载 / Download v1.3.0](https://github.com/hugoxxxx/DataPrism/releases/download/v1.3.0/DataPrism_v1.3.0.exe)** · [发布说明 / Release notes](https://github.com/hugoxxxx/DataPrism/releases/tag/v1.3.0) · [Excel 模板](https://github.com/hugoxxxx/DataPrism/releases/download/v1.3.0/DataPrism-template.xlsx) · [JSON 模板](https://github.com/hugoxxxx/DataPrism/releases/download/v1.3.0/DataPrism-template.json)

## 🖼️ UI Preview / 界面预览

| Chinese / 中文 | English / 英文 |
| :--- | :--- |
| **照片列表与详情**<br>[![照片列表与详情](docs/screenshots/v1.3.0/main-zh.png)](docs/screenshots/v1.3.0/main-zh.png) | **Photo list and details**<br>[![Photo list and details](docs/screenshots/v1.3.0/main-en.png)](docs/screenshots/v1.3.0/main-en.png) |
| **元数据工作室与列映射**<br>[![元数据工作室与列映射](docs/screenshots/v1.3.0/editor-zh.png)](docs/screenshots/v1.3.0/editor-zh.png) | **Metadata Studio and column mapping**<br>[![Metadata Studio and column mapping](docs/screenshots/v1.3.0/editor-en.png)](docs/screenshots/v1.3.0/editor-en.png) |
| **设置**<br>[![设置](docs/screenshots/v1.3.0/settings-zh.png)](docs/screenshots/v1.3.0/settings-zh.png) | **Settings**<br>[![Settings](docs/screenshots/v1.3.0/settings-en.png)](docs/screenshots/v1.3.0/settings-en.png) |

## 🌟 Features / 功能特点

- **Batch editing / 批量编辑** — Apply shared camera and film settings to selected photos or the whole list. 为选中的照片或全部照片写入相机与胶卷信息。
- **Film rolls / 胶卷记录** — Record the frame number, lens, exposure, time and notes for each shot. 同一卷可逐张更换镜头，分别记录帧号、曝光、时间和备注。
- **Location / 拍摄地点** — Enter a place name with or without GPS coordinates and altitude. 地点名称可以单独填写，也可附上经纬度和海拔。
- **Import / 元数据导入** — Read Excel, JSON, JSONL, NDJSON, CSV, TSV and delimited TXT files. 支持中文表头，可在导入时调整列映射。
- **Bilingual interface / 双语界面** — Switch between English and Simplified Chinese. 支持中英文切换，可配置日志、原件备份和便携模式。

## 🆕 What's New in v1.3.0

- **Excel and JSON templates / Excel 与 JSON 模板**<br>
  Choose **Get Import Template** to save a sample file. DataPrism reads the first worksheet of an Excel file.<br>
  点击「获取导入模板」保存示例。Excel 第一张工作表每行对应一张照片，JSON 可设置整卷默认值。两种模板都能直接填写每张照片的镜头型号。
- **Frame matching / 帧号匹配**<br>
  Match the trailing number in a filename to a frame. Use list order or an offset for renumbered scans.<br>
  例如，文件 `R001_04.jpg` 对应第 4 帧。即使漏扫第 3 帧，后续照片也能按尾号匹配。扫描件重新编号后可改用列表顺序或设置偏移。
- **Automatic scheduling / 自动并发**<br>
  DataPrism reuses ExifTool processes and adjusts concurrency to the workload. It reads back each write to verify the result.<br>
  根据批次和系统资源自动调度 1–4 个 ExifTool 进程。写入后回读核对并刷新表格，响应中断时不会自动重复写入。
- **Workspace / 工作区**<br>
  Click the empty workspace to add photos. Review the selected photo on the right and collapse the activity log when you need more space.<br>
  点击空白区域即可添加照片。右侧显示照片详情，下方操作记录可收起。切换语言时，表头、菜单和提示同步更新。

[导入指南 / Import guide](docs/metadata-import.md) · [完整更新日志 / Change log](https://github.com/hugoxxxx/DataPrism/blob/v1.3.0/change_log.md)

## 🆕 What's New in v1.2.1

- **Write verification / 写入核对** — Check each photo after writing and review failed or unconfirmed results in the log. 写入后逐张核对，失败或未确认的照片可在日志中排查。
- **Photo order / 照片顺序** — Each batch is sorted by filename before it joins the list. 新照片按文件名排序后追加到列表，编辑器内可拖动或倒序排列。

## 🆕 What's New in v1.2.0

- **Bundled ExifTool / 内置引擎** — The Windows executable includes ExifTool. Windows 用户无需单独安装 ExifTool。
- **Portable mode / 便携模式** — Store settings and history beside the application. 支持将配置和历史记录保存在程序目录。

## 🆕 What's New in v1.1.0

- **Performance / 性能** — Added parallel processing and previews for large TIFF files. 支持并行处理和大尺寸 TIFF 预览。
- **Editing / 编辑体验** — Added drag-and-drop ordering and saved column widths. 支持拖放排序和表格列宽记忆。

## 🚀 Getting Started / 快速上手

### Prerequisites / 环境要求

The [Windows executable](https://github.com/hugoxxxx/DataPrism/releases/tag/v1.3.0) includes Python and ExifTool. Running from source requires Python 3.10 or later. On macOS, install ExifTool separately.

Windows 用户下载可执行文件即可运行。源码运行需要 Python 3.10 或更高版本，macOS 还需单独安装 ExifTool。

### Installation / 安装

For a Windows source checkout, use PowerShell. Windows 用户如需从源码运行，可在 PowerShell 中执行以下命令。

```powershell
git clone --branch v1.3.0 --depth 1 https://github.com/hugoxxxx/DataPrism.git
cd DataPrism
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Running / 运行

Open `DataPrism_v1.3.0.exe` or run `.\venv\Scripts\python.exe main.py` from the source directory. 双击程序即可启动，或在源码目录运行上述 Python 命令。

1. **Add Photos / 添加照片** — Click the empty workspace and select your scans. 点击空白区域，选择要编辑的照片。
2. **Get Import Template / 获取导入模板** — Replace both sample rows with your own records. 选择 Excel 或 JSON，替换两条示例记录。
3. **Import Metadata / 导入元数据** — Check the filenames, frame numbers and match count before writing. 核对文件名、帧号和匹配数量，确认后写入。

> **Backups / 原件备份**<br>
> Quick film-stock edits replace existing comments and descriptions. Turn off **Overwrite Original Files** in Settings to keep backups.<br>
> 快速修改胶卷型号会覆盖原有备注和描述。如需保留备份，请先在设置中关闭「覆盖原始文件」。

## 📄 License

MIT License
