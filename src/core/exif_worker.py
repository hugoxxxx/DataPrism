"""ExifTool worker / 逐文件核对的读写任务。"""

import json
import math
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from uuid import uuid4

from PySide6.QtCore import QObject, Signal

from src.core.config import get_config
from src.utils.argfile_util import ArgfileManager
from src.utils.logger import get_logger
from src.utils.resource_mgr import get_exiftool_path

logger = get_logger("DataPrism.ExifWorker")
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def path_key(path):
    """归一化路径 / Match platform path conventions."""
    return os.path.normcase(os.path.abspath(path))


def matches(tag, expected, actual):
    """按字段语义比较 / Compare numeric tags in native units."""
    if expected == "":
        return actual in (None, "")
    if actual is None:
        return False
    if tag in {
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


class ExifToolWorker(QObject):
    progress = Signal(int)
    read_finished = Signal(dict)
    write_finished = Signal(dict)
    error_occurred = Signal(str)
    finished = Signal()
    log_message = Signal(str)

    def __init__(self, exiftool_path=None):
        super().__init__()
        self.override = exiftool_path
        self.last_result = None

    def options(self):
        """每次取快照 / Freeze the options for one job."""
        options = get_config().get_all()
        tool = self.override or options.get("exiftool_path")
        options["tool"] = tool if tool and tool != "exiftool" else get_exiftool_path()
        return options

    @staticmethod
    def _run(options, args, path):
        """清理参数文件 / Always remove the temporary file."""
        try:
            return subprocess.run(
                [options["tool"], *args, "-@", path],
                capture_output=True,
                timeout=options["exiftool_timeout"],
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
        finally:
            ArgfileManager.cleanup(path)

    def _read(self, paths, options, numeric=False):
        """保留局部结果 / Retain valid entries even if some paths failed."""
        if not paths:
            return {}
        lookup = {path_key(p): p for p in paths}
        args = ["-json", "-charset", "filename=utf8"]
        if numeric:
            args.append("-n")
        result = self._run(options, args, ArgfileManager.create_read_args(paths))
        entries = json.loads(result.stdout or b"[]")
        data = {}
        for entry in entries:
            if isinstance(entry, dict) and entry.get("SourceFile") and "Error" not in entry:
                key = lookup.get(path_key(entry["SourceFile"]))
                if key:
                    data[key] = entry
        if result.returncode:
            logger.warning("Read: %s", result.stderr.decode("utf8", "replace"))
        return data

    def read_exif(self, file_paths):
        """每次读取都返回结果 / Emit exactly one read outcome."""
        data = {}
        try:
            self.progress.emit(10)
            data = self._read(file_paths, self.options())
            missing = [p for p in file_paths if p not in data]
            if missing:
                self.error_occurred.emit(f"读取失败 / Read failed ({len(missing)}): {missing[0]}")
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.read_finished.emit(data)
            self.progress.emit(100)
            self.finished.emit()

    def read_exif_sync(self, file_path):
        """同步读取 / Use the same UTF-8 path handling."""
        try:
            return self._read([file_path], self.options()).get(file_path, {})
        except (OSError, ValueError, subprocess.SubprocessError):
            logger.exception("Read failed")
            return {}

    def _chunk(self, tasks, options):
        """每张照片独立判定 / Verify each file after its write."""
        paths = [t["file_path"] for t in tasks]
        try:
            args = ArgfileManager.create_write_args(
                tasks, options["overwrite_original"], options["preserve_modify_date"]
            )
            result = self._run(options, [], args)
            messages = {}
            notes = []
            for line in result.stderr.decode("utf8", "replace").splitlines():
                marker = re.fullmatch(r"DP_END_(\d+)=(\d+)", line)
                if marker:
                    messages[int(marker[1])] = (int(marker[2]), "\n".join(notes))
                    notes.clear()
                elif line.startswith(("Error:", "Warning:")):
                    notes.append(line)
            data = self._read(paths, options, numeric=True)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            return [dict(file=p, status="unknown", message=str(exc)) for p in paths]
        outcomes = []
        for i, task in enumerate(tasks):
            path = paths[i]
            code, note = messages.get(i, (None, "未确认 / No completion marker"))
            entry = data.get(path, {})
            wrong = [
                k for k, v in task["exif_data"].items() if v is not None and not matches(k, v, entry.get(k))
            ]
            if code is None or (not entry and code == 0):
                status = "unknown"
            elif code:
                status = "error"
            elif wrong:
                status = "partial"
                note += " 未验证 / Mismatch: " + ", ".join(wrong)
            else:
                status = "success"
            outcomes.append(dict(file=path, status=status, message=note))
        return outcomes

    def write_exif(self, file_path, exif_data):
        """单写复用批写校验 / Verify single writes too."""
        try:
            outcome = self._chunk([dict(file_path=file_path, exif_data=exif_data)], self.options())[0]
        except Exception as exc:
            logger.exception("Single write failed")
            outcome = dict(file=file_path, status="unknown", message=str(exc))
        self.write_finished.emit(outcome)
        self.finished.emit()

    def batch_write_exif(self, write_tasks):
        """按批次区分完成事件 / Keep separate outcomes for queued jobs."""
        options = (write_tasks[0].get("options") if write_tasks else None) or self.options()
        total = len(write_tasks)
        results = []
        try:
            if total:
                self.progress.emit(5)
                workers = min(os.cpu_count() or 1, options["worker_threads"]) if total >= 10 else 1
                if len({path_key(t["file_path"]) for t in write_tasks}) != total:
                    raise ValueError("重复文件 / Duplicate path")
                size = math.ceil(total / workers)
                chunks = [write_tasks[i : i + size] for i in range(0, total, size)]
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [pool.submit(self._chunk, chunk, options) for chunk in chunks]
                    for future in futures:
                        results.extend(future.result())
                        self.progress.emit(int(95 * len(results) / total))
        except Exception as exc:
            logger.exception("Batch aborted")
            results.extend(
                dict(file=t.get("file_path"), status="unknown", message=str(exc))
                for t in write_tasks[len(results) :]
            )
        finally:
            success = sum(r["status"] == "success" for r in results)
            self.last_result = dict(
                batch_write=True,
                results=results,
                total=total,
                success=success,
                failed=total - success,
                job_id=(write_tasks[0].get("job_id") if total else None) or uuid4().hex,
            )
            self.write_finished.emit(self.last_result)
            self.progress.emit(100)
            self.finished.emit()
