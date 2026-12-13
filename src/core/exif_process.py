"""ExifTool 常驻通道 / A single serialized stay-open session."""

import logging
import queue
import subprocess
import threading
import time
from itertools import count

import psutil

from src.utils.argfile_util import ArgfileManager

logger = logging.getLogger("DataPrism.ExifProcess")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
REQUESTS = count(1)


def _drain(stream, destination):
    """独立排空两条管道 / Always consume stdout and stderr concurrently."""
    try:
        for line in iter(stream.readline, b""):
            destination.put(line)
    except (OSError, ValueError):
        logger.debug("ExifTool pipe closed", exc_info=True)
    finally:
        destination.put(None)


def _send(stream, payload, errors):
    """写入阻塞也受请求超时限制 / A blocked stdin must not block the deadline."""
    try:
        stream.write(payload)
        stream.flush()
    except (OSError, ValueError):
        errors.put(None)


def _collect(lines, marker, deadline):
    result = bytearray()
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("ExifTool deadline exceeded")
        try:
            line = lines.get(timeout=remaining)
        except queue.Empty as exc:
            raise TimeoutError("ExifTool response timed out") from exc
        if line is None:
            raise BrokenPipeError("ExifTool closed the pipe")
        if line.rstrip(b"\r\n") == marker:
            return bytes(result)
        result.extend(line)


class Session:
    def __init__(self, tool):
        self.process = subprocess.Popen(
            [tool, "-stay_open", "True", "-@", "-"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=NO_WINDOW,
        )
        self.out, self.err = queue.Queue(), queue.Queue()
        self.readers = []
        for stream, target in ((self.process.stdout, self.out), (self.process.stderr, self.err)):
            thread = threading.Thread(target=_drain, args=(stream, target), daemon=True)
            thread.start()
            self.readers.append(thread)

    def request(self, lines, timeout):
        """按编号接收两条流的结束标记 / Frame both streams with the same unique ID."""
        serial = next(REQUESTS)
        end = f"DP_DONE_{serial}"
        payload = "\n".join([*lines, "-echo4", end, f"-execute{serial}", ""]).encode("utf8")
        deadline = time.monotonic() + timeout
        sender = threading.Thread(target=_send, args=(self.process.stdin, payload, self.out), daemon=True)
        sender.start()
        stdout = _collect(self.out, f"{{ready{serial}}}".encode(), deadline)
        stderr = _collect(self.err, end.encode(), deadline)
        return stdout, stderr

    def close(self, force=False):
        """关闭启动器和 Perl 子进程 / Reap the wrapper and any interpreter children."""
        proc = self.process
        if not force and proc.poll() is None and proc.stdin is not None:
            try:
                proc.stdin.write(b"-stay_open\nFalse\n")
                proc.stdin.flush()
                proc.wait(timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                pass
        _reap(proc)
        for reader in self.readers:
            reader.join(timeout=1)
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            try:
                if pipe is not None:
                    pipe.close()
            except OSError:
                pass


def _reap(proc):
    if proc.poll() is None:
        try:
            for child in psutil.Process(proc.pid).children(recursive=True):
                try:
                    child.kill()
                except psutil.NoSuchProcess:
                    pass
        except psutil.Error as exc:
            logger.warning("Failed to inspect process tree: %s", exc)
        proc.kill()
    proc.wait()


def disk_request(tool, lines, timeout):
    """兼容模式 / Execute the same command sequence via a disk argfile."""
    path = ArgfileManager._create(lines)
    try:
        with subprocess.Popen(
            [tool, "-@", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW
        ) as proc:
            try:
                return proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                _reap(proc)
                proc.communicate()
                raise
    finally:
        ArgfileManager.cleanup(path)


class Channel:
    """每通道一次处理一个请求 / One in-flight request per channel."""

    def __init__(self):
        self.session = None
        self.tool = None
        self.disk_only = False

    def close(self, force=False):
        if self.session is not None:
            session, self.session = self.session, None
            session.close(force)

    def run(self, lines, options):
        tool, timeout = options["tool"], options["exiftool_timeout"]
        if tool != self.tool:
            self.close()
            self.tool, self.disk_only = tool, False
        if self.session and self.session.process.poll() is not None:
            self.close()
        if not self.session and not self.disk_only:
            try:
                self.session = Session(tool)
                # 只在无副作用探测失败时回退 / Probe before submitting any write.
                self.session.request(["-ver"], min(timeout, 5))
            except OSError as exc:
                self.close(force=True)
                self.disk_only = True
                logger.warning("Using disk argfiles for %s: %s", tool, exc)
        if self.disk_only:
            return disk_request(tool, lines, timeout)
        assert self.session is not None
        try:
            return self.session.request(lines, timeout)
        except OSError:
            # 已提交的写入禁止重放 / Never replay an ambiguously completed write.
            self.close(force=True)
            raise
