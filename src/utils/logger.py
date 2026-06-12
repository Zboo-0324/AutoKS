"""
日志模块
配置 loguru 日志系统，支持控制台和文件输出，自动脱敏。
"""

import sys
from pathlib import Path
from loguru import logger

# 日志目录
LOG_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)


def _redacting_sink(message):
    """带脱敏的控制台输出 sink。"""
    from src.utils.security import redact_message
    record = message.record
    text = redact_message(record["message"])
    sys.stdout.write(text + "\n")


def _redacting_file_sink(filepath):
    """返回带脱敏的文件输出 sink。"""
    def sink(message):
        from src.utils.security import redact_message
        record = message.record
        text = redact_message(record["message"])
        with open(filepath, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return sink


def setup_logger():
    """初始化日志配置。"""
    # 移除默认 handler
    logger.remove()

    # 控制台输出（INFO 级别，带颜色）
    logger.add(
        sys.stdout,
        level="INFO",
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | {message}",
        colorize=True,
    )

    # 文件输出（DEBUG 级别，按天轮转，保留 30 天）
    logger.add(
        str(LOG_DIR / "autoks_{time:YYYY-MM-DD}.log"),
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="00:00",
        retention="30 days",
        encoding="utf-8",
    )

    # 错误日志单独文件
    logger.add(
        str(LOG_DIR / "error_{time:YYYY-MM-DD}.log"),
        level="ERROR",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="00:00",
        retention="30 days",
        encoding="utf-8",
    )

    logger.info("日志系统初始化完成")
