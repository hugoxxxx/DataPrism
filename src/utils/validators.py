#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Input validators for metadata fields
元数据字段的输入验证器
"""

import re

from src.utils.i18n import tr


class MetadataValidator:
    """
    Validator for metadata input fields / 元数据输入字段验证器
    Ensures data integrity before writing to EXIF / 确保写入 EXIF 前的数据完整性
    """
    
    @staticmethod
    def validate_aperture(value: str) -> str:
        """
        Validate aperture value / 验证光圈值
        
        Args:
            value: Aperture string (e.g., "f/4", "4", "F4") / 光圈字符串
        
        Returns:
            str: Normalized aperture value / 标准化的光圈值
        
        Raises:
            ValueError: If value is invalid / 如果值无效
        """
        if not value or not str(value).strip():
            raise ValueError(tr("Aperture value cannot be empty"))
        
        # Remove common prefixes / 移除常见前缀
        cleaned = str(value).strip().upper().replace('F/', '').replace('F', '').strip()
        
        try:
            f_num = float(cleaned)
            if not 0.5 <= f_num <= 64:
                raise ValueError(tr("Aperture must be between 0.5 and 64: {value}", value=value))
            return str(f_num)
        except ValueError:
            raise ValueError(tr("Invalid aperture value: {value}", value=value))
    
    @staticmethod
    def validate_shutter_speed(value: str) -> str:
        """
        Validate shutter speed / 验证快门速度
        
        Args:
            value: Shutter speed (e.g., "1/125", "2s", "1/125s") / 快门速度
        
        Returns:
            str: Normalized shutter speed / 标准化的快门速度
        
        Raises:
            ValueError: If value is invalid / 如果值无效
        """
        if not value or not str(value).strip():
            raise ValueError(tr("Shutter speed cannot be empty"))
        
        cleaned = str(value).strip().rstrip('s').rstrip('S').strip()
        
        # Support formats: "1/125", "2", "0.5" / 支持格式
        pattern = r'^(\d+/\d+|\d+\.?\d*)$'
        if not re.match(pattern, cleaned):
            raise ValueError(tr("Invalid shutter speed format: {value}", value=value))
        
        # Validate fraction / 验证分数
        if '/' in cleaned:
            parts = cleaned.split('/')
            numerator = int(parts[0])
            denominator = int(parts[1])
            if denominator == 0:
                raise ValueError(tr("Shutter speed denominator cannot be 0"))
            if numerator < 1 or denominator < 1:
                raise ValueError(tr("Invalid shutter speed: {value}", value=value))
        
        if "/" not in cleaned and float(cleaned) <= 0:
            raise ValueError(tr("Invalid shutter speed: {value}", value=value))
        return cleaned
    
    @staticmethod
    def validate_iso(value: str) -> int:
        """
        Validate ISO value / 验证 ISO 值
        
        Args:
            value: ISO value / ISO 值
        
        Returns:
            int: Validated ISO value / 验证后的 ISO 值
        
        Raises:
            ValueError: If value is invalid / 如果值无效
        """
        if not value or not str(value).strip():
            raise ValueError(tr("ISO value cannot be empty"))
        
        try:
            iso = int(str(value).strip())
            if iso < 1 or iso > 409600:
                raise ValueError(tr("ISO must be between 1 and 409600: {value}", value=value))
            return iso
        except ValueError as e:
            if "invalid literal" in str(e):
                raise ValueError(tr("Invalid ISO value: {value}", value=value))
            raise
    
    @staticmethod
    def validate_focal_length(value: str) -> str:
        """
        Validate focal length / 验证焦距
        
        Args:
            value: Focal length (e.g., "80mm", "80") / 焦距
        
        Returns:
            str: Normalized focal length / 标准化的焦距
        
        Raises:
            ValueError: If value is invalid / 如果值无效
        """
        if not value or not str(value).strip():
            raise ValueError(tr("Focal length cannot be empty"))
        
        # Remove 'mm' suffix / 移除 'mm' 后缀
        cleaned = str(value).strip().lower().replace('mm', '').strip()
        
        try:
            focal = float(cleaned)
            if not 1 <= focal <= 2000:
                raise ValueError(tr("Focal length must be between 1 and 2000 mm: {value}", value=value))
            return f"{str(focal).removesuffix('.0')} mm"  # Format as "80 mm" for both internal and display / 为内部存储和显示格式化为 "80 mm"
        except ValueError:
            raise ValueError(tr("Invalid focal length: {value}", value=value))
    
    @staticmethod
    def validate_datetime(value: str) -> str:
        """
        Validate datetime format / 验证日期时间格式
        
        Args:
            value: DateTime string (EXIF format: "YYYY:MM:DD HH:MM:SS") / 日期时间字符串
        
        Returns:
            str: Validated datetime string / 验证后的日期时间字符串
        
        Raises:
            ValueError: If value is invalid / 如果值无效
        """
        # Standardize delimiters for validation
        raw_val = str(value).strip()
        norm = raw_val.replace('-', ':').replace('/', ':')
        
        # Support both full datetime and date-only
        if re.match(r'^\d{4}:\d{2}:\d{2}$', norm):
            norm += " 00:00:00"
            
        pattern = r'^\d{4}:\d{2}:\d{2} \d{2}:\d{2}:\d{2}$'
        if not re.match(pattern, norm):
            raise ValueError(tr("Invalid datetime format: {value}", value=value))
        
        from datetime import datetime
        try:
            date = datetime.strptime(norm, "%Y:%m:%d %H:%M:%S")
        except ValueError as exc:
            raise ValueError(tr("Invalid datetime format: {value}", value=value)) from exc
        if not 1900 <= date.year <= 2100:
            raise ValueError(tr("Invalid datetime format: {value}", value=value))
        return norm

    @staticmethod
    def validate_camera_model(value: str) -> str:
        """
        Validate camera model name / 验证相机型号名称
        
        Args:
            value: Camera model / 相机型号
        
        Returns:
            str: Validated camera model / 验证后的相机型号
        
        Raises:
            ValueError: If value is invalid / 如果值无效
        """
        if not value or not str(value).strip():
            raise ValueError(tr("Camera model cannot be empty"))
        
        cleaned = str(value).strip()
        
        # Check for reasonable length / 检查合理长度
        if len(cleaned) > 100:
            raise ValueError(tr("Camera model too long (max 100 chars)"))
        
        # Check for invalid characters (standard OS filename restricted characters minus / and | for gear names)
        # 检查无效字符（标准的系统文件名限制字符，移除 / 和 | 以支持器材型号）
        if re.search(r'[<>:"\\?*]', cleaned):
            raise ValueError(tr("Camera model contains invalid characters"))
        
        return cleaned
    
    @staticmethod
    def validate_lens_model(value: str) -> str:
        """
        Validate lens model name / 验证镜头型号名称
        
        Args:
            value: Lens model / 镜头型号
        
        Returns:
            str: Validated lens model / 验证后的镜头型号
        
        Raises:
            ValueError: If value is invalid / 如果值无效
        """
        if not value or not str(value).strip():
            raise ValueError(tr("Lens model cannot be empty"))
        
        cleaned = str(value).strip()
        
        # Check for reasonable length / 检查合理长度
        if len(cleaned) > 150:
            raise ValueError(tr("Lens model too long (max 150 chars)"))
        
        # Check for invalid characters (standard OS filename restricted characters minus / and | for gear names)
        # 检查无效字符（标准的系统文件名限制字符，移除 / 和 | 以支持器材型号）
        if re.search(r'[<>:"\\?*]', cleaned):
            raise ValueError(tr("Lens model contains invalid characters"))
        
        return cleaned

    @classmethod
    def normalize_fields(cls, values):
        """统一写入格式 / Validate all supported numeric and date fields."""
        rules = {
            "FNumber": cls.validate_aperture,
            "ExposureTime": cls.validate_shutter_speed,
            "ISO": cls.validate_iso,
            "FocalLength": cls.validate_focal_length,
            "FocalLengthIn35mmFormat": cls.validate_focal_length,
            "DateTimeOriginal": cls.validate_datetime,
            "Model": cls.validate_camera_model,
            "LensModel": cls.validate_lens_model,
        }
        result = {}
        for tag, value in values.items():
            if tag in rules and value != "":
                value = rules[tag](str(value))
            result[tag] = str(value)
        return result
