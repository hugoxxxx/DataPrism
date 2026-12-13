import os
import sys


def get_resource_path(relative_path: str) -> str:
    """
    Get absolute path to resource, works for dev and for PyInstaller.
    获取资源的绝对路径，兼容开发环境和 PyInstaller 环境。
    """
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    return os.path.join(base_path, relative_path)

def get_exiftool_path() -> str:
    """
    Get the path to the bundled or local ExifTool executable.
    获取捆绑或本地的 ExifTool 可执行文件路径。
    """
    # 1. Try internal bin directory (Bundled or local dev)
    # 优先尝试内置 bin 目录（打包后或本地开发环境）
    internal_bin = get_resource_path(os.path.join('src', 'resources', 'bin', 'exiftool.exe'))
    if sys.platform == "win32" and os.path.isfile(internal_bin):
        return internal_bin

    # 2. Fallback to system PATH
    # 备选方案：系统环境变量中的 exiftool
    if sys.platform == "darwin":
        for path in ("/opt/homebrew/bin/exiftool", "/usr/local/bin/exiftool"):
            if os.access(path, os.X_OK):
                return path
    return "exiftool"
