#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Data model for managing image metadata with caching
用于管理带缓存的图像元数据的数据模型
"""

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    Qt,
    Signal,
)
from PySide6.QtGui import QPixmap

from src.core.roll_metadata import (
    ALTITUDE,
    FRAME,
    PLACE,
    ROLL,
    altitude,
    altitude_tags,
    frame_number,
)
from src.utils import gps_utils
from src.utils.i18n import tr
from src.utils.validators import MetadataValidator

logger = logging.getLogger(__name__)
Index = QModelIndex | QPersistentModelIndex
ROOT_INDEX = QModelIndex()


@dataclass
class PhotoItem:
    """
    Data structure for a single photo with metadata
    单个照片及其元数据的数据结构
    """

    file_path: str
    file_name: str
    exif_data: dict[str, Any] | None = None  # Cached EXIF data
    thumbnail: QPixmap | None = None  # Cached thumbnail
    status: str = "pending"  # Status: pending, loaded, modified, error
    is_modified: bool = False
    edits: dict[int, str] = field(default_factory=dict)
    saving: int = 0
    pending: bool = False

    # Extended metadata fields / 扩展元数据字段
    aperture: str | None = None  # e.g., "2.8"
    shutter_speed: str | None = None  # e.g., "1/125"
    iso: str | None = None  # e.g., "400"
    film_stock: str | None = None  # e.g., "Kodak Portra 400"
    notes: str | None = None
    focal_length: str | None = None  # e.g., "80mm"
    focal_length_35mm: str | None = None  # e.g., "50mm"
    location: str | None = None  # e.g., "Tokyo, JP"
    serial_number: str | None = None
    gps: str | None = None
    gps_altitude: float | None = None
    rotation: int = 0  # Rotation in degrees / 旋转角度 (0, 90, 180, 270)


class PhotoDataModel(QAbstractTableModel):
    """
    Model for managing photo list with efficient data handling
    用于高效管理照片列表的模型

    Features:
    - Lazy loading of EXIF data (on demand) / 延迟加载 EXIF 数据
    - Thumbnail caching / 缩略图缓存
    - Batch operations support / 批操作支持
    - Change tracking / 变更追踪
    """

    # Column definitions
    # 列定义
    COLUMNS = (
        "File",
        "C-Make",
        "C-Model",
        "L-Make",
        "L-Model",
        "Aperture",
        "Shutter",
        "ISO",
        "Focal",
        "F35mm",
        "Film Stock",
        "Location",
        "Date",
        "RollName",
        "FrameNumber",
        "Coordinates",
        "GPSAltitude",
        "Notes",
    )

    # Signal emitted when data changes and needs to be written to EXIF
    # 当数据改变且需要写入 EXIF 时发出的信号
    dataChangedForWrite = Signal(str, dict)  # file_path, exif_data

    def __init__(self, parent=None):
        """Initialize model / 初始化模型"""
        super().__init__(parent)
        self.photos: list[PhotoItem] = []
        self._rows = {}
        self.exif_cache: dict[str, dict[str, Any]] = {}  # Cache for EXIF data
        self.modified_items: set = set()  # Track which items have changed

    def rowCount(self, parent: Index = ROOT_INDEX) -> int:
        """Return number of rows / 返回行数"""
        return 0 if parent.isValid() else len(self.photos)

    def columnCount(self, parent: Index = ROOT_INDEX) -> int:
        """Return number of columns / 返回列数"""
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Return header data / 返回标题数据"""
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return tr(self.COLUMNS[section])
        return None

    def flags(self, index: Index) -> Qt.ItemFlag:
        """Return item flags / 返回项目标志"""
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags

        col = index.column()
        # Columns that can be edited: C-Make through Notes
        # 可编辑的列：相机品牌到备注
        if 1 <= col < len(self.COLUMNS) and self.photos[index.row()].exif_data is not None:
            return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable

        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def setData(self, index: Index, value: Any, role: int = Qt.ItemDataRole.EditRole) -> bool:
        """Set data for given index / 为给定索引设置数据"""
        if not index.isValid() or role != Qt.ItemDataRole.EditRole:
            return False

        row = index.row()
        col = index.column()
        if not 0 <= row < len(self.photos) or not 1 <= col < len(self.COLUMNS):
            return False
        photo = self.photos[row]
        if photo.exif_data is None:
            return False
        text = str(value).strip()
        tag = self.TAGS[col]
        fields = {tag: text}
        if col == 10:
            fields = {"UserComment": f"Film: {text}" if text else "", "ImageDescription": text}
        elif tag == "UserComment":
            if text == (self.data(index, Qt.ItemDataRole.EditRole) or "").strip():
                return False
            # Keep legacy values that exist only in the comment when replacing it.
            if (photo.notes or "") != (photo.exif_data.get("UserComment") or ""):
                if (photo.film_stock and not photo.exif_data.get("Film")
                        and not photo.exif_data.get("ImageDescription") and 10 not in photo.edits):
                    fields["ImageDescription"] = photo.film_stock
                if photo.location and not photo.exif_data.get("Location") and 11 not in photo.edits:
                    fields[PLACE] = photo.location
        try:
            if tag == FRAME and text:
                fields[tag] = str(frame_number(text))
            elif tag == ALTITUDE:
                fields = altitude_tags(text)
            elif tag == "Coordinates":
                gps = gps_utils.parse_gps_to_exif(text) if text else ("", "", "", "")
                if not gps:
                    return False
                fields = dict(zip(("GPSLatitude", "GPSLatitudeRef", "GPSLongitude", "GPSLongitudeRef"), gps))
            fields = MetadataValidator.normalize_fields(fields)
        except ValueError as exc:
            logger.warning("Invalid edit: %s", exc)
            return False
        if col == 12:
            fields.update(CreateDate=fields[tag], ModifyDate=fields[tag])
        # 未连接写入器的独立模型保留本地编辑 / Standalone models edit locally.
        if not self.parent():
            local = {k.split(":")[-1]: v for k, v in fields.items()}
            self.set_exif_data(photo.file_path, {**photo.exif_data, **local})
        else:
            photo.edits[col] = text
            self.dataChanged.emit(index, index)
        self.dataChangedForWrite.emit(photo.file_path, fields)
        return True

    TAGS = (
        "FileName",
        "Make",
        "Model",
        "LensMake",
        "LensModel",
        "FNumber",
        "ExposureTime",
        "ISO",
        "FocalLength",
        "FocalLengthIn35mmFormat",
        "ImageDescription",
        PLACE,
        "DateTimeOriginal",
        ROLL,
        FRAME,
        "Coordinates",
        ALTITUDE,
        "UserComment",
    )

    def removeRows(self, row: int, count: int, parent: Index = ROOT_INDEX) -> bool:
        """Remove rows from model / 从模型中移除行"""
        if count <= 0 or row < 0 or row + count > len(self.photos):
            return False

        self.beginRemoveRows(parent, row, row + count - 1)

        # Remove photos and their cache / 移除照片及其缓存
        for i in range(row + count - 1, row - 1, -1):
            photo = self.photos.pop(i)
            if photo.file_path in self.exif_cache:
                del self.exif_cache[photo.file_path]
            if photo.file_path in self.modified_items:
                self.modified_items.remove(photo.file_path)

        self._rows = {self.key(p.file_path): i for i, p in enumerate(self.photos)}
        self.endRemoveRows()
        return True

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole):
        """按列展示 / Keep the editable source value separate from display."""
        if not index.isValid() or not 0 <= index.row() < len(self.photos):
            return None
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return None
        photo = self.photos[index.row()]
        col = index.column()
        display = role == Qt.ItemDataRole.DisplayRole
        if col == 0:
            return photo.file_name
        if photo.exif_data is None:
            return tr("error" if photo.status == "error" else "Loading...") if display else ""
        if col in photo.edits:
            return photo.edits[col] or ("--" if display else "")
        if 5 <= col <= 11:
            value = getattr(photo, self.DERIVED[col - 5])
        else:
            tag = self.TAGS[col]
            if tag == "Coordinates":
                value = photo.gps
            elif tag == "UserComment":
                value = photo.notes
            elif tag == ALTITUDE:
                value = photo.gps_altitude
            else:
                value = photo.exif_data.get(tag.split(":")[-1])
        if value is None or value == "":
            return "--" if display else ""
        text = str(value)
        if display and col == 12:
            return text[:10].replace(":", "-").replace("/", "-") + text[10:].replace("T", " ")
        if display and col == 6 and "/" not in text:
            return text.rstrip("sS") + "S"
        if display and col in (8, 9):
            return re.sub(r"\.0(?= mm$)", "", text)
        return text

    DERIVED = (
        "aperture",
        "shutter_speed",
        "iso",
        "focal_length",
        "focal_length_35mm",
        "film_stock",
        "location",
    )

    def add_photos(self, file_paths: list[str]) -> list[str]:
        """
        Add photos to model
        将照片添加到模型

        Args:
            file_paths: List of image file paths / 图像文件路径列表
        """
        seen = set(self._rows)
        new = []
        for path in file_paths:
            key = self.key(path)
            if key not in seen:
                seen.add(key)
                new.append(path)
        new.sort(key=lambda path: Path(path).name.casefold())
        if new:
            first = len(self.photos)
            self.beginInsertRows(QModelIndex(), first, first + len(new) - 1)
            for path in new:
                self._rows[self.key(path)] = len(self.photos)
                self.photos.append(PhotoItem(path, Path(path).name))
            self.endInsertRows()
        return new

    @staticmethod
    def key(path):
        """统一路径键 / Use platform-aware path keys."""
        return os.path.normcase(os.path.abspath(path))

    def lookup(self, path):
        row = self._rows.get(self.key(path))
        return self.photos[row] if row is not None else None

    def apply_updates(self, updates):
        """Emit one change per contiguous range of updated rows."""
        rows = set()
        for path, data, outcome in updates:
            row = self._rows.get(self.key(path))
            if row is None:
                continue
            rows.add(row)
            photo = self.photos[row]
            if data is not None or outcome is None:
                self.set_exif_data(path, data, notify=False)
            if outcome is not None:
                photo.saving = max(0, photo.saving - 1)
                if outcome == "success":
                    self.mark_modified(path, notify=False)
                photo.status = "saved" if outcome == "success" else "save_failed"
                if not (photo.pending or photo.saving):
                    photo.edits.clear()
            if photo.pending or photo.saving:
                photo.status = "pending_save" if photo.pending else "saving"
        first = last = -1
        for row in sorted(rows):
            if first < 0 or row != last + 1:
                if first >= 0:
                    self.dataChanged.emit(self.index(first, 0), self.index(last, len(self.COLUMNS)-1))
                first = row
            last = row
        if first >= 0:
            self.dataChanged.emit(self.index(first, 0), self.index(last, len(self.COLUMNS)-1))

    def set_exif_data(self, file_path, exif_data, notify=True):
        """完整替换派生值 / Clear cached fields missing from a fresh read."""
        idx = self._rows.get(self.key(file_path))
        if idx is None:
            return
        photo = self.photos[idx]
        photo.exif_data = exif_data
        photo.status = "loaded" if exif_data is not None else "error"
        for name in (
            "aperture",
            "shutter_speed",
            "iso",
            "film_stock",
            "focal_length",
            "focal_length_35mm",
            "location",
            "serial_number",
        ):
            setattr(photo, name, None)
        self._parse_exposure_data(photo, exif_data or {})
        if notify:
            self.dataChanged.emit(self.index(idx, 0), self.index(idx, len(self.COLUMNS) - 1))

    def _parse_exposure_data(self, photo: PhotoItem, exif_data: dict[str, Any]) -> None:
        """
        Parse and format exposure data from EXIF
        从 EXIF 解析并格式化曝光数据
        """
        # Aperture / 光圈
        if "FNumber" in exif_data:
            try:
                f_num = float(exif_data["FNumber"])
                photo.aperture = f"{f_num:g}"
            except (ValueError, TypeError):
                photo.aperture = str(exif_data["FNumber"])
        elif "Aperture" in exif_data:
            photo.aperture = str(exif_data["Aperture"])

        # Shutter Speed / 快门速度
        if "ExposureTime" in exif_data:
            exp_time = exif_data["ExposureTime"]
            if isinstance(exp_time, str) and "/" in exp_time:
                photo.shutter_speed = exp_time
            else:
                try:
                    exp_float = float(exp_time)
                    inverse = 1 / exp_float if 1e-9 < exp_float < 1 else 0
                    if inverse and abs(inverse - round(inverse)) < 1e-5:
                        photo.shutter_speed = f"1/{round(inverse)}"
                    else:
                        photo.shutter_speed = str(exp_float)
                except (ValueError, TypeError):
                    photo.shutter_speed = str(exp_time)
        elif "ShutterSpeed" in exif_data:
            photo.shutter_speed = str(exif_data["ShutterSpeed"])

        # ISO
        if "ISO" in exif_data:
            photo.iso = str(exif_data["ISO"])

        # Focal Length / 焦距
        if "FocalLength" in exif_data:
            focal = exif_data["FocalLength"]
            if isinstance(focal, str) and "mm" in focal:
                photo.focal_length = focal
            else:
                try:
                    focal_float = float(focal)
                    photo.focal_length = f"{focal_float:g} mm"
                except (ValueError, TypeError):
                    photo.focal_length = str(focal)

        # Focal Length (35mm)
        if "FocalLengthIn35mmFormat" in exif_data:
            f35 = exif_data["FocalLengthIn35mmFormat"]
            try:
                f35_float = float(f35)
                photo.focal_length_35mm = f"{f35_float:g} mm"
            except (ValueError, TypeError):
                photo.focal_length_35mm = str(f35)

        # Serial Number / 序列号
        if "SerialNumber" in exif_data:
            photo.serial_number = str(exif_data["SerialNumber"])

        # Film Stock & Location (Film / ImageDescription / UserComment / GPS)
        # 胶卷型号和位置（Film / ImageDescription / UserComment / GPS）

        # First, try to read from Film field (standard EXIF field)
        # 首先尝试从 Film 字段读取（标准 EXIF 字段）
        if "Film" in exif_data:
            photo.film_stock = str(exif_data["Film"])

        user_comment = str(exif_data.get("UserComment") or "")

        photo.gps = gps_utils.format_gps_pair(
            exif_data.get("GPSLatitude"), exif_data.get("GPSLatitudeRef"),
            exif_data.get("GPSLongitude"), exif_data.get("GPSLongitudeRef"),
        )
        try:
            photo.gps_altitude = altitude(exif_data.get("GPSAltitude"), exif_data.get("GPSAltitudeRef"))
        except ValueError:
            photo.gps_altitude = None
        photo.location = str(exif_data.get("Location") or "") or None
        description = str(exif_data.get("ImageDescription") or "")
        photo.film_stock = photo.film_stock or description or None

        # Legacy combined comments only fill missing values.
        for part in user_comment.split("|"):
            key, _, value = part.strip().partition(":")
            if key.lower() == "film" and not photo.film_stock:
                photo.film_stock = value.strip() or None
            elif key.lower() == "location" and not photo.location:
                photo.location = value.strip() or None
        if not photo.film_stock and any(
            key in user_comment.lower() for key in ["kodak", "fuji", "ilford", "portra", "tri-x"]
        ):
            photo.film_stock = user_comment

        # Hide only leading legacy fields that agree with the displayed metadata.
        # Preserve the original EXIF, conflicting values and any remaining free text.
        notes = user_comment
        for label, current in (("film", photo.film_stock), ("location", photo.location)):
            part, _, rest = notes.partition("|")
            key, _, value = part.partition(":")
            if not current or key.strip().casefold() != label or value.strip().casefold() != current.strip().casefold():
                break
            if len(value.strip().splitlines()) != 1:
                break
            notes = rest.lstrip()
        photo.notes = notes or None

    def apply_metadata_sequentially(self, metadata_list: list[dict[str, Any]]) -> int:
        """
        Apply a list of metadata sequentially to the photos in the model.
        按顺序将元数据列表应用于模型中的照片。

        Args:
            metadata_list: A list of dictionaries, where each dict is a set of EXIF tags.
                           一个字典列表，每个字典是一组 EXIF 标签。

        Returns:
            The number of photos that were updated.
            被更新的照片数量。
        """
        num_to_apply = min(len(metadata_list), len(self.photos))

        for i in range(num_to_apply):
            photo = self.photos[i]
            metadata = metadata_list[i]
            exif_to_write = self._apply_metadata_internal(photo, metadata)

            if exif_to_write:
                self.dataChangedForWrite.emit(photo.file_path, exif_to_write)

            # Notify change
            start_index = self.index(i, 0)
            end_index = self.index(i, self.columnCount() - 1)
            self.dataChanged.emit(start_index, end_index)

        logger.info(f"Applied metadata sequentially to {num_to_apply} photos.")
        return num_to_apply

    def apply_metadata_to_rows(self, row_indices: list[int], metadata: dict[str, Any]) -> int:
        """
        Apply metadata to specific rows / 将元数据应用到指定的行

        Args:
            row_indices: List of row indices to update / 要更新的行索引列表
            metadata: Metadata dictionary to apply / 要应用的元数据字典

        Returns:
            int: Number of photos updated / 已更新的照片数量
        """
        updated_count = 0
        for row in row_indices:
            if 0 <= row < len(self.photos):
                photo = self.photos[row]
                exif_to_write = self._apply_metadata_internal(photo, metadata)

                if exif_to_write:
                    self.dataChangedForWrite.emit(photo.file_path, exif_to_write)

                # Notify change
                start_index = self.index(row, 0)
                end_index = self.index(row, self.columnCount() - 1)
                self.dataChanged.emit(start_index, end_index)
                updated_count += 1

        return updated_count

    def _apply_metadata_internal(self, photo, metadata: dict[str, Any]) -> dict[str, str]:
        """只准备写入，不提前更新模型 / Build an immutable edit plan."""
        aliases = {
            "ApertureValue": "FNumber",
            "Aperture": "FNumber",
            "ShutterSpeedValue": "ExposureTime",
            "ShutterSpeed": "ExposureTime",
            "CameraMake": "Make",
            "CameraModel": "Model",
            "Lens": "LensModel",
            "Focal": "FocalLength",
            "F35mm": "FocalLengthIn35mmFormat",
            "EquivalentFocalLength": "FocalLengthIn35mmFormat",
        }
        fields = {}
        for key, value in metadata.items():
            if value is None or not str(value).strip():
                continue
            if key in {"Film", "FilmStock"}:
                fields.update(UserComment=f"Film: {value}", ImageDescription=str(value))
            else:
                fields[aliases.get(key, key)] = str(value)
        return MetadataValidator.normalize_fields(fields)

    def mark_modified(self, file_path: str, notify=True):
        """仅标记成功的文件 / Mark verified files only."""
        idx = self._rows.get(self.key(file_path))
        if idx is not None:
            photo = self.photos[idx]
            photo.is_modified = True
            self.modified_items.add(photo.file_path)
            if notify:
                self.dataChanged.emit(self.index(idx, 0), self.index(idx, len(self.COLUMNS) - 1))

    def get_modified_files(self) -> list[str]:
        """Get list of modified files / 获取修改过的文件列表"""
        return list(self.modified_items)

    def clear(self) -> None:
        """Clear all photos / 清空所有照片"""
        self.beginResetModel()
        self.photos.clear()
        self._rows.clear()
        self.exif_cache.clear()
        self.modified_items.clear()
        self.endResetModel()
