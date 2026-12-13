"""安装入口 / Package the app and its runtime resources."""

import re
from pathlib import Path

from setuptools import find_packages, setup

match = re.search(r'__version__ = "([^"]+)"', Path("src/__init__.py").read_text(encoding="utf8"))
if not match:
    raise ValueError("Missing version")
version = match[1]
resources = [p.relative_to("src").as_posix() for p in Path("src/resources").rglob("*") if p.is_file()]

setup(
    name="DataPrism",
    version=version,
    description="ExifTool metadata editor for film photography",
    packages=find_packages(include=["src", "src.*"]),
    package_data={"src": resources},
    python_requires=">=3.10",
    install_requires=["openpyxl>=3.1.5", "psutil>=5.9", "PySide6>=6.10.0", "piexif>=1.1.3", "Pillow>=11.0.0"],
    extras_require={"dev": ["pytest>=8", "pytest-cov>=4.1", "pytest-qt", "hypothesis"]},
    entry_points={"console_scripts": ["dataprism=src.app:main"]},
)
