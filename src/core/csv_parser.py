#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV Parser for metadata import
CSV 元数据导入解析器
"""

import csv
import io
import re
from pathlib import Path

from src.utils.i18n import tr


class CSVParser:
    """
    CSV/TXT file parser with automatic delimiter detection
    支持自动检测分隔符的 CSV/TXT 文件解析器
    """

    def __init__(self, file_path: str):
        """
        Initialize CSV parser
        初始化 CSV 解析器

        Args:
            file_path: Path to CSV/TXT file / CSV/TXT 文件路径
        """
        self.file_path = file_path
        self.delimiter = None
        self.headers = []
        self.rows = []

    def parse(self) -> tuple[list[str], list[dict[str, str]]]:
        """保留行序与缺失值 / Preserve row order and empty fields."""
        raw = Path(self.file_path).read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("gb18030")
        self.rows, self.headers, self.issues = [], [], []
        if not text.strip():
            return [], []
        first = text.splitlines()[0]
        self.delimiter = (
            "\t" if Path(self.file_path).suffix.lower() == ".tsv" else max(",\t;", key=first.count)
        )
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=self.delimiter, strict=True)
        self.headers = [h.strip() for h in next(reader)]
        if not all(self.headers) or len(set(self.headers)) != len(self.headers):
            raise ValueError(tr("Empty or duplicate header"))
        for cells in reader:
            if len(cells) != len(self.headers):
                self.issues.append(reader.line_num)
            self.rows.append(
                {key: cells[i].strip() if i < len(cells) else "" for i, key in enumerate(self.headers)}
            )
        return self.headers, self.rows

    def get_preview(self, num_rows: int = 5) -> list[dict[str, str]]:
        """
        Get preview of first N rows
        获取前 N 行的预览

        Args:
            num_rows: Number of rows to preview / 预览行数

        Returns:
            List of first N rows / 前 N 行数据
        """
        return self.rows[:num_rows]


def match_header(header: str) -> str:
    """Shared file import and mapping-dialog suggestions."""
    h = header.lower().strip()
    chinese = {
        "卷名": "RollName",
        "胶卷名称": "RollName",
        "胶卷名": "RollName",
        "帧号": "FrameNumber",
        "序号": "FrameNumber",
        "底片编号": "FrameNumber",
        "地点": "Location",
        "地点名称": "Location",
        "位置": "Location",
        "海拔": "GPSAltitude",
        "海拔高度": "GPSAltitude",
        "海拔（米）": "GPSAltitude",
        "相机品牌": "Make",
        "相机型号": "Model",
        "镜头品牌": "LensMake",
        "镜头型号": "LensModel",
        "光圈": "FNumber",
        "快门": "ExposureTime",
        "快门速度": "ExposureTime",
        "感光度": "ISO",
        "焦距": "FocalLength",
        "等效焦距": "FocalLengthIn35mmFormat",
        "胶卷": "Film",
        "胶卷型号": "Film",
        "备注": "Notes",
        "拍摄时间": "DateTimeOriginal",
        "拍摄日期": "DateTimeOriginal",
        "日期": "DateTimeOriginal",
        "经度": "GPSLongitude",
        "纬度": "GPSLatitude",
    }
    if h in chinese:
        return chinese[h]
    exact = {
        key.lower(): key
        for key in (
            "Make",
            "Model",
            "LensModel",
            "LensMake",
            "ExposureTime",
            "FNumber",
            "FocalLength",
            "FocalLengthIn35mmFormat",
            "Notes",
            "ISO",
            "DateTimeOriginal",
            "GPSLatitude",
            "GPSLongitude",
        )
    }
    compact = re.sub(r"[ _-]", "", h)
    extra = {
        "manufacturer": "Make",
        "sensitivity": "ISO",
        "emulsion": "Film",
        "comments": "Notes",
        "gpslatituderef": "IGNORE",
        "gpslongituderef": "IGNORE",
        "gpsaltituderef": "IGNORE",
        "frame": "FrameNumber",
        "framenumber": "FrameNumber",
        "imagenumber": "FrameNumber",
        "rollname": "RollName",
        "tapename": "RollName",
        "location": "Location",
        "place": "Location",
        "address": "Location",
        "gpsaltitude": "GPSAltitude",
        "altitude": "GPSAltitude",
        "elevation": "GPSAltitude",
    }
    if compact in extra:
        return extra[compact]
    if compact in exact:
        return exact[compact]
    if "lens" in h:
        return "LensMake" if "make" in h else "LensModel"
    if "camera" in h and "make" in h:
        return "Make"
    if compact in ("comment", "usercomment"):
        return "Notes"
    if "exposure" in h and "time" in h:
        return "ExposureTime"
    if any(k in h for k in ["date", "time"]):
        return "DateTimeOriginal"
    if "lat" in h:
        return "GPSLatitude"
    if any(k in h for k in ["lon", "lng"]):
        return "GPSLongitude"
    if any(k in h for k in ["camera", "body", "model"]):
        return "Model"
    if "lens" in h:
        return "LensModel"
    if "iso" in h:
        return "ISO"
    if any(k in h for k in ["aperture", "f-"]):
        return "FNumber"
    if any(k in h for k in ["shutter", "speed"]):
        return "ExposureTime"
    if "35mm" in h or "equivalent" in h:
        return "FocalLengthIn35mmFormat"
    if "focal" in h:
        return "FocalLength"
    if "film" in h:
        return "Film"
    return "IGNORE"
