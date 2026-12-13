"""全自动调度 / Resource bounds and feedback for EXIF and previews."""

import logging
import os
from dataclasses import dataclass

import psutil

logger = logging.getLogger("DataPrism.Scheduler")
MIB = 1024**2


def resources():
    """按实际可用资源限制并发 / Respect affinity and available memory."""
    cpu = os.cpu_count() or 1
    try:
        cpu = min(cpu, len(psutil.Process().cpu_affinity()))
    except (AttributeError, psutil.Error, OSError):
        pass
    try:
        free = psutil.virtual_memory().available // MIB
    except (psutil.Error, OSError, NotImplementedError):
        free = 0
    return max(1, cpu), free


def max_file_mib(paths):
    largest = 0
    for path in paths:
        try:
            largest = max(largest, os.path.getsize(path))
        except OSError:
            continue  # 单文件错误由执行器报告 / Report missing files per item.
    return largest // MIB


@dataclass(frozen=True)
class Plan:
    workers: int
    cap: int
    key: tuple
    reason: str


class Scheduler:
    def __init__(self):
        self.history = {}

    def plan(self, paths, kind):
        """相近批次对比，慢速时尝试降并发 / Compare similar batches only."""
        count = len(paths)
        cpu, memory = resources()
        size = max_file_mib(paths)
        target = 1 if count <= 10 else 2 if count <= 36 else 4
        file_cap = 1 if size >= 256 else 2 if size >= 64 else 4
        memory_cap = max(1, (memory - 384) // (160 + min(512, size)))
        cap = min(cpu, target, memory_cap, file_cap)
        key = (
            kind,
            os.path.splitdrive(os.path.abspath(paths[0]))[0],
            count.bit_length(),
            size.bit_length(),
            cap,
        )
        previous, workers = self.history.get(key, (None, cap))
        reason = (
            f"{kind}: {workers} workers, files={count}, cpu={cpu}, available={memory} MiB, largest={size} MiB"
        )
        if previous is not None:
            reason += f", last={previous:.1f} files/s"
        if workers < cap:
            reason += ", throughput backoff"
        logger.info(reason)
        return Plan(workers, cap, key, reason)

    def observe(self, plan, count, seconds):
        if plan.cap == 1 or seconds <= 0:
            return
        rate = count / seconds
        previous, _ = self.history.get(plan.key, (None, plan.workers))
        workers = plan.workers
        if previous and rate < previous * 0.75:
            workers = max(1, workers - 1) if workers == plan.cap else plan.cap
        elif workers < plan.cap and previous and rate <= previous * 1.05:
            workers += 1
        if workers != plan.workers:
            logger.info(
                "Throughput %.1f -> %.1f files/s, next concurrency %d -> %d",
                previous,
                rate,
                plan.workers,
                workers,
            )
        self.history[plan.key] = rate, workers


def submit_preview(pool, worker):
    """独立限制解码内存 / Schedule previews independently of EXIF."""
    cpu, free = resources()
    large = worker.file_path.lower().endswith((".tif", ".tiff", ".dng"))
    budget = 512 if large else 128
    limit = max(1, min(cpu, 2 if large else 4, (free - 384) // budget))
    if limit != pool.maxThreadCount():
        logger.info("Preview workers=%d, available=%d MiB, decode budget=%d MiB", limit, free, budget)
        pool.setMaxThreadCount(limit)
    pool.start(worker)


def trim_cache(cache, limit, pixmap=lambda item: item, budget=128 * MIB):
    """Evict least recently used previews by count and estimated pixel bytes."""

    def weight(item):
        pix = pixmap(item)
        return pix.width() * pix.height() * pix.depth() // 8 if pix else 0

    used = sum(map(weight, cache.values()))
    evicted = []
    while cache and (len(cache) > limit or used > budget):
        item = cache.pop(next(iter(cache)))
        used -= weight(item)
        evicted.append(item)
    return evicted
