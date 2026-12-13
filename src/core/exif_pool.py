"""分块执行与空闲回收 / Serialized jobs with parallel per-channel chunks."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.core.exif_process import Channel
from src.core.task_scheduler import Scheduler

logger = logging.getLogger("DataPrism.ExifPool")


class ExifPool:
    def __init__(self, idle_seconds=30):
        self.channels = [Channel()]
        self.scheduler = Scheduler()
        self.idle_seconds = idle_seconds
        self.lock = threading.Lock()
        self.timer = None

    def _retire(self):
        with self.lock:
            if self.timer is not threading.current_thread():
                return
            self.timer = None
            for channel in self.channels[1:]:
                channel.close()
            del self.channels[1:]
            logger.info("Idle timeout: keeping one ExifTool channel")

    def close(self):
        with self.lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            for channel in self.channels:
                channel.close()

    def run(self, kind, paths, items, action, progress=None):
        """每个通道独占一个分块 / No overlapping operations on a channel."""
        if not items:
            return []
        with self.lock:
            plan = self.scheduler.plan(paths, kind)
            if plan.workers > 1 and self.timer:
                self.timer.cancel()
                self.timer = None
            while len(self.channels) < plan.workers:
                self.channels.append(Channel())
            start = time.monotonic()
            try:
                if plan.workers == 1:
                    result = action(self.channels[0], items)
                    self.scheduler.observe(plan, len(items), time.monotonic() - start)
                    return [result]
                size = (len(items) + plan.workers - 1) // plan.workers
                with ThreadPoolExecutor(max_workers=plan.workers) as pool:
                    futures = [
                        pool.submit(action, self.channels[i], items[offset : offset + size])
                        for i, offset in enumerate(range(0, len(items), size))
                    ]
                    if progress:
                        for done, _ in enumerate(as_completed(futures), 1):
                            progress(10 + 85 * done // len(futures))
                    results = [f.result() for f in futures]
                self.scheduler.observe(plan, len(items), time.monotonic() - start)
                return results
            finally:
                if len(self.channels) > 1 and self.timer is None:
                    self.timer = threading.Timer(self.idle_seconds, self._retire)
                    self.timer.daemon = True
                    self.timer.start()
