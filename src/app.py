#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DataPrism - Professional EXIF Metadata Manager
Entry point / 程序入口
"""

import sys
import traceback

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication, QMessageBox

from src import __version__
from src.core.config import init_config
from src.ui.main_window import MainWindow
from src.utils.logger import get_logger

logger = get_logger("DataPrism")


def global_exception_handler(exctype, value, tb):
    """
    Global exception handler / 全局异常处理器
    Catches all unhandled exceptions and logs them / 捕获所有未处理的异常并记录
    """
    error_msg = "".join(traceback.format_exception(exctype, value, tb))
    logger.critical(f"Unhandled exception:\n{error_msg}")

    # Show user-friendly error dialog / 显示用户友好的错误对话框
    try:
        QMessageBox.critical(
            None,
            "程序错误 / Application Error",
            f"程序遇到未处理的错误 / An unhandled error occurred:\n\n{value}\n\n"
            f"详细信息已记录到日志文件 / Details have been logged to dataprism.log",
        )
    except Exception:
        # If GUI fails, at least print to console / 如果 GUI 失败，至少打印到控制台
        print(f"CRITICAL ERROR: {error_msg}")


def main():
    config = init_config()
    # Install global exception handler / 安装全局异常处理器
    sys.excepthook = global_exception_handler

    logger.info("=" * 60)
    logger.info("DataPrism starting...")
    logger.info("=" * 60)

    try:
        # Create application / 创建应用程序
        app = QApplication(sys.argv)
        app.setApplicationName("DataPrism")
        app.setApplicationVersion(__version__)
        app.setOrganizationName("DataPrism")

        # CRITICAL: Use Fusion style to eliminate Windows-specific rendering artifacts
        # 使用 Fusion 样式以消除 Windows 特定的渲染问题（如蓝色单元格分隔线）
        from PySide6.QtWidgets import QStyleFactory

        app.setStyle(QStyleFactory.create("Fusion"))

        # Initialize Design System / 初始化设计系统
        from src.ui.style_manager import StyleManager

        StyleManager.load_theme("studio_dark")

        # Limit thread pool to prevent OOM during batch thumbnail generation
        # 限制线程池并发数，防止批量加载缩略图时内存溢出
        # 36 photos * 50MB RAM = ~1.8GB, but QImageReader might spike. Safer to serialization.
        QThreadPool.globalInstance().setMaxThreadCount(config.get("worker_threads", 2))

        # Set application metadata / 设置应用程序元数据
        window = MainWindow()
        window.show()
        if "--smoke-test" in sys.argv:
            # 仅检查引擎与窗口 / Check packaged resources without opening user files.
            import subprocess

            from src.utils.resource_mgr import get_exiftool_path

            app.processEvents()
            subprocess.run([get_exiftool_path(), "-ver"], check=True, timeout=30, capture_output=True)
            window.hide()
            window.close()
            return

        logger.info("Main window displayed successfully")
        exit_code = app.exec()

        logger.info(f"Application exiting with code {exit_code}")
        sys.exit(exit_code)

    except Exception as e:
        logger.critical(f"Failed to start application: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
