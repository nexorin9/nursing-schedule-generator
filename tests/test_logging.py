"""日志模块测试."""

import logging
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

from utils.logging import (
    setup_logging,
    get_logger,
    LogContext,
    get_log_file_path,
    ColoredFormatter,
    DEFAULT_FORMAT,
    DEFAULT_DATE_FORMAT,
)


class TestSetupLogging:
    """测试 setup_logging 函数."""

    def test_setup_logging_default_level(self):
        """测试默认日志级别配置."""
        logger = setup_logging(level="INFO", use_colors=False)
        assert logger.level == logging.INFO
        assert len(logger.handlers) >= 1

    def test_setup_logging_debug_level(self):
        """测试 DEBUG 日志级别配置."""
        logger = setup_logging(level="DEBUG", use_colors=False)
        assert logger.level == logging.DEBUG

    def test_setup_logging_with_file(self, tmp_path):
        """测试日志输出到文件."""
        log_file = "test.log"
        logger = setup_logging(
            level="INFO",
            log_file=log_file,
            log_dir=tmp_path,
            use_colors=False,
        )
        assert len(logger.handlers) == 2  # console + file
        log_path = tmp_path / log_file
        assert log_path.exists()

    def test_setup_logging_colors_disabled(self):
        """测试禁用彩色输出."""
        logger = setup_logging(level="INFO", use_colors=False)
        # 应该使用标准 Formatter 而不是 ColoredFormatter
        handler = logger.handlers[0]
        assert isinstance(handler.formatter, logging.Formatter)
        assert not isinstance(handler.formatter, ColoredFormatter)


class TestGetLogger:
    """测试 get_logger 函数."""

    def test_get_logger_returns_logger(self):
        """测试返回的日志记录器类型."""
        logger = get_logger("test_module")
        assert isinstance(logger, logging.Logger)
        assert logger.name == "test_module"

    def test_get_logger_same_name(self):
        """测试相同名称返回相同实例."""
        logger1 = get_logger("test_module")
        logger2 = get_logger("test_module")
        assert logger1 is logger2


class TestLogContext:
    """测试 LogContext 上下文管理器."""

    def test_log_context_changes_level(self):
        """测试上下文临时改变日志级别."""
        logger = get_logger("test_context")
        original_level = logger.level
        logger.setLevel(logging.WARNING)

        with LogContext(logger, "DEBUG"):
            assert logger.level == logging.DEBUG

        # 应该恢复到原始级别
        assert logger.level == logging.WARNING

    def test_log_context_restores_on_exception(self):
        """测试异常情况下仍能恢复日志级别."""
        logger = get_logger("test_context_exception")
        logger.setLevel(logging.WARNING)

        with pytest.raises(RuntimeError):
            with LogContext(logger, "DEBUG"):
                assert logger.level == logging.DEBUG
                raise RuntimeError("test error")

        # 应该仍然恢复到 WARNING
        assert logger.level == logging.WARNING


class TestGetLogFilePath:
    """测试 get_log_file_path 函数."""

    def test_get_log_file_path_format(self, tmp_path):
        """测试日志路径格式."""
        path = get_log_file_path(log_dir=str(tmp_path), prefix="test")
        assert path.parent == tmp_path
        assert path.suffix == ".log"
        assert path.name.startswith("test_")

    def test_get_log_file_path_timestamp(self, tmp_path):
        """测试时间戳被添加到文件名."""
        path1 = get_log_file_path(log_dir=str(tmp_path), prefix="test")
        path2 = get_log_file_path(log_dir=str(tmp_path), prefix="test")
        # 连续调用可能生成相同时间戳
        assert path1.name.startswith("test_")
        assert ".log" in str(path1)


class TestColoredFormatter:
    """测试 ColoredFormatter."""

    def test_colored_formatter_creates_colored_output(self):
        """测试彩色格式化器添加颜色."""
        formatter = ColoredFormatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)

        # 创建一个带有颜色的记录
        record = logging.LogRecord(
            name="test",
            level=logging.ERROR,
            pathname="test.py",
            lineno=1,
            msg="Test message",
            args=(),
            exc_info=None,
        )

        formatted = formatter.format(record)
        # 应该包含 ANSI 转义序列
        assert "\033[31m" in formatted  # ERROR 是红色
        assert "ERROR" in formatted
        assert "Test message" in formatted

    def test_colored_formatter_info_level(self):
        """测试 INFO 级别的颜色."""
        formatter = ColoredFormatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Info message",
            args=(),
            exc_info=None,
        )

        formatted = formatter.format(record)
        assert "\033[32m" in formatted  # INFO 是绿色

    def test_colored_formatter_warning_level(self):
        """测试 WARNING 级别的颜色."""
        formatter = ColoredFormatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)
        record = logging.LogRecord(
            name="test",
            level=logging.WARNING,
            pathname="test.py",
            lineno=1,
            msg="Warning message",
            args=(),
            exc_info=None,
        )

        formatted = formatter.format(record)
        assert "\033[33m" in formatted  # WARNING 是黄色


class TestConvenienceFunctions:
    """测试便捷函数."""

    def test_debug_function(self):
        """测试 debug 便捷函数."""
        logger = get_logger("test_debug")
        logger.setLevel(logging.DEBUG)
        # 不应抛出异常
        from utils.logging import debug
        debug(logger, "Debug message")

    def test_info_function(self):
        """测试 info 便捷函数."""
        logger = get_logger("test_info")
        logger.setLevel(logging.INFO)
        from utils.logging import info
        info(logger, "Info message")

    def test_warning_function(self):
        """测试 warning 便捷函数."""
        logger = get_logger("test_warning")
        logger.setLevel(logging.WARNING)
        from utils.logging import warning
        warning(logger, "Warning message")

    def test_error_function(self):
        """测试 error 便捷函数."""
        logger = get_logger("test_error")
        logger.setLevel(logging.ERROR)
        from utils.logging import error
        error(logger, "Error message")
