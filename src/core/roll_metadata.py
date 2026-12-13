"""Film identifiers, independent location tags and deterministic frame matching."""

import math
import re
from pathlib import Path

from src.utils.i18n import tr

ROLL = "XMP-xmpDM:TapeName"
FRAME = "XMP-aux:ImageNumber"
PLACE = "XMP-iptcCore:Location"
ALTITUDE = "GPS:GPSAltitude"
ALTITUDE_REF = "GPS:GPSAltitudeRef"
ROLL_TAGS = (ROLL, FRAME, PLACE, ALTITUDE, ALTITUDE_REF)
LENS_FIELDS = {"LensMake", "LensModel", "FocalLength", "FocalLengthIn35mmFormat"}


def frame_number(value):
    if value is None or value == "":
        return None
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,9}", text):
        raise ValueError(tr("Invalid frame number: {value}", value=value))
    return int(text)


def altitude(value, ref=None):
    if value is None or value == "":
        return None
    try:
        number = float(value)
        if isinstance(value, bool) or not math.isfinite(number):
            raise ValueError
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(tr("Invalid altitude: {value}", value=value)) from exc
    if str(ref).lower() in ("1", "below sea level"):
        number = -abs(number)
    return number


def altitude_tags(value):
    number = altitude(value)
    if number is None:
        return {ALTITUDE: "", ALTITUDE_REF: ""}
    return {
        ALTITUDE: str(abs(number)),
        ALTITUDE_REF: "Below Sea Level" if number < 0 else "Above Sea Level",
    }


def photo_number(path):
    match = re.search(r"([0-9]+)$", Path(path).stem)
    return int(match[1]) if match else None


def match_frames(photos, entries, mode, offset):
    """Return photo index -> record index. Never fill a missing frame by position."""
    frames = [entry.frame_number for entry in entries]
    numbers = [photo_number(photo.file_path) for photo in photos]
    numbered = mode == "frame" or (
        mode == "auto" and any(n is not None for n in frames) and any(n is not None for n in numbers)
    )
    lookup = {}
    for i, number in enumerate(frames):
        if number is None:
            if numbered:
                raise ValueError(tr("Missing frame number. Fill it in or choose list order."))
            continue
        if mode != "order" and number in lookup:
            raise ValueError(tr("Duplicate frame number: {number}", number=number))
        lookup[number] = i
    if not numbered:
        return {i: i + offset for i in range(len(photos)) if 0 <= i + offset < len(entries)}, False

    pairs = {}
    used = set()
    for i, number in enumerate(numbers):
        if number is None or number + offset not in lookup:
            continue
        if number in used:
            raise ValueError(tr("Duplicate filename number: {number}", number=number))
        used.add(number)
        pairs[i] = lookup[number + offset]
    return pairs, True
