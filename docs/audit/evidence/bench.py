import os

if (
    os.environ.get("DP_AUDIT_WORK") != os.getcwd()
    or os.environ.get("APPDATA") != os.getcwd()
):
    raise SystemExit("Use run.py / 请通过 run.py 启动")

import cProfile
import shutil
import statistics
import tempfile
import threading
import time
import tracemalloc
from pathlib import Path

import psutil
from PIL import Image
from PySide6.QtCore import QThreadPool, QTimer
from PySide6.QtWidgets import QApplication
from src.core.photo_model import PhotoDataModel
from src.core.config import get_config
from src.ui.main_window import MainWindow

app = QApplication([])
get_config().set("confirm_on_exit", False, False)
pool = QThreadPool.globalInstance()
get_config().set("show_completion_dialog", False, False)
proc = psutil.Process()
now = time.perf_counter


def until(cond):
    t = now()
    while not cond():
        app.processEvents()
        time.sleep(0.001)
        assert now() - t < 300


with tempfile.TemporaryDirectory() as d:
    # Absolute test paths
    base = Path(d) / "base.jpg"
    img = Image.effect_noise((1600, 1066), 55).convert("RGB")
    ex = Image.Exif()
    ex[315] = "Control"
    img.save(base, quality=88, exif=ex)
    print("size", base.stat().st_size, flush=True)
    for n in (36, 100, 500):
        files = [str(Path(d) / f"{n}_{i:04}.jpg") for i in range(n)]
        for f in files:
            shutil.copyfile(base, f)
        start = now()
        win = MainWindow()
        win.show()
        app.processEvents()
        startup = now() - start

        ticks = [now()]
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(now()))
        timer.start(10)
        peak = [0, 0]
        stop = threading.Event()

        def sample():
            while not stop.wait(0.05):
                rss = proc.memory_info().rss
                try:
                    children = sum(
                        k.memory_info().rss for k in proc.children(recursive=True)
                    )
                except psutil.NoSuchProcess:
                    continue
                for i, val in enumerate(
                    [
                        rss,
                        rss + children,
                    ]
                ):
                    peak[i] = max(peak[i], val)

        monitor = threading.Thread(target=sample, daemon=True)
        monitor.start()
        c0 = proc.cpu_times()
        read = []
        written = []
        win.worker.read_finished.connect(lambda x: read.append(x))
        win.worker.write_finished.connect(lambda x: written.append(x))
        try:
            t = now()
            win.on_files_dropped(files)
            enqueue = now() - t
            win.table_view.selectRow(0)
            until(lambda: win.model.photos[0].thumbnail is not None)
            thumb = now() - t
            until(lambda: read and not win._is_refreshing)
            elapsed = now() - t
            loaded = sum(p.status == "loaded" for p in win.model.photos)
            t = now()
            win.execute_metadata_write_tasks(
                [
                    dict(file_path=f, exif_data={"Model": f"DP{i}"})
                    for i, f in enumerate(files)
                ]
            )
            until(lambda: written and not win._jobs)
            writing = now() - t
            app.processEvents()
            timer.stop()
            c1 = proc.cpu_times()
            stop.set()
            monitor.join()
            check = sum(
                (e := Image.open(f).getexif()).get(272) == f"DP{i}"
                and e.get(315) == "Control"
                for i, f in enumerate(files)
            )
            assert loaded == check == written[0]["success"] == n
            assert len(read) == 1 and all(
                p.exif_data["Model"] == f"DP{i}" for i, p in enumerate(win.model.photos)
            )
            print(
                n,
                "startup enq preview totalRead write maxGap cpu peakMB loaded claimed verified",
                *[
                    round(x, 3)
                    for x in (
                        startup,
                        enqueue,
                        thumb,
                        elapsed,
                        writing,
                        max([b - a for a, b in zip(ticks, ticks[1:])], default=0),
                        c1.user + c1.system - c0.user - c0.system,
                        *[v / 2**20 for v in peak],
                    )
                ],
                loaded,
                written[0]["success"],
                check,
                flush=True,
            )
            if n == 36:
                samples = []
                for i in range(10):
                    t = now()
                    win._submit_single(files[0], {"Model": f"Warm{i}"})
                    win._flush_edits()
                    until(lambda: win._pending_single == 0)
                    samples.append(now() - t)
                    assert win.model.photos[0].exif_data["Model"] == f"Warm{i}"
                print(
                    "Warm single median/max ms",
                    statistics.median(samples) * 1000,
                    max(samples) * 1000,
                    flush=True,
                )
        finally:
            stop.set()
            win.worker_thread.quit()
            win.worker_thread.wait()
            win.close()
            win.deleteLater()
            app.processEvents()
        if n == 500:
            m = PhotoDataModel()
            m.add_photos(files)
            pr = cProfile.Profile()
            pr.enable()
            for f in files:
                m.set_exif_data(f, read[0][f])
            pr.disable()
            pr.print_stats("cumtime")
            tracemalloc.start()
            for _ in range(3):
                m.clear()
                m.add_photos(files)
                for f in files:
                    m.set_exif_data(f, read[0][f])
                print("traced", tracemalloc.get_traced_memory())
