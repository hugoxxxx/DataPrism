#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universal metadata parser for JSON/JSONL/NDJSON/CSV/TSV/XLSX/TXT formats
通用元数据解析器，支持 JSON/JSONL/NDJSON/CSV/TSV/XLSX/TXT 格式
"""

import json
import logging
import math
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from src.core.csv_parser import CSVParser, match_header
from src.core.roll_metadata import LENS_FIELDS, altitude, frame_number
from src.utils import gps_utils
from src.utils.i18n import tr
from src.utils.validators import MetadataValidator

logger = logging.getLogger(__name__)


@dataclass
class MetadataEntry:
    """
    Single metadata entry / 单条元数据条目
    """
    camera_make: str | None = None   # Camera brand/make / 相机品牌
    camera_model: str | None = None  # Camera model / 相机型号
    lens_make: str | None = None     # Lens brand/make / 镜头品牌
    lens_model: str | None = None    # Lens model / 镜头型号
    aperture: str | None = None  # f/number / 光圈数值
    shutter_speed: str | None = None  # e.g. "1/125" / 快门速度
    iso: str | None = None  # ISO value / ISO 值
    film_stock: str | None = None  # e.g. "Kodak Portra 400" / 胶片型号
    focal_length: str | None = None  # e.g. "50mm" / 焦距
    focal_length_35mm: str | None = None # 35mm equivalent / 等效焦距
    timestamp: datetime | None = None  # Shot timestamp / 拍摄时间
    shot_date: str | None = None  # Shot date string / 拍摄日期
    location: str | None = None  # Geographic location / 地理位置
    frame_number: int | None = None  # Frame/shot number / 帧编号
    notes: str | None = None  # Additional notes / 附加备注
    roll_name: str | None = None
    gps: str | None = None
    gps_altitude: float | str | None = None


class MetadataParser:
    """
    Universal parser for JSON/JSONL/NDJSON/CSV/TSV/XLSX/TXT metadata files
    JSON/JSONL/NDJSON/CSV/TSV/XLSX/TXT 元数据文件的通用解析器
    """
    
    def __init__(self):
        """Initialize parser / 初始化解析器"""
        self.entries: list[MetadataEntry] = []
    
    def parse_file(self, file_path: str) -> list[MetadataEntry]:
        """
        Parse metadata file (auto-detect format)
        解析元数据文件（自动检测格式）
        
        Args:
            file_path: Path to metadata file / 元数据文件路径
        
        Returns:
            List of MetadataEntry / MetadataEntry 列表
        """
        self.entries = []
        file_ext = Path(file_path).suffix.lower()
        
        if file_ext == '.json':
            return self._parse_json(file_path)
        elif file_ext in (".jsonl", ".ndjson"):
            return self._parse_json_lines(file_path)
        elif file_ext in (".csv", ".tsv", ".xlsx"):
            return self._parse_csv(file_path)
        elif file_ext == '.txt':
            return self._parse_txt(file_path)
        else:
            raise ValueError(tr("Unsupported format: {ext}", ext=file_ext))
    
    @staticmethod
    def _unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(tr("Duplicate JSON field: {field}", field=key))
            result[key] = value
        return result

    def _parse_json_lines(self, file_path: str) -> list[MetadataEntry]:
        """One object per physical line. Never skip malformed records."""
        entries = []
        with open(file_path, encoding="utf-8-sig") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line, object_pairs_hook=self._unique_keys)
                    if not isinstance(row, dict) or "dataprism_version" in row:
                        raise ValueError(tr("Expected one photo object"))
                    entry = self._parse_entry(row)
                    if not any(v is not None for v in vars(entry).values()):
                        raise ValueError(tr("No recognized metadata fields"))
                    entries.append(entry)
                except json.JSONDecodeError as exc:
                    raise ValueError(tr("Invalid JSON at line {line}, column {col}",
                                        line=line_no, col=exc.colno)) from exc
                except (ValueError, TypeError, OverflowError) as exc:
                    raise ValueError(tr("Line {line}: {error}", line=line_no, error=exc)) from exc
        self.entries = entries
        return entries

    def _parse_template(self, data: dict) -> list[MetadataEntry]:
        """Versioned DataPrism roll. Only the documented tags are accepted."""
        version = data["dataprism_version"]
        if type(version) is not int or version != 1:
            raise ValueError(tr("Unsupported DataPrism template version"))
        frames = data.get("frames")
        if not isinstance(frames, list) or not frames:
            raise ValueError(tr("Expected a nonempty frames array"))
        extra = set(data) - {"dataprism_version", "defaults", "frames", "roll_name", "lenses"}
        if extra:
            raise ValueError(tr("Unknown template field: {field}", field=sorted(extra)[0]))
        roll = data.get("roll_name")
        if roll is not None and not isinstance(roll, str):
            raise ValueError(tr("Invalid roll name"))
        defaults = self._template_fields(data.get("defaults", {}), "defaults")
        library = data.get("lenses", {})
        if not isinstance(library, dict):
            raise ValueError(tr("Invalid lens library"))
        lenses = {}
        for key, lens in library.items():
            if not key.strip() or not isinstance(lens, dict) or not lens or set(lens) - LENS_FIELDS:
                raise ValueError(tr("Invalid lens library"))
            lenses[key] = self._template_fields(lens, f"lenses.{key}")
        entries = []
        seen = set()
        for index, row in enumerate(frames):
            label = f"frames[{index}]"
            if not isinstance(row, dict):
                raise ValueError(f"{label}: " + tr("Expected one photo object"))
            row = row.copy()
            lens_id = row.pop("lens_id", None)
            fields = defaults.copy()
            if lens_id is not None:
                if not isinstance(lens_id, str) or lens_id not in lenses:
                    raise ValueError(f"{label}: " + tr("Unknown lens: {name}", name=lens_id))
                for key in LENS_FIELDS:
                    fields.pop(key, None)
                fields.update(lenses[lens_id])
            fields.update(self._template_fields(row, label))
            if roll is not None:
                fields["roll_name"] = roll.strip() or None
            fields = {k: v for k, v in fields.items() if v is not None}
            try:
                if not fields:
                    raise ValueError(tr("No recognized metadata fields"))
                if ("GPSLatitude" in fields) != ("GPSLongitude" in fields):
                    raise ValueError(tr("Provide both latitude and longitude"))
                entry = self._parse_entry(fields)
                if entry.frame_number is not None:
                    if entry.frame_number in seen:
                        raise ValueError(tr("Duplicate frame number: {number}", number=entry.frame_number))
                    seen.add(entry.frame_number)
                entries.append(entry)
            except ValueError as exc:
                raise ValueError(f"{label}: {exc}") from exc
        return entries

    @staticmethod
    def _template_fields(row, label: str) -> dict[str, str | None]:
        if not isinstance(row, dict):
            raise ValueError(f"{label}: " + tr("Expected one photo object"))
        allowed = {"Make", "Model", "LensMake", "LensModel", "FocalLength",
                   "FocalLengthIn35mmFormat", "Film", "ISO", "FNumber", "ExposureTime",
                   "DateTimeOriginal", "GPSLatitude", "GPSLongitude", "Notes", "Location", "GPSAltitude"}
        if label.startswith("frames["):
            allowed.add("frame_number")
        result: dict[str, str | None] = {}
        for key, value in row.items():
            if key not in allowed:
                raise ValueError(f"{label}: " + tr("Unknown template field: {field}", field=key))
            if value is None:
                result[key] = None
                continue
            if type(value) not in (str, int, float) or (isinstance(value, float) and not math.isfinite(value)):
                raise ValueError(f"{label}.{key}: " + tr("Expected text or a number"))
            text = str(value).strip()
            if not text:
                result[key] = None
                continue
            try:
                if key in ("GPSLatitude", "GPSLongitude"):
                    try:
                        gps_utils.coordinate(text, None, "NS" if key == "GPSLatitude" else "EW")
                    except ValueError as exc:
                        raise ValueError(tr("Invalid GPS coordinates")) from exc
                result[key] = MetadataValidator.normalize_fields({key: text})[key]
            except ValueError as exc:
                raise ValueError(f"{label}.{key}: {exc}") from exc
        return result

    def _parse_json(self, file_path: str) -> list[MetadataEntry]:
        """
        Parse JSON metadata file / 解析 JSON 元数据文件
        
        Supports Lightme/Logbook JSON exports
        支持 Lightme/Logbook JSON 导出格式
        """
        try:
            with open(file_path, 'r', encoding='utf-8-sig') as f:
                content = f.read()
                try:
                    data = json.loads(content, object_pairs_hook=self._unique_keys)
                except json.JSONDecodeError:
                    # 保留字符串中的 URL / Strip comments only outside quoted strings.
                    quoted = r'"(?:\\.|[^"\\])*"'
                    def keep_string(m):
                        return m[0] if m[0].startswith('"') else ""
                    clean = re.sub(quoted + r"|//[^\r\n]*", keep_string, content)
                    data = json.loads(re.sub(quoted + r"|,(?=\s*[}\]])", keep_string, clean), object_pairs_hook=self._unique_keys)
            
            self.entries = []
            
            if isinstance(data, dict) and "dataprism_version" in data:
                self.entries = self._parse_template(data)
                return self.entries

            # Support context inheritance (e.g., top-level film stock, date)
            context = {}
            if isinstance(data, dict):
                # Common top-level fields in film log exports
                for key in ['film', 'film_stock', 'roll_name', 'camera', 'lens', 'speed', 'date', 'shot_date', 'time', 'shooting_date', 'create_time', 'lens_model', 'camera_model']:
                    if key in data and not isinstance(data[key], (list, dict)):
                        context[key] = data[key]
                # Special handle for common app variations
                if 'film' in data: context['film_stock'] = data['film']
                if 'date' in data: context['shot_date'] = data['date']
                if 'shooting_date' in data: context['shot_date'] = data['shooting_date']

            # Handle array or object wrapper / 处理数组或对象包装
            entries_data = []
            if isinstance(data, list):
                entries_data = data
                logger.info(f"[DEBUG] JSON is a list with {len(data)} items")
            elif isinstance(data, dict):
                # Try common wrapper keys / 尝试常见的包装键
                for key in ['pictures', 'entries', 'frames', 'shots', 'records', 'items']:
                    if key in data and isinstance(data[key], list):
                        entries_data = data[key]
                        logger.info(f"[DEBUG] Found metadata array in key: {key}")
                        break
                
                # If not found, deep search for the first list of objects
                if not entries_data:
                    entries_data = self._probe_for_metadata_list(data)
                    if entries_data:
                        logger.info("[DEBUG] Auto-detected metadata array via deep probe")

                if not entries_data:
                    if not any(isinstance(v, list) for v in data.values()):
                        single = self._parse_entry(data)
                        if any(v is not None for v in vars(single).values()):
                            self.entries = [single]
                            return self.entries
                    raise ValueError(tr("Unknown JSON structure: Could not find metadata list"))
            else:
                raise ValueError(tr("JSON must be array or object"))
            
            # Parse entries / 解析条目
            logger.info(f"[DEBUG] Starting to parse {len(entries_data)} entries...")
            for idx, entry in enumerate(entries_data):
                if not isinstance(entry, dict):
                    raise ValueError(f"[{idx}]: " + tr("Expected one photo object"))
            self.entries = [self._parse_entry(entry, context) for entry in entries_data]
            logger.info(f"[DEBUG] Finished parsing. Total entries: {len(self.entries)}")
            
            logger.info(f"Parsed {len(self.entries)} entries from JSON: {file_path}")
            return self.entries
        
        except Exception as e:
            logger.error(f"Error parsing JSON: {e}")
            raise
    
    def _parse_csv(self, file_path: str) -> list[MetadataEntry]:
        """
        Parse CSV metadata file / 解析 CSV 元数据文件
        
        Expected format (header required):
        Camera,Lens,Aperture,Shutter,ISO,FilmStock,Notes
        Canon AE-1,50mm f/1.8,f/2.8,1/125,400,Kodak Portra 400,Portrait
        """
        parser = CSVParser(file_path)
        _, rows = parser.parse()
        if parser.issues:
            raise ValueError(tr("Unexpected field count: {rows}", rows=parser.issues[:10]))
        columns: dict[str, str] = {}
        for key in parser.headers:
            tag = key if key in ("GPSLatitudeRef", "GPSLongitudeRef", "GPSAltitudeRef") else match_header(key)
            if tag == "IGNORE":
                continue
            if tag in columns.values():
                raise ValueError(tr("Duplicate target: {field}", field=tr(tag)))
            columns[key] = tag
        self.entries = [
            self._parse_entry({tag: row[key] for key, tag in columns.items() if row[key]})
            for row in rows
        ]
        return self.entries

    def _parse_txt(self, file_path: str) -> list[MetadataEntry]:
        """
        Parse TXT metadata file / 解析 TXT 元数据文件
        
        Expected format (one record per line, fields separated by | or tab):
        Canon AE-1 | 50mm f/1.8 | f/2.8 | 1/125 | 400 | Kodak Portra 400 | Portrait
        or:
        Canon AE-1\t50mm f/1.8\tf/2.8\t1/125\t400\tKodak Portra 400\tPortrait
        """
        try:
            self.entries = []
            
            with open(file_path, 'r', encoding='utf-8-sig') as f:
                lines = f.readlines()
            
            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):  # Skip empty lines and comments
                    continue
                
                # Try to split by | or tab / 尝试用 | 或 \t 分割
                if '|' in line:
                    fields = [f.strip() for f in line.split('|')]
                else:
                    fields = [f.strip() for f in line.split('\t')]
                
                entry = self._parse_txt_row(fields)
                self.entries.append(entry)
            
            logger.info(f"Parsed {len(self.entries)} entries from TXT: {file_path}")
            return self.entries
        
        except Exception as e:
            logger.error(f"Error parsing TXT: {e}")
            raise
    
    def _parse_txt_row(self, fields: list[str]) -> MetadataEntry:
        """
        Parse a single TXT row / 解析单行 TXT
        
        Expected field order: Camera, Lens, Aperture, Shutter, ISO, FilmStock, Notes
        预期字段顺序：相机、镜头、光圈、快门、ISO、胶片、备注
        """
        entry = MetadataEntry()
        
        # Assign fields based on position / 基于位置分配字段
        if len(fields) > 0:
            entry.camera_model = fields[0] or None
        if len(fields) > 1:
            entry.lens_model = fields[1] or None
        if len(fields) > 2:
            entry.aperture = fields[2] or None
        if len(fields) > 3:
            entry.shutter_speed = fields[3] or None
        if len(fields) > 4:
            entry.iso = fields[4] or None
        if len(fields) > 5:
            entry.film_stock = fields[5] or None
        if len(fields) > 6:
            entry.notes = fields[6] or None
        
        return entry
    
    def _probe_for_metadata_list(self, data: Any) -> list[dict] | None:
        """Deeply probe JSON for the first list of dictionaries"""
        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
            return data
        
        if isinstance(data, dict):
            for val in data.values():
                res = self._probe_for_metadata_list(val)
                if res: return res
        return None

    def _parse_entry(self, entry: dict[str, Any], context: dict[str, Any] | None = None) -> MetadataEntry:
        """
        Parse a single JSON entry / 解析单条 JSON 条目
        (Used for JSON parsing - same logic as json_parser.py)
        Supports both Lightme/Logbook and EXIF field names (Lightroom export)
        """
        metadata = MetadataEntry()
        # Apply context defaults if available
        if context:
            metadata.camera_model = str(context.get('camera_model') or context.get('camera') or '') or None
            metadata.lens_model = str(context.get('lens_model') or context.get('lens') or '') or None
            metadata.film_stock = str(context.get('film_stock', '')) or None
            metadata.iso = str(context.get('speed', '')) or None
            metadata.shot_date = str(context.get('shot_date', '')) or None
            metadata.roll_name = str(context.get("roll_name") or "") or None
            metadata.camera_make = str(context.get('camera_make', '')) or None
        
        # Field mapping with fallbacks / 字段映射和备选项
        # Support both Lightme format and EXIF field names (Lightroom, etc.)
        # Make MUST NOT be in camera_fields, otherwise it overwrites Model if Model is missing or checked later
        camera_fields = ['camera_model', 'Model', 'camera', 'body', 'camera_body', 'camera_name']
        lens_fields = ['lens', 'lensmodel', 'lens_model', 'LensModel', 'lens_name', 'optic']
        aperture_fields = ['aperture', 'f_stop', 'f-stop', 'fnumber', 'FNumber', 'MaxApertureValue', 'f_number']
        shutter_fields = ['shutter_speed', 'shutter', 'shutterspeed', 'exposure_time', 'exposuretime', 'ExposureTime']
        iso_fields = ['iso', 'sensitivity', 'ISO', 'ISOSpeed', 'speed', 'film_speed', 'film_rating']
        film_fields = ['film', 'Film', 'film_stock', 'filmstock', 'emulsion', 'Description', 'ReelName', 'SpectralSensitivity', 'film_type']
        focal_fields = ['focal_length', 'focallength', 'focal', 'FocalLength']
        focal_35mm_fields = ['focal_length_35mm', 'focal35mm', '35mm_focal', 'FocalLengthIn35mmFormat']
        timestamp_fields = ['timestamp', 'date', 'time', 'datetime', 'DateTimeOriginal', 'shot_time', 'shooting_date', 'create_time', 'created_at']
        shot_date_fields = ['shot_date', 'shot_date_str', 'date_string', 'DateString', 'DateTimeOriginal', 'DateTime', 'CreateDate', 'ModifyDate', 'SubSecDateTimeOriginal', 'date', 'time', 'datetime']
        location_fields = ['Location', 'location', 'place', 'address', 'geo', 'gps', 'GPSInfo']
        frame_fields = ['frame_number', 'FrameNumber', 'frame', 'number', 'shot_number', 'ImageNumber', 'frame_id']
        notes_fields = ['notes', 'comments', 'comment', 'UserComment', 'Notes', 'remarks', 'description']
        
        def extract_val(fields, entry_dict):
            for f in fields:
                if f in entry_dict and entry_dict[f]:
                    v = entry_dict[f]
                    if isinstance(v, dict):
                        # Hunt for common value keys in nested objects
                        for key in ['name', 'iso', 'formatted', 'value', 'text', 'display_name', 'label']:
                            if key in v and v[key]:
                                return str(v[key])
                        # If it's a simple key-value pair, maybe just use the first value
                        if len(v) == 1:
                            return str(next(iter(v.values())))
                    return v
            return None

        # Extract fields / 提取字段
        make = extract_val(["Make", "Manufacturer", "camera_make"], entry)
        if make:
            metadata.camera_make = str(make)
        
        val = extract_val(camera_fields, entry)
        if val: metadata.camera_model = str(val)

        # Split Lens Make and Model
        lens_make = extract_val(["LensMake", "lens_make"], entry)
        if lens_make:
            metadata.lens_make = str(lens_make)
        val = extract_val(lens_fields, entry)
        if val: metadata.lens_model = str(val)
        
        val = extract_val(aperture_fields, entry)
        if val:
            if isinstance(val, (int, float)):
                metadata.aperture = str(val)
            else:
                metadata.aperture = str(val).replace('f/', '').replace('F/', '').replace(' ', '')

        val = extract_val(shutter_fields, entry)
        if val:
            if isinstance(val, (int, float)):
                metadata.shutter_speed = str(val)
            else:
                metadata.shutter_speed = str(val).replace('\\', '') # Fix escaped slashes

        val = extract_val(iso_fields, entry)
        if val:
            if isinstance(val, (int, float)):
                metadata.iso = str(int(val))
            else:
                metadata.iso = str(val)

        val = extract_val(film_fields, entry)
        if val: metadata.film_stock = str(val)
        
        val = extract_val(focal_fields, entry)
        if val:
            if isinstance(val, (int, float)):
                metadata.focal_length = f"{val}mm"
            else:
                metadata.focal_length = str(val).replace(' ', '')
        
        val = extract_val(focal_35mm_fields, entry)
        if val:
            if isinstance(val, (int, float)):
                metadata.focal_length_35mm = f"{val}mm"
            else:
                metadata.focal_length_35mm = str(val).replace(' ', '')
        
        # Parse timestamp / 解析时间戳
        val = extract_val(timestamp_fields, entry)
        if val:
            try:
                ts_str = str(val)
                # Try Unix timestamp first if it's numeric
                if ts_str.replace('.', '').isdigit():
                    try:
                        val_float = float(ts_str)
                        # Detect milliseconds (e.g., 1716163200000)
                        if val_float > 1e11: 
                            val_float /= 1000.0
                        metadata.timestamp = datetime.fromtimestamp(val_float)
                    except (ValueError, OverflowError, OSError):
                        pass
                
                if not metadata.timestamp:
                    try:
                        metadata.timestamp = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    except ValueError:
                        pass
                if not metadata.timestamp:
                    # Try multiple formats / 尝试多种格式
                    formats = [
                        '%Y-%m-%d %H:%M:%S', '%Y:%m:%d %H:%M:%S', '%Y/%m/%d %H:%M:%S',
                        '%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%dZ',
                        '%Y-%m-%d %H:%M', '%Y/%m/%d %H:%M',
                        '%Y-%m-%d', '%Y/%m/%d', '%Y:%m:%d'
                    ]
                    for fmt in formats:
                        try:
                            # Standardize 'Z', 'T' and handles common variations
                            clean_ts = ts_str.replace('Z', '+0000').replace('T', ' ').replace('/', ':').replace('-', ':')
                            metadata.timestamp = datetime.strptime(clean_ts, fmt.replace('/', ':').replace('-', ':'))
                            break
                        except ValueError:
                            continue
            except Exception as e:
                logger.warning(f"Could not parse timestamp '{val}': {e}")
        
        # Parse shot date string / 解析拍摄日期字符串
        val = extract_val(shot_date_fields, entry)
        if val: 
            val_str = str(val).strip()
            # If the "date" field is just a numeric timestamp, let fallback handle it
            if val_str.replace('.', '').isdigit() and len(val_str) >= 10:
                pass
            else:
                # 1. Standardize separators and remove ISO clutter
                # 标准化分隔符并移除 ISO 杂质 (T, Z, +00:00)
                s = re.sub(r"[+-]\d\d:?\d\d$", "", val_str).replace("T", " ").removesuffix("Z").strip()
                # 2. Format specifically: YYYY-MM-DD HH:MM:SS
                if ' ' in s:
                    d_p, t_p = s.split(' ', 1)
                    metadata.shot_date = f"{d_p.replace(':', '-').replace('/', '-')} {t_p.replace('-', ':')}"
                else:
                    metadata.shot_date = s.replace(':', '-').replace('/', '-')
                
                # Trim subseconds / 裁剪毫秒级后缀
                if '.' in metadata.shot_date:
                    metadata.shot_date = metadata.shot_date.split('.')[0]
                metadata.shot_date = metadata.shot_date.strip()
        
        if not metadata.shot_date and metadata.timestamp:
            # Fallback: use timestamp if no explicit string date field
            # 兜底：如果没有显式的日期字符串，则使用解析出的时间戳
            # Use user-friendly format for UI; converted back to EXIF standard on write
            # 使用用户友好的 UI 格式；写入时再转换回 EXIF 标准
            metadata.shot_date = metadata.timestamp.strftime('%Y-%m-%d %H:%M:%S')
        
        # Parse location / 解析地理位置
        gps_lat = entry.get('GPSLatitude')
        gps_lon = entry.get('GPSLongitude')
        gps_lat_ref = entry.get('GPSLatitudeRef')
        gps_lon_ref = entry.get('GPSLongitudeRef')
        if (gps_lat is None) != (gps_lon is None):
            raise ValueError(tr("Provide both latitude and longitude"))
        if gps_lat is not None:
            metadata.gps = gps_utils.format_gps_pair(gps_lat, gps_lat_ref, gps_lon, gps_lon_ref)
            if not metadata.gps:
                raise ValueError(tr("Invalid GPS coordinates"))
        metadata.gps_altitude = altitude(entry.get("GPSAltitude"), entry.get("GPSAltitudeRef"))
        for field in location_fields:
            value = entry.get(field)
            if not value:
                continue
            if isinstance(value, dict):
                value = ", ".join(f"{k}:{v}" for k, v in value.items())
            elif isinstance(value, (list, tuple)):
                value = ", ".join(map(str, value))
            text = str(value).strip()
            coordinates = gps_utils.parse_location_string(text.replace(";", ","))
            if coordinates and field != "Location":
                metadata.gps = metadata.gps or coordinates
            elif not metadata.location:
                metadata.location = text
        roll = entry.get("roll_name", entry.get("RollName", entry.get("TapeName")))
        if roll:
            metadata.roll_name = str(roll).strip()
        for field in frame_fields:
            if entry.get(field) not in (None, ""):
                metadata.frame_number = frame_number(entry[field])
                break

        # Extract notes / 提取备注
        for field in notes_fields:
            if field in entry and entry[field]:
                metadata.notes = str(entry[field])
                break
        
        return metadata
    
    def get_entries(self) -> list[MetadataEntry]:
        """Get parsed entries / 获取已解析的条目"""
        return self.entries


