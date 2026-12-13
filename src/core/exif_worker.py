"""ExifTool worker / 逐文件核对的读写任务。"""

import json
import re
import subprocess
import weakref
from uuid import uuid4

from PySide6.QtCore import QObject, Signal

from src.core.config import get_config
from src.core.exif_pool import ExifPool
from src.core.write_verifier import path_key, verify
from src.utils.argfile_util import ArgfileManager, safe_path
from src.utils.i18n import tr
from src.utils.logger import get_logger
from src.utils.resource_mgr import get_exiftool_path

logger = get_logger("DataPrism.ExifWorker")

DISPLAY_TAGS = """Make Model LensMake LensModel FNumber Aperture ExposureTime ShutterSpeed ISO
FocalLength FocalLengthIn35mmFormat SerialNumber Film ImageDescription UserComment GPSLatitude
GPSLongitude GPSLatitudeRef GPSLongitudeRef DateTimeOriginal CreateDate ModifyDate Orientation
ImageWidth ImageHeight Error""".split()


def read_lines(paths, fields=(), full=False):
    """校验读取包含全部写入字段 / Include all edited tags in the projection."""
    args = ["-json", "-charset", "filename=utf8"]
    if not full:
        args.append("-n")
        for tag in dict.fromkeys([*DISPLAY_TAGS, *fields]):
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_:]*", tag):
                raise ValueError("Invalid metadata tag")
            args.append("-" + tag)
    return args + [safe_path(p) for p in paths]


def decode(paths, stdout):
    lookup = {path_key(p): p for p in paths}
    data = {}
    entries = json.loads(stdout or b"[]")
    if not isinstance(entries, list):
        raise ValueError("Invalid ExifTool JSON response")
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("SourceFile"), str) and "Error" not in entry:
            key = lookup.get(path_key(entry["SourceFile"]))
            if key is not None:
                data[key] = entry
    return data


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
        self.pool = ExifPool()
        weakref.finalize(self, self.pool.close)

    def close(self):
        self.pool.close()

    def options(self):
        """每次取快照 / Freeze the options for one job."""
        options = get_config().get_all()
        tool = self.override or options.get("exiftool_path")
        options["tool"] = tool if tool and tool != "exiftool" else get_exiftool_path()
        return options

    def _read(self, paths, options, full=False):
        def read_chunk(channel, chunk):
            try:
                stdout, stderr = channel.run(read_lines(chunk, full=full), options)
                if b"Error:" in stderr:
                    logger.warning("%s", stderr.decode("utf8", "replace"))
                return decode(chunk, stdout)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                logger.warning("Read failed: %s", exc)
                return {}

        chunks = self.pool.run("read", paths, paths, read_chunk, None if full else self.progress.emit)
        return {key: entry for chunk in chunks for key, entry in chunk.items()}

    def read_exif(self, file_paths):
        """每次读取都返回结果 / Emit exactly one read outcome."""
        data = {}
        try:
            self.progress.emit(10)
            data = self._read(file_paths, self.options())
            missing = [p for p in file_paths if p not in data]
            if missing:
                self.error_occurred.emit(tr("Read failed ({count}): {path}", count=len(missing), path=missing[0]))
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.read_finished.emit(data)
            self.progress.emit(100)
            self.finished.emit()

    def read_exif_sync(self, file_path):
        """同步读取 / Use the same UTF-8 path handling."""
        try:
            return self._read([file_path], self.options(), full=True).get(file_path, {})
        except (OSError, ValueError, subprocess.SubprocessError):
            logger.exception("Read failed")
            return {}

    def _write(self, tasks, options):
        paths = [task["file_path"] for task in tasks]
        if len({path_key(path) for path in paths}) != len(paths):
            raise ValueError(tr("Duplicate path"))

        def write_chunk(channel, chunk):
            files = [task["file_path"] for task in chunk]
            try:
                lines = list(
                    ArgfileManager.write_lines(
                        chunk, options["overwrite_original"], options["preserve_modify_date"]
                    )
                )
                fields = [key for task in chunk for key in task["exif_data"]]
                lines.extend(read_lines(files, fields))
                stdout, stderr = channel.run(lines, options)
                return verify(chunk, stderr, decode(files, stdout))
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                # 只核实现场，绝不自动重写 / Reconcile without replaying writes.
                logger.warning("Unconfirmed write: %s", exc)
                data = {}
                try:
                    stdout, _ = channel.run(read_lines(files), options)
                    data = decode(files, stdout)
                except (OSError, ValueError, subprocess.SubprocessError):
                    logger.exception("Reconciliation failed")
                return [dict(file=p, status="unknown", message=str(exc), metadata=data.get(p)) for p in files]

        groups = self.pool.run("write", paths, tasks, write_chunk, self.progress.emit)
        return [result for group in groups for result in group]

    def write_exif(self, file_path, exif_data, options=None):
        """单写复用批写校验 / Verify single writes too."""
        try:
            outcome = self._write(
                [dict(file_path=file_path, exif_data=exif_data)], options or self.options()
            )[0]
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
                results = self._write(write_tasks, options)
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
