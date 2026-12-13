"""Run Windows probes in a disposable directory. 在临时目录运行 Windows 审核。"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    """Keep local settings and logs separate. 隔离配置和日志。"""
    if os.name != "nt":
        raise SystemExit("Windows only / 仅限 Windows")
    root = Path(__file__).resolve().parents[3]
    bench = "--bench" in sys.argv
    name = "bench.py" if bench else "audit_cases.py"
    args = (
        [name]
        if bench
        else [
            "-m",
            "pytest",
            name,
            "--tb=short",
            "-q",
            "--cov=" + str(root / "src"),
            "--cov-report=term",
            "-o",
            "cache_dir=.pytest_cache",
        ]
    )
    with tempfile.TemporaryDirectory() as work:
        env = dict(
            os.environ,
            APPDATA=work,
            QT_QPA_PLATFORM="offscreen",
            PYTHONUTF8="1",
            DP_AUDIT_WORK=work,
            TEMP=work,
            TMP=work,
            PYTHONPATH=os.pathsep.join([str(root), os.environ.get("PYTHONPATH", "")]),
        )
        shutil.copyfile(Path(__file__).with_name(name), Path(work) / name)
        return subprocess.call([sys.executable, *args], cwd=work, env=env)


if __name__ == "__main__":
    sys.exit(main())
