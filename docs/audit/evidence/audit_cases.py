import os

if (
    os.environ.get("DP_AUDIT_WORK") != os.getcwd()
    or os.environ.get("APPDATA") != os.getcwd()
):
    raise SystemExit("Use run.py / 请通过 run.py 启动")

"""Behavioral checks on synthetic files only. 仅检查合成文件。"""

import json
import subprocess
import tempfile
import time
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from PIL import Image
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QMessageBox
from src.core import task_scheduler as scheduling
from src.core.config import Config, get_config
from src.core.csv_converter import CSVConverter
from src.core.csv_parser import CSVParser
from src.core.exif_process import Channel, Session
from src.core.exif_worker import ExifToolWorker
from src.core.metadata_parser import MetadataEntry, MetadataParser
from src.core.photo_model import PhotoDataModel
from src.ui.main_window import MainWindow
from src.ui.metadata_editor_dialog import MetadataEditorDialog as Editor
from src.utils import gps_utils as gps
from src.utils.validators import MetadataValidator as V


@pytest.fixture
def photo(tmp_path):
    def create(name="a.jpg"):
        f = tmp_path / name
        ex = Image.Exif()
        ex[315] = "Original"
        Image.new("RGB", (64, 64), "blue").save(f, exif=ex)
        return str(f)

    return create


def model(*paths):
    m = PhotoDataModel()
    m.add_photos(list(paths))
    return m


def batch(*pairs):
    w = ExifToolWorker()
    w.batch_write_exif([dict(file_path=f, exif_data=data) for f, data in pairs])
    return w.last_result


def tag(f, key):
    with Image.open(f) as im:
        return im.getexif().get(key)


def test_mixed(photo):
    f = photo()
    r = batch((f, {"Model": "Good"}), (f + ".missing", {"Model": "Bad"}))
    assert tag(f, 272) == "Good"
    assert r["success"] == 1, r


def test_partial_read(photo):
    f = photo()
    w = ExifToolWorker()
    got = []
    w.read_finished.connect(got.append)
    w.read_exif([f, f + ".missing"])
    assert f in got[0]


def test_film(photo):
    f = photo()
    w = ExifToolWorker()
    w.write_exif(f, {"UserComment": "Caption", "ImageDescription": "Title"})
    assert w.read_exif_sync(f)["UserComment"] == "Caption"
    m = model(f)
    changes = m._apply_metadata_internal(m.photos[0], {"Film": "Gold"})
    batch((f, changes))
    result = w.read_exif_sync(f)
    assert (
        result.get("UserComment"),
        result.get("ImageDescription"),
        Path(f + "_original").exists(),
    ) == ("Film: Gold", "Gold", False)


def test_legacy_film_display(qtbot, photo):
    from PySide6.QtCore import Qt

    f = photo()
    film = "KODAK Gold 200"
    tags = {"ImageDescription": film, "UserComment": "Film: " + film}
    assert batch((f, tags))["success"] == 1
    original = Path(f).read_bytes()
    w = MainWindow()
    qtbot.addWidget(w)
    m = w.model
    m.add_photos([f])
    m.set_exif_data(f, ExifToolWorker().read_exif_sync(f))
    w._update_layout_factors()
    w.table_view.selectRow(0)
    w._refresh_inspector()
    notes = m.index(0, m.COLUMNS.index("Notes"))
    assert m.data(m.index(0, 10)) == w.info_film.text() == film
    assert m.data(notes) == w.extra_details["Notes"][1].text() == "--"
    assert m.data(notes, Qt.ItemDataRole.EditRole) == ""
    assert not m.setData(notes, "") and not w._drafts
    assert m.photos[0].exif_data["UserComment"] == tags["UserComment"]
    assert Path(f).read_bytes() == original


def test_legacy_comment_only_edit(photo):
    f = photo()
    m = model(f)
    m.set_exif_data(f, {"UserComment": "Film: Gold | Location: 外滩 | 晴天 | 逆光"})
    assert m.data(m.index(0, 17)) == "晴天 | 逆光"
    changes = []
    m.dataChangedForWrite.connect(lambda path, fields: changes.append(fields))
    assert m.setData(m.index(0, 17), "黄昏")
    assert batch((f, changes[0]))["success"] == 1
    m.set_exif_data(f, ExifToolWorker().read_exif_sync(f))
    assert [m.data(m.index(0, i)) for i in (10, 11, 17)] == ["Gold", "外滩", "黄昏"]
    for note in ("Film: different", "Kodak | 留念", "Film: Gold\n第二行", "日落"):
        m.set_exif_data(f, {"ImageDescription": "Gold", "UserComment": note})
        assert m.data(m.index(0, 17)) == note
    m.set_exif_data(f, {})
    assert m.data(m.index(0, 17)) == "--"


def test_multiline(photo):
    f = photo()
    batch((f, {"UserComment": "First\nSecond"}))
    assert ExifToolWorker().read_exif_sync(f).get("UserComment") == "First\nSecond"


def test_warning(photo):
    f = photo()
    r = batch((f, {"Model": "OK", "ISO": "invalid"}))
    assert tag(f, 272) == "OK"
    assert r["failed"] or ExifToolWorker().read_exif_sync(f).get("ISO")


@pytest.mark.parametrize(
    "name", ["中文 测试.jpg", "📷.jpg", "a.tif", "a.png", "x" * 210 + ".jpg"]
)
def test_roundtrip(photo, name):
    f = photo(name)
    with Image.open(f) as im:
        pixels = im.tobytes()
    stamp = os.stat(f).st_mtime
    for _ in range(2):
        assert batch((f, {"Model": "OK"}))["success"] == 1
    with Image.open(f) as im:
        assert im.tobytes() == pixels
    assert abs(os.stat(f).st_mtime - stamp) < 1
    assert ExifToolWorker().read_exif_sync(f)["Model"] == "OK"


def test_backup(photo, monkeypatch):
    f = photo()
    orig = Path(f).read_bytes()
    monkeypatch.setitem(get_config().config, "overwrite_original", False)
    for name in ["one", "two"]:
        batch((f, {"Model": name}))
        assert Path(f + "_original").read_bytes() == orig
        assert tag(f, 272) == name


def test_duplicate():
    m = model("x", "x")
    m.set_exif_data("x", {"ISO": 400})
    assert all(p.status == "loaded" for p in m.photos)


def test_pending():
    m = model("x")
    m.setData(m.index(0, 1), "Camera")


def test_invalid():
    m = model("x")
    m.set_exif_data("x", {})
    sent = []
    m.dataChangedForWrite.connect(lambda *x: sent.append(x))
    m.setData(m.index(0, 6), "1/0")
    assert not sent, sent


def test_stale():
    m = model("x")
    m.set_exif_data("x", {"ISO": 400})
    m.set_exif_data("x", {})
    assert not m.photos[0].iso


def test_date():
    with pytest.raises(ValueError):
        V.validate_datetime("2026-02-31 12:00:00")


def test_reset():
    get_config().reset_to_defaults()


def test_wrong_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("config.json").write_text("[]")
    Config()


def test_migration(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APPDATA", str(tmp_path / "app"))
    c = Config()
    c.set("portable_mode", True, False)
    c.set("portable_mode", False, False)
    assert Config().config_file == c.config_file


def test_signed():
    assert gps.parse_gps_to_exif("-31.2,-120.5")[1::2] == ("S", "W")


def test_bounds():
    assert gps.parse_gps_to_exif("91,181") is None


@given(st.integers(1, 180))
def test_zero(lon):
    assert gps.format_gps_pair(0, "N", lon, "E")


def test_json(tmp_path):
    f = tmp_path / "data.json"
    f.write_text(json.dumps([{"ExposureTime": 0.8, "FocalLength": 27.5}]))
    e = MetadataParser().parse_file(str(f))[0]
    assert (e.shutter_speed, e.focal_length) == ("0.8", "27.5mm")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "a,b\n1,2,3",
        "a,b\n1",
        "a,b\n1,2",
        "a\tb\n1\t2",
        "a;b\n1;2",
        "\ufeffa,b\n1,2",
    ],
)
def test_rows(text, tmp_path):
    f = tmp_path / "data.csv"
    f.write_text(text, encoding="utf8")
    h, rows = CSVParser(str(f)).parse()
    if text:
        assert h == ["a", "b"]
        CSVConverter.convert_rows(rows, {"fields": {"b": "ISO"}}, model("x").photos)


def test_count():
    r = CSVConverter.convert_rows(
        [{"a": "1"}, {"a": "2"}], {"fields": {"a": "ISO"}}, model("x").photos
    )
    assert len(r) == 2


@pytest.mark.parametrize("header", ["ExposureTime", "LensModel", "FNumber"])
def test_header(header):
    assert Editor._smart_match_header(None, header) == header


def test_cancel(photo, qtbot, monkeypatch):
    m = model(photo(), photo("b.jpg"))
    dialog = Editor(m.photos, [MetadataEntry(iso="100"), MetadataEntry(iso="200")])
    qtbot.addWidget(dialog)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    dialog.remove_photo(0)
    dialog.reject()
    QThreadPool.globalInstance().waitForDone()
    assert m.rowCount() == 2


def test_summary(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    w.model.add_photos(["x", "y"])
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    monkeypatch.setattr(w, "queue_exif_read", lambda *a, **kw: None)
    w._on_batch_write_complete({"batch_write": True, "success": 0, "failed": 1})
    assert not w.model.get_modified_files()


def test_timeout(qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)

    def timeout(*a, **kw):
        raise subprocess.TimeoutExpired("exiftool", 30)

    monkeypatch.setattr(Channel, "run", timeout)
    try:
        with qtbot.waitSignal(w.worker.finished, timeout=3000):
            w.queue_exif_read(["x"], True)
        qtbot.wait(40)
        assert not w._is_refreshing and w.progress_dialog is None
    finally:
        w._stop_worker()


def submit(qtbot, monkeypatch, paths, rows):
    dialog = Editor(model(*paths).photos, [], list(rows[0]), rows)
    qtbot.addWidget(dialog)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    out = []
    dialog.requests_write.connect(out.extend)
    dialog.on_write_metadata()
    QThreadPool.globalInstance().waitForDone()
    w = ExifToolWorker()
    w.batch_write_exif(out)
    return out


def test_csv_disk(photo, qtbot, monkeypatch):
    f = photo()
    out = submit(qtbot, monkeypatch, [f], [{"Model": "Body", "LensModel": "Optic"}])
    assert tag(f, 272) == "Body", out


def test_csv_gps(photo, qtbot, monkeypatch):
    f = photo()
    out = submit(
        qtbot, monkeypatch, [f], [{"Latitude": "-31.2", "Longitude": "-120.5"}]
    )
    e = ExifToolWorker().read_exif_sync(f)
    assert (e.get("GPSLatitudeRef"), e.get("GPSLongitudeRef")) == ("South", "West"), out


def test_runtime_config(photo, monkeypatch):
    from src.core.config import init_config

    c = init_config()
    before = get_config().get("overwrite_original")
    monkeypatch.setitem(c.config, "overwrite_original", False)
    f = photo()
    batch((f, {"Model": "OK"}))
    assert Path(f + "_original").exists(), (before, c is get_config())


def test_missing_tool(photo):
    w = ExifToolWorker(photo() + ".exe")
    done = []
    w.finished.connect(lambda: done.append(True))
    w.read_exif(["x"])
    assert done


def test_corrupted(tmp_path):
    f = tmp_path / "bad.jpg"
    f.write_bytes(b"broken")
    result = batch((str(f), {"Model": "OK"}))
    assert result["failed"] == 1 and f.read_bytes() == b"broken"


def test_locked(photo):
    import ctypes
    from ctypes import wintypes as wt

    f = photo()
    lib = ctypes.WinDLL("kernel32", use_last_error=True)
    lib.CreateFileW.restype = wt.HANDLE
    lib.CloseHandle.argtypes = [wt.HANDLE]
    h = lib.CreateFileW(f, 0x80000000, 0, None, 3, 0, None)
    assert h != wt.HANDLE(-1).value
    try:
        r = batch((f, {"Model": "OK"}))
    finally:
        lib.CloseHandle(h)
    assert r["failed"] == 1 and tag(f, 272) is None


def test_readonly(photo):
    import stat

    f = photo()
    os.chmod(f, stat.S_IREAD)
    try:
        r = batch((f, {"Model": "OK"}))
    finally:
        os.chmod(f, stat.S_IWRITE)
    assert r["failed"] == 1 and tag(f, 272) is None


@pytest.mark.parametrize("code", [28, 12])
def test_resources(photo, monkeypatch, code):
    f = photo()
    orig = Path(f).read_bytes()

    def fail(*a, **kw):
        raise OSError(code, os.strerror(code))

    monkeypatch.setattr(Session, "__init__", fail)
    monkeypatch.setattr(tempfile, "mkstemp", fail)
    assert batch((f, {"Model": "OK"}))["failed"] == 1 and Path(f).read_bytes() == orig


def test_overlap(qtbot, photo, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    messages = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: messages.append(a[-1]))
    monkeypatch.setattr(w, "queue_exif_read", lambda *a, **kw: None)
    try:
        for f in [photo(), photo("b.jpg")]:
            w.execute_metadata_write_tasks(
                [{"file_path": f, "exif_data": {"Model": "OK"}}]
            )
        qtbot.waitUntil(lambda: tag(f, 272) == "OK", timeout=10000)
        qtbot.waitUntil(lambda: len(messages) == 2, timeout=5000)
        assert len(messages) == 2, messages
    finally:
        w.worker_thread.quit()
        w.worker_thread.wait()


def test_shutdown(qtbot, monkeypatch):
    import threading

    busy = threading.Event()

    def delayed(*a, **kw):
        busy.set()
        time.sleep(2.3)
        return b"[]", b""

    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(Channel, "run", delayed)
    w.queue_exif_read(["file"])
    assert busy.wait(3)
    w._stop_worker()
    running = w.worker_thread.isRunning()
    w.worker_thread.wait()
    assert not running


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_offset(photo, qtbot, monkeypatch, offset):
    ps = [photo(), photo("b.jpg")]
    dialog = Editor(
        model(*ps).photos, [MetadataEntry(iso="100"), MetadataEntry(iso="200")]
    )
    qtbot.addWidget(dialog)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    out = []
    dialog.requests_write.connect(out.extend)
    dialog.offset_spin.setValue(offset)
    dialog.on_write_metadata()
    QThreadPool.globalInstance().waitForDone()
    assert [(t["file_path"], t["exif_data"]["ISO"]) for t in out] == [
        (f, str(100 * (i + offset + 1)))
        for i, f in enumerate(ps)
        if 0 <= i + offset < 2
    ]


def test_history():
    from src.core.command_history import CommandHistory, ModifyMetadataCommand

    m = model("x")
    h = CommandHistory()
    h.execute(ModifyMetadataCommand("x", {"ISO": 100}, {"ISO": 200}, m))
    assert h.undo() and m.photos[0].iso == "100"
    assert h.redo() and m.photos[0].iso == "200"


def test_gbk(tmp_path):
    f = tmp_path / "test.txt"
    f.write_text("型号,ISO\n胶片,400", encoding="gbk")
    assert CSVParser(str(f)).parse()[1][0]["ISO"] == "400"


def test_dialog_backup(photo, qtbot):
    from src.core.config import init_config
    from src.ui.settings_dialog import SettingsDialog

    c = init_config()
    settings = SettingsDialog()
    qtbot.addWidget(settings)
    settings.overwrite_original_check.setChecked(False)
    settings.save_settings()
    assert not c.get("overwrite_original")
    f = photo()
    batch((f, {"Model": "body"}))
    assert tag(f, 272) == "body"
    assert Path(f + "_original").exists()


def test_emoji_batch(photo):
    f = photo("📷.jpg")
    r = batch((f, {"Model": "OK"}))
    assert tag(f, 272) == "OK", r
    got = []
    w = ExifToolWorker()
    w.read_finished.connect(got.append)
    w.read_exif([f])
    assert got[0][f]["Model"] == "OK"


def test_date_display():
    m = model("x")
    m.set_exif_data("x", {"DateTimeOriginal": "2020:01:01 00:00:00"})
    i = m.index(0, 12)
    m.setData(i, "2026-01-01 00:00:00")
    assert m.data(i).startswith("2026")


def test_config_corruption(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    f = Path("config.json")
    f.write_text('{"overwrite_original":false,')
    c = Config()
    assert not c.get("overwrite_original", True)


def test_tz():
    e = MetadataParser()._parse_entry({"timestamp": "2026-12-01T12:00:00Z"})
    assert e.timestamp is not None


def test_reverse(qtbot, photo):
    f = photo()
    m = model(f, photo("b.jpg"))
    d = Editor(m.photos, [MetadataEntry(iso="100"), MetadataEntry(iso="200")])
    qtbot.addWidget(d)
    d.reverse_photo_order()
    d.reject()
    QThreadPool.globalInstance().waitForDone()
    assert m.photos[0].file_path == f


def test_delayed_preview(qtbot, photo):
    m = model(photo(), photo("b.jpg"))
    d = Editor(m.photos, [MetadataEntry(iso="100"), MetadataEntry(iso="200")])
    qtbot.addWidget(d)
    d.load_photo(1)
    QThreadPool.globalInstance().waitForDone()
    qtbot.wait(80)
    assert not d.preview_label.pixmap().isNull()
    d._on_thumbnail_error_handler(m.photos[0].file_path, "old")
    assert not d.preview_label.pixmap().isNull()


def test_sequence():
    m = model("02.jpg", "01.jpg")
    assert [p.file_name for p in m.photos] == ["01.jpg", "02.jpg"]


def test_all_fields(photo):
    """多字段联合写入 / Round-trip a realistic edit plan."""
    f = photo("中文 测试.jpg")
    entry = MetadataEntry(
        iso="400",
        aperture="f/2.8",
        shutter_speed="1/125",
        focal_length="27.5mm",
        focal_length_35mm="50",
        shot_date="2026-01-01",
        camera_model="M & F",
        lens_model="Lens",
        location="-31.2,-120.5",
        notes="first\nSecond",
        film_stock="Gold",
    )
    fields = Editor._build_exif_dict(None, entry)
    result = batch((f, fields))
    assert result["success"] == 1, result
    assert tag(f, 272) == "M & F"
    assert tag(f, 270) == "Gold"


def test_duplicate_target(qtbot, photo):
    """重复映射必须明示 / Duplicate mappings cannot be committed."""
    f = photo()
    headers = ["Model", "Camera"]
    d = Editor(model(f).photos, [], headers, [{"Model": "A", "Camera": "B"}])
    qtbot.addWidget(d)
    assert d.mapping_error
    d.mappings["Camera"]["field"].setCurrentIndex(0)
    assert not d.mapping_error
    QThreadPool.globalInstance().waitForDone()


def test_reorder_now(qtbot, photo):
    """立即同步 / Drag order is available synchronously."""
    paths = [photo(), photo("b.jpg")]
    d = Editor(
        model(*paths).photos, [MetadataEntry(iso="100"), MetadataEntry(iso="200")]
    )
    qtbot.addWidget(d)
    from PySide6.QtCore import QModelIndex

    assert d.photo_list.model().moveRow(QModelIndex(), 0, QModelIndex(), 2)
    assert [item.file_path for item in d.photos] == paths[::-1]
    QThreadPool.globalInstance().waitForDone()


def test_json_url(tmp_path):
    f = tmp_path / "input.json"
    f.write_text(
        '[{"notes":"https://example.com/abc",}, // comment\n]', encoding="utf8"
    )
    assert MetadataParser().parse_file(str(f))[0].notes == "https://example.com/abc"


def test_path_index(tmp_path):
    a = str(tmp_path / "a" / "same.jpg")
    b = str(tmp_path / "b" / "same.jpg")
    m = model(a, b, a)
    assert m.rowCount() == 2
    m.removeRow(0)
    m.set_exif_data(b, {"ISO": 200})
    assert m.photos[0].iso == "200"


def test_single_backup(photo, monkeypatch):
    monkeypatch.setitem(get_config().config, "overwrite_original", False)
    f = photo()
    before = Path(f).read_bytes()
    w = ExifToolWorker()
    results = []
    w.write_finished.connect(results.append)
    w.write_exif(f, {"Model": "Verified"})
    assert results[0]["status"] == "success"
    assert tag(f, 272) == "Verified"
    assert Path(f + "_original").read_bytes() == before


def test_real_quick_write(qtbot, photo, monkeypatch):
    """只改选中项 / Update only verified selected rows."""
    w = MainWindow()
    qtbot.addWidget(w)
    paths = [photo(), photo("b.jpg")]
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    try:
        w.on_files_dropped(paths)
        qtbot.waitUntil(lambda: not w._is_refreshing, timeout=10000)
        w.table_view.selectRow(1)
        w.quick_camera_model.setEditText("Studio")
        w.on_quick_apply_selected()
        qtbot.waitUntil(lambda: not w._jobs and not w._is_refreshing, timeout=15000)
        assert w.model.get_modified_files() == [paths[1]]
        assert tag(paths[0], 272) is None
        assert tag(paths[1], 272) == "Studio"
    finally:
        w._stop_worker()
        QThreadPool.globalInstance().waitForDone()


def test_old_concurrency_setting(tmp_path):
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(dict(worker_threads=99, overwrite_original=False)))
    config = Config(str(path))
    assert "worker_threads" not in config.get_all()
    assert config.get("overwrite_original") is False
    assert path.exists()


def test_scheduler_limits_and_feedback(monkeypatch):
    monkeypatch.setattr(scheduling, "resources", lambda: (8, 4096))
    monkeypatch.setattr(scheduling, "max_file_mib", lambda paths: 1)
    scheduler = scheduling.Scheduler()
    plan = lambda n: scheduler.plan(["test.jpg"] * n, "write")
    assert [plan(n).workers for n in (1, 36, 100, 500)] == [1, 2, 4, 4]
    scheduler.observe(plan(100), 100, 1)
    scheduler.observe(plan(100), 100, 2)
    assert plan(100).workers == 3
    assert plan(36).workers == 2
    monkeypatch.setattr(scheduling, "resources", lambda: (8, 400))
    assert plan(500).workers == 1
    monkeypatch.setattr(scheduling, "resources", lambda: (8, 4096))
    monkeypatch.setattr(scheduling, "max_file_mib", lambda paths: 80)
    assert plan(500).workers == 2
    monkeypatch.setattr(scheduling, "max_file_mib", lambda paths: 256)
    assert plan(500).workers == 1


def test_reuse_restart_idle(photo, monkeypatch, qtbot):
    monkeypatch.setattr(scheduling, "resources", lambda: (8, 4096))
    files = [photo(f"{i}.jpg") for i in range(11)]
    w = ExifToolWorker()
    w.pool.idle_seconds = 0.1
    try:
        w.read_exif(files)
        primary, secondary = w.pool.channels
        assert primary.session and secondary.session
        first = primary.session
        qtbot.waitUntil(lambda: len(w.pool.channels) == 1, timeout=5000)
        assert secondary.session is None
        assert w.read_exif_sync(files[0])["Artist"] == "Original"
        assert primary.session is first
        first.close()
        assert w.read_exif_sync(files[0])["Artist"] == "Original"
        assert primary.session is not first
    finally:
        w.close()


def test_fallback_on_probe_failure(photo, monkeypatch):
    def fail(*args):
        raise BrokenPipeError("probe failed")

    monkeypatch.setattr(Session, "request", fail)
    f = photo()
    result = batch((f, {"Model": "Disk"}))
    assert result["success"] == 1 and tag(f, 272) == "Disk"


def test_lost_write_response(photo, monkeypatch):
    original = Session.request
    writes = []

    def lose(self, lines, timeout):
        response = original(self, lines, timeout)
        if "-execute" in lines:
            writes.append(lines)
            raise TimeoutError("lost response")
        return response

    monkeypatch.setattr(Session, "request", lose)
    f = photo()
    item = batch((f, {"Model": "Once"}))["results"][0]
    assert item["status"] == "unknown" and len(writes) == 1
    assert item["metadata"]["Model"] == tag(f, 272) == "Once"


@pytest.mark.parametrize("trigger", ["timer", "save", "close", "refresh"])
def test_coalesced_edits(photo, qtbot, trigger):
    w = MainWindow()
    qtbot.addWidget(w)
    f = photo()
    w.model.add_photos([f])
    w.model.set_exif_data(f, {})
    sent = []
    w.start_single_write.connect(lambda p, fields, opts: sent.append(fields))
    for col, value in [(2, "old"), (1, "brand"), (2, "new")]:
        idx = w.model.index(0, col)
        assert w.model.setData(idx, value)
        assert w.model.data(idx) == value
    assert not sent and w.model.photos[0].status == "pending_save"
    if trigger == "save":
        w._save_now()
    elif trigger == "close":
        w.close()
    elif trigger == "refresh":
        w.queue_exif_read([f])
    if trigger != "timer":
        assert len(sent) == 1
    qtbot.waitUntil(
        lambda: bool(sent) and not (w._pending_single or w._read_queue), timeout=10000
    )
    assert sent == [{"Make": "brand", "Model": "new"}]
    assert tag(f, 272) == "new" and tag(f, 271) == "brand"
    assert w.model.photos[0].status == ("loaded" if trigger == "refresh" else "saved")
    w._stop_worker()


def test_ranges_and_pending_overlay(qtbot):
    m = model("a", "b", "c", "d")
    spans = []
    m.dataChanged.connect(lambda a, b: spans.append((a.row(), b.row())))
    m.apply_updates((p, {"ExposureTime": 0.008}, None) for p in ("d", "a", "b"))
    assert spans == [(0, 1), (3, 3)] and m.photos[0].shutter_speed == "1/125"
    photo = m.photos[0]
    photo.edits[2] = "new"
    photo.pending = True
    photo.saving = 1
    m.apply_updates([("a", {"Model": "old"}, "success")])
    assert m.data(m.index(0, 2)) == "new" and photo.status == "pending_save"


def test_cache_byte_cap(qtbot):
    from PySide6.QtGui import QPixmap

    cache = {p: QPixmap(64, 64) for p in "ab"}
    scheduling.trim_cache(cache, 100, budget=64 * 64 * cache["a"].depth() // 8)
    assert list(cache) == ["b"]


def test_inline_batch_order(photo, qtbot, monkeypatch):
    w = MainWindow()
    qtbot.addWidget(w)
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    f = photo()
    w.model.add_photos([f])
    w.model.set_exif_data(f, {})
    try:
        w.model.setData(w.model.index(0, 2), "earlier")
        w.execute_metadata_write_tasks([dict(file_path=f, exif_data={"Model": "batch"})])
        assert w._pending_single and not w._drafts
        w.model.setData(w.model.index(0, 2), "latest")
        w._flush_edits()
        qtbot.waitUntil(lambda: not (w._pending_single or w._jobs), timeout=10000)
        assert w.model.photos[0].status == "saved"
        assert tag(f, 272) == w.model.data(w.model.index(0, 2)) == "latest"
        assert not w._read_queue
    finally:
        w._stop_worker()


def test_readded_file_ignores_stale_result(qtbot):
    w = MainWindow()
    qtbot.addWidget(w)
    w.model.add_photos(["a.jpg"])
    w._read_queue.append([("a.jpg", w.model.photos[0])])
    w.model.removeRow(0)
    w.model.add_photos(["a.jpg"])
    w.on_exif_read_results({"a.jpg": {"Model": "stale"}})
    assert w.model.photos[0].exif_data is None


def test_translation_catalog():
    import ast
    import re
    from string import Formatter
    from src.utils import i18n

    root = Path(i18n.__file__).resolve().parents[1]
    catalog = i18n.TranslationManager().translations
    for key, item in catalog.items():
        assert set(item) == {"zh", "en"} and all(item.values()), key
        placeholders = [
            sorted(name for _, name, _, _ in Formatter().parse(text) if name is not None)
            for text in (key, item["zh"], item["en"])
        ]
        assert placeholders[0] == placeholders[1] == placeholders[2], key
        if key != "中":
            assert not re.search("[一-龥]", item["en"]), key

    required = set(PhotoDataModel.COLUMNS)
    for file in root.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf8"))):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", "")
            if name in ("tr", "create_form_row") or getattr(node.func, "attr", "") == "add_log":
                for arg in node.args[:3 if name == "create_form_row" else 1]:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value:
                        required.add(arg.value)
    assert not required.difference(catalog)


def test_language_switch_and_activity(qtbot, monkeypatch):
    from src.ui.qt_language import sync_qt_language
    from src.ui.settings_dialog import SettingsDialog
    from src.utils.i18n import get_current_language, set_language, tr

    before = get_current_language()
    config = get_config()
    monkeypatch.setitem(config.config, "language", "zh_CN")
    monkeypatch.setattr(config, "save", lambda: True)
    set_language("zh")
    w = MainWindow()
    qtbot.addWidget(w)
    try:
        w.add_log("Settings updated")
        for language in ["zh", "en", "zh"]:
            if language != get_current_language():
                w.toggle_language()
            assert config.get("language").startswith(language)
            zh = language == "zh"
            assert w.template_btn.text() == ("获取导入模板" if zh else "Get Import Template")
            assert w.json_import_btn.text() in w.template_btn.toolTip()
            label = "模板" if zh else "Template"
            assert [a.text() for a in w.template_btn.menu().actions()] == [
                f"Excel {label} (.xlsx)", f"JSON {label} (.json)"
            ]
            assert w.log_console.toPlainText().endswith(tr("Settings updated"))
            assert w.info_focal_native.text() == "-"
            assert w.empty_title.text() == tr("Add photos to begin")
            assert not w.quick_apply_selected_btn.isEnabled()
            box = QMessageBox(w)
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            assert ("是" if language == "zh" else "Yes") in box.button(QMessageBox.Yes).text()
            settings = SettingsDialog(w)
            assert settings.log_level_combo.currentData() == config.get("log_level", "INFO")
            assert settings.portable_mode_check.text() == tr("Portable Mode")
            with pytest.raises(ValueError) as err:
                V.validate_datetime("2026-02-31")
            assert ("日期" if language == "zh" else "datetime") in str(err.value)
        w._toggle_activity()
        assert w.log_console.isHidden()
        w.add_log("error", details=True)
        assert not w.log_console.isHidden()
    finally:
        set_language(before)
        sync_qt_language()


def test_empty_area_adds_photos(qtbot, monkeypatch, photo):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtWidgets import QFileDialog, QLabel

    w = MainWindow()
    qtbot.addWidget(w, before_close_func=lambda window: window.hide())
    w.show()
    area = w.placeholder
    assert area.isVisible() and area.accessibleName() == w.browse_btn.text()
    calls = []
    files = []

    def choose(*args):
        calls.append(args)
        return files, ""

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", choose)
    monkeypatch.setattr(w, "queue_exif_read", lambda paths: None)
    points = [QPoint(6, 6)] + [label.geometry().center() for label in area.findChildren(QLabel)]
    for point in points:
        assert w.childAt(area.mapTo(w, point)) is area
        qtbot.mouseClick(area, Qt.MouseButton.LeftButton, pos=point)
    assert len(calls) == 4 and w.model.rowCount() == 0
    qtbot.mouseClick(area, Qt.MouseButton.RightButton)
    assert len(calls) == 4
    files.append(photo())
    qtbot.mouseClick(area, Qt.MouseButton.LeftButton)
    assert len(calls) == 5 and w.model.rowCount() == 1
    assert area.isHidden() and w.table_view.isVisible()


@pytest.mark.parametrize("ext", ["json", "xlsx"])
def test_template_export_import_and_write(ext, qtbot, photo, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QFileDialog

    w = MainWindow()
    qtbot.addWidget(w)
    template = tmp_path / f"胶卷.{ext}"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(template), ""))
    next(a for a in w.template_btn.menu().actions() if ext in a.text()).trigger()
    assert template.exists()
    items = MetadataParser().parse_file(str(template))
    assert len(items) == 2
    assert items[0].camera_make == "Nikon" and items[1].iso == "400"
    assert items[1].lens_model == "Nikkor 35mm f/2"
    assert items[0].shot_date == "2026-10-01 09:30:00"
    files = [photo(), photo("b.jpg")]
    w.model.add_photos(files)
    captured = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(template), ""))
    monkeypatch.setattr(Editor, "exec", lambda self: captured.extend(self.metadata_entries))
    w.import_metadata()
    assert len(captured) == 2 and not w._jobs
    fields = [Editor._build_exif_dict(None, e) for e in captured]
    assert fields[0]["UserComment"] == "清晨，阴天" and "GPSLatitude" in fields[0]
    assert "UserComment" not in fields[1] and "GPSLatitude" not in fields[1]
    assert batch(*zip(files, fields))["success"] == 2
    assert tag(files[0], 272) == "FM2" and tag(files[1], 270) == "Kodak Portra 400"


def test_template_null_and_zero(tmp_path):
    f = tmp_path / "roll.json"
    data = {"dataprism_version": 1, "defaults": {"ISO": 400, "Notes": "test"},
            "frames": [{"ISO": 200, "Notes": None, "GPSLatitude": 0, "GPSLongitude": -10}, {}]}
    f.write_text(json.dumps(data))
    a, b = MetadataParser().parse_file(str(f))
    assert a.iso == "200" and a.notes is None and b.notes == "test" and b.iso == "400"
    assert Editor._build_exif_dict(None, a)["GPSLongitudeRef"] == "W"


@pytest.mark.parametrize("row", [{"IS0": 400}, {"ISO": False}, {"GPSLatitude": 10},
                                 {"DateTimeOriginal": "2026-02-30"}, {"FNumber": []}, 1])
def test_bad_template_rows(tmp_path, row):
    f = tmp_path / "roll.json"
    f.write_text(json.dumps({"dataprism_version": 1, "frames": [{"ISO": 100}, row]}))
    parser = MetadataParser()
    with pytest.raises(ValueError, match=r"frames\[1\]"):
        parser.parse_file(str(f))
    assert not parser.get_entries()


@pytest.mark.parametrize("ext", ["jsonl", "ndjson"])
def test_json_lines(tmp_path, ext):
    f = tmp_path / ("test." + ext)
    parser = MetadataParser()
    f.write_text('{"camera_make":"Nikon","ISO":100}\n\n{"Film":"Gold"}', encoding="utf-8-sig")
    a, b = parser.parse_file(str(f))
    assert a.camera_make == "Nikon" and b.film_stock == "Gold"
    f.write_text('{"Model":"A"}\n\n{"Model":"B","Model":"C"}')
    with pytest.raises(ValueError, match="3"):
        parser.parse_file(str(f))
    assert not parser.get_entries()


def test_tsv_and_single_json(tmp_path):
    f = tmp_path / "table.tsv"
    f.write_text("Model\tISO\tNotes\nFM2\t400\t1,2,3\n", encoding="utf8")
    row = MetadataParser().parse_file(str(f))[0]
    assert row.notes == "1,2,3" and row.camera_model == "FM2"
    assert Editor._smart_match_header(None, "镜头型号") == "LensModel"
    f = tmp_path / "photo.json"
    f.write_text('{"camera_make":"Nikon","lens_make":"Zeiss","Model":"FM2"}')
    row = MetadataParser().parse_file(str(f))[0]
    assert row.camera_make == "Nikon" and row.lens_make == "Zeiss" and not row.lens_model


def test_roll_roundtrip_and_independent_fields(photo):
    from src.core.roll_metadata import FRAME, PLACE, ROLL
    from src.utils.argfile_util import validate_tag

    f = photo("roll_00.jpg")
    entry = MetadataEntry(roll_name="上海卷", frame_number=0, film_stock="Gold", notes="街景",
                          location="外滩", gps="0, -120.5", gps_altitude=-8.5)
    fields = Editor._build_exif_dict(None, entry)
    assert fields[FRAME] == "0" and fields[ROLL] == "上海卷"
    assert batch((f, fields))["success"] == 1
    result = batch((f, {PLACE: "浦东"}))
    assert result["success"] == 1
    data = result["results"][0]["metadata"]
    assert (data["TapeName"], data["ImageNumber"], data["Location"]) == ("上海卷", 0, "浦东")
    assert (data["ImageDescription"], data["UserComment"]) == ("Gold", "街景")
    assert data["GPSAltitudeRef"] == 1 and data["GPSLatitude"] == 0
    m = model(f)
    m.set_exif_data(f, data)
    assert m.photos[0].gps_altitude == -8.5 and "W" in m.photos[0].gps
    assert m.data(m.index(0, 14)) == "0"
    assert m.setData(m.index(0, 11), "上海")
    assert m.photos[0].film_stock == "Gold" and m.photos[0].location == "上海"
    assert m.setData(m.index(0, 16), "0") and m.photos[0].gps_altitude == 0
    for tag_name in ["-execute", "XMP:Tag\n-execute", "XMP:Tag=value", "XMP:bad-tag"]:
        with pytest.raises(ValueError):
            validate_tag(tag_name)


def test_frame_matching_and_preview(photo, qtbot, monkeypatch):
    from src.core.roll_metadata import FRAME

    files = [photo(f"R001_{i:02}.jpg") for i in (0, 1, 3)]
    rows = [MetadataEntry(frame_number=i, camera_model=f"Body{i}") for i in (3, 2, 1, 0)]
    dialog = Editor(model(*files).photos, rows)
    qtbot.addWidget(dialog)
    assert dialog.pairs == {0: 3, 1: 2, 2: 0}
    dialog.load_photo(2)
    assert dialog.edit_frame.text() == "3" and dialog.edit_model.text() == "Body3"
    dialog.load_metadata(1)
    assert dialog.current_index == -1
    dialog.reverse_photo_order()
    assert dialog.pairs == {0: 0, 1: 2, 2: 3}
    dialog.offset_spin.setValue(1)
    assert dialog.pairs == {1: 1, 2: 2}
    dialog.offset_spin.setValue(0)
    dialog.match_mode.setCurrentIndex(dialog.match_mode.findData("order"))
    assert dialog.pairs == {0: 0, 1: 1, 2: 2}
    dialog.match_mode.setCurrentIndex(dialog.match_mode.findData("frame"))
    out = []
    dialog.requests_write.connect(out.extend)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    dialog.on_write_metadata()
    assert [(t["file_path"], t["exif_data"][FRAME]) for t in out] == [
        (files[2], "3"), (files[1], "1"), (files[0], "0")]
    QThreadPool.globalInstance().waitForDone()


def test_frame_ambiguity():
    from src.core.roll_metadata import match_frames

    photos = model("A01.jpg", "B01.jpg").photos
    with pytest.raises(ValueError):
        match_frames(photos, [MetadataEntry(frame_number=1)], "auto", 0)
    for number in (1, None):
        with pytest.raises(ValueError):
            match_frames(photos, [MetadataEntry(frame_number=1), MetadataEntry(frame_number=number)], "frame", 0)
    assert match_frames(photos, [MetadataEntry(frame_number=5)], "auto", 0)[0] == {}


@pytest.mark.parametrize("bad", [{"frame_number": 0}, {"frame_number": -1}, {"frame_number": 1.2},
                                 {"lens_id": "absent"}, {"GPSAltitude": "nan"}])
def test_roll_validation(tmp_path, bad):
    f = tmp_path / "test.json"
    f.write_text(json.dumps({"dataprism_version": 1, "frames": [{"frame_number": 0}, bad]}))
    with pytest.raises(ValueError, match=r"frames\[1\]"):
        MetadataParser().parse_file(str(f))


def test_lens_lookup_and_override(tmp_path):
    f = tmp_path / "test.json"
    f.write_text(json.dumps({"dataprism_version": 1,
        "defaults": {"LensMake": "Old", "LensModel": "Old lens", "FocalLength": 50},
        "lenses": {"wide": {"LensModel": "Zoom", "FocalLength": 24}},
        "frames": [{"lens_id": "wide", "FocalLength": 28}, {"LensModel": "Prime"}]}))
    a, b = MetadataParser().parse_file(str(f))
    assert a.lens_make is None and a.lens_model == "Zoom" and a.focal_length == "28mm"
    assert b.lens_model == "Prime" and b.focal_length == "50mm"


def test_roll_examples_agree():
    from src.utils.resource_mgr import get_resource_path

    root = Path(get_resource_path("src/resources/DataPrism-template.json")).parents[2]
    template = json.loads((root / "src/resources/DataPrism-template.json").read_bytes())
    assert "lenses" not in template
    assert all("lens_id" not in frame and frame["LensModel"] for frame in template["frames"])
    examples = root / "docs/import-examples"
    headers, rows = CSVParser(str(examples / "frames.tsv")).parse()
    mapping = {key: Editor._smart_match_header(None, key) for key in headers}
    table = CSVConverter.convert_rows(rows, {"fields": mapping, "gps_refs": {}}, [])
    parser = MetadataParser()
    expected = parser.parse_file(str(root / "src/resources/DataPrism-template.json"))
    lines = parser.parse_file(str(examples / "frames.jsonl"))
    def fields(entries):
        return [Editor._build_exif_dict(None, entry) for entry in entries]
    direct = parser.parse_file(str(examples / "frames.tsv"))
    excel = parser.parse_file(str(root / "src/resources/DataPrism-template.xlsx"))
    assert fields(excel) == fields(expected) == fields(table) == fields(lines) == fields(direct)
