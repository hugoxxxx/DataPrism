# 元数据导入 / Metadata import

1. 在左侧点击「获取导入模板」中的「JSON 模板 (.json)」，或使用[示例文件](https://github.com/hugoxxxx/DataPrism/blob/v1.3.0/src/resources/DataPrism-template.json)。示例为两张照片使用不同镜头的虚构记录，写入前请替换其中的器材、胶卷、地点、坐标和拍摄参数。 / Choose **Get Import Template** then **JSON Template (.json)** and replace the two example records with your own data.
2. 保留 `dataprism_version` 为数字 `1`。`defaults` 是整卷共用字段，`frames` 中每个对象对应一张照片。省略字段会继承默认值，显式填写 `null` 或空字符串会跳过该字段，保留照片原值。 / Omitted fields inherit defaults. Explicit null or empty strings skip the field without clearing EXIF.
3. 可在顶层填写卷名 `roll_name`。每张照片直接填写镜头品牌 `LensMake`、型号 `LensModel`、焦距 `FocalLength` 和等效焦距 `FocalLengthIn35mmFormat`。焦距以毫米为单位。 / Optionally set `roll_name` at the top level. Enter the lens make, model, focal length and 35 mm equivalent directly in each frame. Use millimetres for both focal lengths.
4. 添加照片，点击「导入元数据」。核对预览中的文件名、帧号和匹配数量，再确认写入。 / Add photos and import metadata. Check filenames, frame numbers and the match count before writing.

## 照片匹配 / Matching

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

## Excel 与其他格式 / Excel and other formats

在「获取导入模板」中选择「Excel 模板 (.xlsx)」，替换第 2、3 行示例，每张照片一行。只读取第一张工作表，首行为列名，空行跳过。快门填文本（如 1/125），焦距用毫米，海拔用米。请将公式粘贴为值。保存后直接选择「导入元数据」，核对列映射和照片匹配。旧版 .xls 请先另存为 .xlsx。

Choose **Get Import Template** then **Excel Template (.xlsx)**. Replace both sample rows with your own photos. Keep the headers in row 1 of the first worksheet. Use text for shutter speeds, millimetres for focal lengths and metres for altitude. Paste formulas as values. Import the saved workbook and check column and photo matching.

[Excel 模板](https://github.com/hugoxxxx/DataPrism/blob/v1.3.0/src/resources/DataPrism-template.xlsx) · [TSV 表格示例](https://github.com/hugoxxxx/DataPrism/blob/v1.3.0/docs/import-examples/frames.tsv) · [JSONL 示例](https://github.com/hugoxxxx/DataPrism/blob/v1.3.0/docs/import-examples/frames.jsonl)

JSON 模板使用 UTF-8，字段名区分大小写。报错中的 `frames[0]` 指第一张。普通 JSON 支持单条对象、数组以及原有的胶卷日志结构。JSONL 和 NDJSON 每个非空行放一个独立照片对象，不能把带整卷默认值的模板拆成多行记录。CSV、TSV 和分隔文本 TXT 在首行填写列名，可在导入界面修改映射。

Use UTF-8 and exact template field names. Ordinary JSON can contain a single photo, an array or an existing film log. JSONL and NDJSON take one photo object per nonblank line. CSV, TSV and delimited TXT use a header row and editable column mapping.
