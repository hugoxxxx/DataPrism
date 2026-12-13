#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Configuration management system for DataPrism
DataPrism 配置管理系统
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from src.utils.logger import get_logger, reconfigure_logger
from src.utils.resource_mgr import get_resource_path

logger = get_logger("DataPrism.Config")


def get_app_data_path() -> Path:
    """Get the standard AppData path for the application / 获取应用程序的标准 AppData 路径"""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if not base:
            base = str(Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = str(Path.home() / ".config")

    path = Path(base) / "DataPrism"
    return path


def save_json(path: Path, data: dict):
    """原子保存 / Replace only after a complete write."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def preserve_invalid(path: Path):
    """保留错误配置 / Keep the damaged input for recovery."""
    path.rename(path.with_name(f"{path.name}.{time.time_ns()}.invalid"))


class HistoryManager:
    """
    Manager for history data (Cameras, Lenses, Film)
    历史记录管理器（相机、镜头、胶卷）
    """

    def __init__(self, storage_dir: Path):
        self.storage_dir = storage_dir
        self.history_file = storage_dir / "history.json"
        self.data = {"camera_history": {}, "lens_history": {}, "film_history": []}
        self.load()

    def load(self):
        """Load history from file or initialize from defaults / 从文件加载历史或从默认值初始化"""
        if self.history_file.exists():
            try:
                logger.info(f"Loading history from: {self.history_file}")
                with open(self.history_file, "r", encoding="utf-8") as f:
                    content = f.read()
                    if not content.strip():
                        loaded = {}
                    else:
                        loaded = json.loads(content)

                    if not isinstance(loaded, dict):
                        raise ValueError("Invalid history")
                    for key, default in self.data.items():
                        value = loaded.get(key, default)
                        if not isinstance(value, type(default)) or not all(
                            isinstance(item, str) for item in value
                        ):
                            raise ValueError(key)
                        if isinstance(value, dict) and not all(isinstance(x, str) for x in value.values()):
                            raise ValueError(key)
                        loaded[key] = value
                    self.data = loaded
            except (ValueError, OSError) as exc:
                logger.error("History load failed: %s", exc)
                try:
                    preserve_invalid(self.history_file)
                except OSError:
                    return
                self._load_from_template()
        else:
            logger.info("History file not found, initializing from template...")
            self._load_from_template()

    def _load_from_template(self):
        """Initialize data from default template and save / 从默认模板初始化数据并保存"""
        try:
            template_path = Path(get_resource_path(os.path.join("src", "resources", "default_history.json")))

            if template_path.exists():
                with open(template_path, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
                    logger.info("Initialized history from template")
            self.save()  # Create the file immediately / 立即创建文件
        except Exception as e:
            logger.warning(f"Failed to load history template: {e}")

    def save(self):
        try:
            save_json(self.history_file, self.data)
        except Exception as e:
            logger.error(f"Failed to save history: {e}")

    # ... (add methods)

    def add_camera(self, model: str, make: str):
        if model and make:
            # Ensure dicts exist if file was corrupted/empty
            if "camera_history" not in self.data:
                self.data["camera_history"] = {}
            self.data["camera_history"][model] = make
            self.save()

    def add_lens(self, model: str, make: str):
        if model and make:
            if "lens_history" not in self.data:
                self.data["lens_history"] = {}
            self.data["lens_history"][model] = make
            self.save()

    def add_film(self, film: str):
        if film:
            if "film_history" not in self.data:
                self.data["film_history"] = []
            if film not in self.data["film_history"]:
                self.data["film_history"].insert(0, film)
                self.data["film_history"] = self.data["film_history"][:50]
                self.save()

    def remove_camera(self, model: str):
        if model and "camera_history" in self.data:
            if model in self.data["camera_history"]:
                del self.data["camera_history"][model]
                self.save()

    def remove_lens(self, model: str):
        if model and "lens_history" in self.data:
            if model in self.data["lens_history"]:
                del self.data["lens_history"][model]
                self.save()

    def remove_film(self, film: str):
        if film and "film_history" in self.data:
            if film in self.data["film_history"]:
                self.data["film_history"].remove(film)
                self.save()

    def get_cameras(self) -> dict[str, str]:
        return self.data.get("camera_history", {})

    def get_lenses(self) -> dict[str, str]:
        return self.data.get("lens_history", {})

    def get_films(self) -> list[str]:
        return self.data.get("film_history", [])


class Config:
    """
    Application configuration manager / 应用配置管理器
    """

    def __init__(self, config_file: str = "config.json"):
        """
        Initialize configuration manager / 初始化配置管理器
        """
        self.local_config_path = Path(config_file)
        self.appdata_config_dir = get_app_data_path()
        self.appdata_config_path = self.appdata_config_dir / config_file

        self.storage_dir = self.appdata_config_dir
        self.config_file = self.appdata_config_path
        if self.local_config_path.is_file():
            self.storage_dir = self.local_config_path.parent
            self.config_file = self.local_config_path
        self.load()
        self.history = HistoryManager(self.storage_dir)
        self.configure_logging()

    def configure_logging(self):
        """应用日志配置 / Apply the current log settings."""
        try:
            reconfigure_logger(
                self.get_log_path(),
                level=self.get("log_level", "INFO"),
                max_size_mb=self.get("log_max_size_mb", 10),
                backup_count=self.get("log_backup_count", 5),
            )
        except (OSError, ValueError):
            logger.exception("Cannot open log file")

    @staticmethod
    def defaults():
        """读取默认值 / Load packaged defaults."""
        path = Path(get_resource_path("src/resources/default_config.json"))
        return json.loads(path.read_text(encoding="utf8"))

    def load(self):
        """校验配置 / Validate settings before replacing defaults."""
        self.config = self.defaults()
        if not self.config_file.exists():
            self.save()
            return
        try:
            data = json.loads(self.config_file.read_text(encoding="utf8"))
            if not isinstance(data, dict):
                raise ValueError("Expected an object")
            data.pop("worker_threads", None)
            for key, default in self.config.items():
                if key in data and type(data[key]) is not type(default):
                    raise ValueError(key)
            for key, limit in (
                ("exiftool_timeout", 300),
                ("max_cache_size", 10000),
                ("log_max_size_mb", 100),
            ):
                if key in data and not 1 <= data[key] <= limit:
                    raise ValueError(key)
            if not 0 <= data.get("log_backup_count", 5) <= 20:
                raise ValueError("log_backup_count")
            columns = data.get("visible_columns", [])
            if not isinstance(columns, list) or not all(isinstance(v, str) for v in columns):
                raise ValueError("visible_columns")
            self.config.update(data)
        except (ValueError, OSError) as exc:
            logger.error("Invalid settings: %s", exc)
            self.config["overwrite_original"] = False
            try:
                preserve_invalid(self.config_file)
                self.save()
            except OSError:
                logger.exception("Cannot preserve damaged config")
        self.config["portable_mode"] = self.config_file == self.local_config_path

    def save(self):
        """保存失败后保留旧文件 / Retain the previous file on failure."""
        try:
            save_json(self.config_file, self.config)
            return True
        except OSError:
            logger.exception("Cannot save config")
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value / 获取配置值

        Args:
            key: Configuration key / 配置键
            default: Default value if key not found / 键不存在时的默认值

        Returns:
            Configuration value / 配置值
        """
        return self.config.get(key, default)

    def set(self, key: str, value: Any, save_immediately: bool = True) -> None:
        """
        Set configuration value / 设置配置值

        Args:
            key: Configuration key / 配置键
            value: Configuration value / 配置值
            save_immediately: Whether to save to file immediately / 是否立即保存到文件
        """
        if key == "portable_mode" and bool(value) != self.get("portable_mode"):
            self.migrate_storage(value)
            return
        self.config[key] = value
        if save_immediately:
            self.save()

    def migrate_storage(self, portable: bool):
        """写入目标后切换 / Switch paths only after successful persistence."""
        target = self.local_config_path if portable else self.appdata_config_path
        history = target.parent / "history.json"
        settings = dict(self.config, portable_mode=portable)
        save_json(history, self.history.data)
        save_json(target, settings)
        if not portable and self.local_config_path.exists():
            self.local_config_path.replace(
                self.local_config_path.with_name(f"config.{time.time_ns()}.portable.bak")
            )
        self.config = settings
        self.config_file = target
        self.storage_dir = target.parent
        self.history.storage_dir = target.parent
        self.history.history_file = history

    def get_log_path(self) -> Path:
        """Get the absolute path for the log file / 获取日志文件的绝对路径"""
        filename = self.get("log_file_path", "dataprism.log")
        return self.storage_dir / filename

    def reset_to_defaults(self) -> None:
        """
        Reset configuration to defaults / 重置配置为默认值
        """
        logger.info("Resetting configuration to defaults")
        self.config = dict(self.defaults(), portable_mode=self.config_file == self.local_config_path)
        self.save()

    def get_all(self) -> dict[str, Any]:
        """
        Get all configuration values / 获取所有配置值

        Returns:
            Dictionary of all configuration / 所有配置的字典
        """
        return self.config.copy()


# Global configuration instance / 全局配置实例
_config_instance: Config | None = None


def get_config() -> Config:
    """
    Get global configuration instance / 获取全局配置实例

    Returns:
        Config: Global configuration instance / 全局配置实例
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance


def init_config(config_file: str = "config.json") -> Config:
    """
    Initialize global configuration / 初始化全局配置

    Args:
        config_file: Path to configuration file / 配置文件路径

    Returns:
        Config: Global configuration instance / 全局配置实例
    """
    global _config_instance
    if _config_instance is None or _config_instance.local_config_path != Path(config_file):
        _config_instance = Config(config_file)
    return _config_instance
