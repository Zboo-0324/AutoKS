"""
AutoKS - 快手自动发布工具
程序入口
"""

import sys
import traceback
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))


def global_exception_handler(exc_type, exc_value, exc_tb):
    """全局未捕获异常处理。"""
    from loguru import logger
    error_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    logger.error(f"未捕获异常:\n{error_msg}")
    # 不退出程序，只记录日志


def main():
    # 初始化非 Qt 模块
    from loguru import logger
    from src.utils.logger import setup_logger
    from src.utils.database import init_database

    setup_logger()
    logger.info("=" * 50)
    logger.info("AutoKS 启动中...")
    logger.info("=" * 50)

    # 全局异常捕获
    sys.excepthook = global_exception_handler

    init_database()
    logger.info("数据库初始化完成")

    # 恢复中断的任务
    from src.core.scheduler import scheduler
    recovered = scheduler.recover_interrupted_tasks()
    if recovered:
        logger.info(f"已恢复 {recovered} 个中断任务")

    # 创建 Qt 应用
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setApplicationName("AutoKS")
    app.setApplicationDisplayName("AutoKS - 快手自动发布工具")

    # 延迟导入 GUI
    from qfluentwidgets import FluentIcon as FIF
    from src.gui.main_window import MainWindow

    window = MainWindow()
    window.setWindowIcon(FIF.VIDEO.icon())
    window.show()
    logger.info("主窗口已显示")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
