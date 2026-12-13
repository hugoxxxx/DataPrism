"""合成样本验证 / Exercise ExifTool on disposable copies only."""
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    script = Path(__file__).parent / "docs/audit/evidence/run.py"
    sys.exit(subprocess.call([sys.executable, str(script)]))
