"""坐标解析与校验 / Checked coordinates for display and ExifTool."""

import math
import re


def coordinate(value, hint, axis):
    """统一解析十进制和度分秒 / Parse signed decimal or DMS."""
    text = str(value).strip().upper()
    match = re.fullmatch(
        r'([+-]?\d+(?:\.\d+)?)\s*(?:(?:DEG|°|\s)\s*(\d+)[\s′\x27]+(\d+(?:\.\d+)?)["″]?)?'
        r"\s*([NSEW])?\s*(?:NORTH|SOUTH|EAST|WEST)?",
        text,
    )
    if not match:
        raise ValueError(text)
    degrees, minutes, seconds, suffix = match.groups()
    number = float(degrees)
    minutes, seconds = int(minutes or 0), float(seconds or 0)
    size = abs(number) + minutes / 60 + seconds / 3600
    if minutes >= 60 or seconds >= 60 or not math.isfinite(size) or size > (90 if axis == "NS" else 180):
        raise ValueError(text)
    direction = suffix or str(hint or "").upper()[:1] or axis[0]
    if direction not in axis:
        raise ValueError(direction)
    if degrees.startswith("-"):
        if suffix == axis[0]:
            raise ValueError(text)
        direction = axis[1]
    return size, direction


def display(size, direction):
    """保留小数秒 / Carry rounded seconds into minutes."""
    minutes, ticks = divmod(round(size * 360000), 6000)
    degrees, minutes = divmod(minutes, 60)
    return f"{degrees}°{minutes:02d}'{ticks / 100:.2f}\"{direction}"


def format_gps_pair(lat, lat_ref, lon, lon_ref, strict=True):
    """格式化坐标 / Format a valid coordinate pair."""
    try:
        return display(*coordinate(lat, lat_ref, "NS")) + ", " + display(*coordinate(lon, lon_ref, "EW"))
    except ValueError:
        return None


def parse_location_string(text):
    """读取位置文本 / Normalize a location string."""
    parts = (text or "").split(",")
    return format_gps_pair(parts[0], None, parts[1], None) if len(parts) == 2 else None


def parse_gps_to_exif(text):
    """生成四个 GPS 字段 / Produce unsigned values and hemisphere tags."""
    try:
        lat, lon = (text or "").split(",")
        y, ns = coordinate(lat, None, "NS")
        x, ew = coordinate(lon, None, "EW")
        return (str(y), ns, str(x), ew)
    except ValueError:
        return None
