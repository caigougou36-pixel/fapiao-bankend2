"""
日志工具模块
配置全局日志格式、文件轮转、控制台输出
"""
import os
import logging
from logging.handlers import RotatingFileHandler
from app.config.settings import settings


def setup_logging():
    """初始化全局日志配置"""
    # 确保日志目录存在
    os.makedirs(settings.LOG_DIR, exist_ok=True)

    # 全局日志格式
    log_format = (
        "%(asctime)s | %(levelname)-8s | %(name)-20s | "
        "%(filename)s:%(lineno)d | %(message)s"
    )
    date_format = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(log_format, datefmt=date_format)

    # 根日志级别
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    # 清除已有处理器（避免重复）
    root_logger.handlers.clear()

    # 控制台输出
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
    root_logger.addHandler(console_handler)

    # 文件输出（带轮转）
    file_handler = RotatingFileHandler(
        os.path.join(settings.LOG_DIR, "app.log"),
        maxBytes=settings.LOG_MAX_SIZE * 1024 * 1024,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)
    root_logger.addHandler(file_handler)

    # 错误日志单独文件
    error_handler = RotatingFileHandler(
        os.path.join(settings.LOG_DIR, "error.log"),
        maxBytes=settings.LOG_MAX_SIZE * 1024 * 1024,
        backupCount=settings.LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    error_handler.setFormatter(formatter)
    error_handler.setLevel(logging.ERROR)
    root_logger.addHandler(error_handler)

    # 降低第三方库日志级别
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.DEBUG else logging.WARNING
    )

    root_logger.info("日志系统初始化完成")
