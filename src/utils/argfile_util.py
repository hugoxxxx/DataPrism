"""UTF-8 ExifTool argument files / 每行仅一个参数。"""

import html
import os
import re
import tempfile
from pathlib import Path


def validate_tag(tag):
    """Permit ExifTool group names including namespaced XMP tags."""
    if not re.fullmatch(r"(?:[A-Za-z][A-Za-z0-9_-]*:)*[A-Za-z][A-Za-z0-9_]*", tag):
        raise ValueError("Invalid metadata tag")


def safe_path(path):
    """拒绝行分隔符 / Never allow a path to introduce an argument."""
    path = os.path.abspath(path)
    if any(c in path for c in "\r\n\0"):
        raise ValueError("Invalid path")
    return path


class ArgfileManager:
    @staticmethod
    def _create(lines):
        """失败则清理 / Remove incomplete argument files."""
        fd, path = tempfile.mkstemp(suffix=".args", prefix="dp_")
        try:
            with os.fdopen(fd, "w", encoding="utf8", newline="\n") as stream:
                for line in lines:
                    stream.write(line + "\n")
            return path
        except BaseException:
            ArgfileManager.cleanup(path)
            raise

    @staticmethod
    def create_read_args(file_paths):
        """规范化读取路径 / Use absolute UTF-8 paths."""
        return ArgfileManager._create(safe_path(p) for p in file_paths)

    @staticmethod
    def write_lines(write_tasks, overwrite=True, preserve_date=True):
        """逐文件状态与多行值 / Frame each response and escape multiline values."""

        for index, task in enumerate(write_tasks):
            yield "-q"
            if overwrite:
                yield "-overwrite_original"
            if preserve_date:
                yield "-P"
            yield "-charset"
            yield "filename=utf8"
            yield "-E"
            for tag, value in task["exif_data"].items():
                validate_tag(tag)
                if value is None:
                    continue
                text = html.escape(str(value), quote=False)
                text = text.replace("\r", "&#13;").replace("\n", "&#10;")
                yield f"-{tag}={text}"
            yield "-echo4"
            yield "DP_END_" + str(index) + "=$" + "{status}"
            yield safe_path(task["file_path"])
            yield "-execute"

    @staticmethod
    def create_write_args(write_tasks, overwrite=True, preserve_date=True):
        return ArgfileManager._create(ArgfileManager.write_lines(write_tasks, overwrite, preserve_date))

    @staticmethod
    def cleanup(path):
        """删除临时参数 / Remove argument files."""
        if path:
            Path(path).unlink(missing_ok=True)
