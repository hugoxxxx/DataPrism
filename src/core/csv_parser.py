#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV Parser for metadata import
CSV 元数据导入解析器
"""

import csv
import io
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
        self.delimiter = "\t" if Path(self.file_path).suffix.lower() == ".tsv" else max(",\t;", key=first.count)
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
