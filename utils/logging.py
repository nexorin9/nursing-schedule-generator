"""日志配置模块 - 为护理排班生成器提供统一的日志记录功能."""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


# 默认日志格式
DEFAULT_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# 日志级别名称映射（中文）
LOG_LEVEL_NAMES = {
    "DEBUG": "调试",
    "INFO": "信息",
    "WARNING": "警告",
    "ERROR": "错误",
    "CRITICAL": "严重",
}


class ColoredFormatter(logging.Formatter):
    """彩色日志格式化器 - 在终端输出中使用不同颜色区分日志级别."""

    # ANSI 转义序列
    COLORS = {
        "DEBUG": "\033[36m",     # 青色
        "INFO": "\033[32m",      # 绿色
        "WARNING": "\033[33m",   # 黄色
        "ERROR": "\033[31m",     # 红色
        "CRITICAL": "\033[35m",   # 紫色
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录."""
        # 添加颜色
        color = self.COLORS.get(record.levelname, self.RESET)
        record.levelname = f"{color}{record.levelname}{self.RESET}"
        return super().format(record)


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    log_dir: Optional[str] = None,
    use_colors: bool = True,
) -> logging.Logger:
    """配置日志系统.

    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: 日志文件名（可选），如果提供则同时输出到文件
        log_dir: 日志目录（可选），默认为 logs/
        use_colors: 是否在终端输出中使用彩色格式

    Returns:
        logging.Logger: 配置好的根日志记录器
    """
    # 创建日志目录
    if log_dir is None:
        log_dir = Path("logs")
    else:
        log_dir = Path(log_dir)

    if log_file and not log_dir.exists():
        log_dir.mkdir(parents=True, exist_ok=True)

    # 获取根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # 清除现有处理器
    root_logger.handlers.clear()

    # 创建格式化器
    if use_colors:
        formatter = ColoredFormatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)
    else:
        formatter = logging.Formatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, level.upper(), logging.INFO))
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # 文件处理器（如果指定）
    if log_file:
        log_path = log_dir / log_file
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setLevel(getattr(logging, level.upper(), logging.INFO))
        file_handler.setFormatter(
            logging.Formatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)
        )
        root_logger.addHandler(file_handler)

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """获取指定名称的日志记录器.

    Args:
        name: 日志记录器名称（通常使用 __name__）

    Returns:
        logging.Logger: 日志记录器实例
    """
    return logging.getLogger(name)


class LogContext:
    """日志上下文管理器 - 用于在代码块执行期间临时调整日志级别."""

    def __init__(self, logger: logging.Logger, level: str):
        """初始化日志上下文.

        Args:
            logger: 日志记录器
            level: 临时日志级别
        """
        self.logger = logger
        self.new_level = getattr(logging, level.upper(), logging.INFO)
        self.old_level: Optional[int] = None

    def __enter__(self):
        """进入上下文 - 临时提升日志级别."""
        self.old_level = self.logger.level
        self.logger.setLevel(self.new_level)
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        """退出上下文 - 恢复原有日志级别."""
        self.logger.setLevel(self.old_level)


def get_log_file_path(log_dir: str = "logs", prefix: str = "nursing-schedule") -> Path:
    """生成带时间戳的日志文件路径.

    Args:
        log_dir: 日志目录
        prefix: 日志文件名前缀

    Returns:
        Path: 日志文件路径
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{prefix}_{timestamp}.log"
    return Path(log_dir) / filename


# 便捷函数
def debug(logger: logging.Logger, message: str, *args, **kwargs):
    """记录调试日志."""
    logger.debug(message, *args, **kwargs)


def info(logger: logging.Logger, message: str, *args, **kwargs):
    """记录信息日志."""
    logger.info(message, *args, **kwargs)


def warning(logger: logging.Logger, message: str, *args, **kwargs):
    """记录警告日志."""
    logger.warning(message, *args, **kwargs)


def error(logger: logging.Logger, message: str, *args, **kwargs):
    """记录错误日志."""
    logger.error(message, *args, **kwargs)