"""标签回读校验 / Compare native values before formatting for display."""

import math
import os
import re
from fractions import Fraction

from src.core.roll_metadata import ALTITUDE, ALTITUDE_REF, ROLL_TAGS
from src.utils.i18n import tr


def path_key(path):
    """归一化路径 / Match platform path conventions."""
    return os.path.normcase(os.path.abspath(path))


def matches(tag, expected, actual):
    """按字段语义比较 / Compare numeric tags in native units."""
    if expected == "":
        return actual in (None, "")
    if actual is None:
        return False
    if tag == ALTITUDE_REF:
        return str(actual) == ("1" if expected == "Below Sea Level" else "0")
    if tag in {
        ALTITUDE,
        "FNumber",
        "ExposureTime",
        "FocalLength",
        "FocalLengthIn35mmFormat",
        "ISO",
        "GPSLatitude",
        "GPSLongitude",
    }:
        try:
            left = float(Fraction(str(expected).removesuffix("mm").strip()))
            right = float(actual)
            if tag.startswith("GPS"):
                return math.isclose(abs(left), abs(right), abs_tol=1e-6)
            return math.isclose(left, right, rel_tol=1e-5)
        except (ValueError, TypeError, ZeroDivisionError, OverflowError):
            return False
    return str(expected).replace("\r\n", "\n") == str(actual).replace("\r\n", "\n")


def verify(tasks, stderr, data):
    messages = {}
    notes = []
    for line in stderr.decode("utf8", "replace").splitlines():
        marker = re.fullmatch(r"DP_END_(\d+)=(\d+)", line)
        if marker:
            messages[int(marker[1])] = (int(marker[2]), "\n".join(notes))
            notes.clear()
        elif line.startswith(("Error:", "Warning:")):
            notes.append(line)
    outcomes = []
    for i, task in enumerate(tasks):
        path = task["file_path"]
        code, note = messages.get(i, (None, tr("No completion marker")))
        entry = data.get(path, {})
        wrong = []
        for tag, expected in task["exif_data"].items():
            # ExifTool JSON omits the group prefix for explicitly requested tags.
            key = tag.split(":")[-1] if tag in ROLL_TAGS else tag
            if expected is not None and not matches(tag, expected, entry.get(key)):
                wrong.append(tag)
        if code is None or (not entry and code == 0):
            status = "unknown"
        elif code:
            status = "error"
        elif wrong:
            status = "partial"
            note += " " + tr("Mismatch: {tags}", tags=", ".join(wrong))
        else:
            status = "success"
        outcomes.append(dict(file=path, status=status, message=note, metadata=entry or None))
    return outcomes
