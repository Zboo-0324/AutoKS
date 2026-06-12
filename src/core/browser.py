"""
浏览器管理模块
提供 DrissionPage 浏览器实例管理，支持账号级 Profile 隔离和运行锁。
"""

import threading
from pathlib import Path
from DrissionPage import ChromiumPage, ChromiumOptions
from loguru import logger
from src.config import app_config
from src.utils.security import get_account_profile_dir


# 账号级运行锁：account_id -> threading.Lock
_run_locks: dict[int, threading.Lock] = {}
_locks_lock = threading.Lock()
_active_browsers: set["BrowserManager"] = set()
_active_browsers_lock = threading.Lock()


def _get_run_lock(account_id: int) -> threading.Lock:
    """获取指定账号的运行锁。"""
    with _locks_lock:
        if account_id not in _run_locks:
            _run_locks[account_id] = threading.Lock()
        return _run_locks[account_id]


class BrowserManager:
    """浏览器实例管理器，每个实例绑定到一个账号。"""

    def __init__(self, account_id: int, headless: bool = None):
        """
        初始化浏览器管理器。

        Args:
            account_id: 账号 ID，用于 Profile 隔离
            headless: 是否无头模式，None 则使用配置值
        """
        self.account_id = account_id
        self.headless = headless if headless is not None else app_config.headless
        self.page: ChromiumPage | None = None
        self._lock = _get_run_lock(account_id)
        self._profile_dir = get_account_profile_dir(account_id)
        self._owns_run_lock = False
        self._state_lock = threading.Lock()
        self._closing = False

    def start(self) -> ChromiumPage:
        """
        启动浏览器。同一账号同时只能有一个实例运行。

        Returns:
            ChromiumPage 实例

        Raises:
            RuntimeError: 该账号已有浏览器实例在运行
        """
        if self._lock.locked():
            raise RuntimeError(f"账号 {self.account_id} 已有浏览器实例在运行，请先关闭")

        self._lock.acquire()
        self._owns_run_lock = True
        with _active_browsers_lock:
            _active_browsers.add(self)
        try:
            co = ChromiumOptions()

            # 使用独立 Profile 目录
            co.set_user_data_path(str(self._profile_dir))

            # 反自动化检测
            co.set_argument('--disable-blink-features=AutomationControlled')
            co.set_argument('--disable-infobars')

            # 窗口大小
            co.set_argument('--window-size=1280,900')

            # User-Agent
            user_agent = app_config.user_agent
            if user_agent:
                co.set_user_agent(user_agent)

            # 无头模式
            if self.headless:
                co.headless()

            page = ChromiumPage(co)
            with self._state_lock:
                if self._closing:
                    page.quit()
                    raise RuntimeError("程序正在退出，浏览器启动已取消")
                self.page = page
            logger.info(f"浏览器已启动 [账号ID={self.account_id}, 无头={self.headless}]")
            return page

        except Exception:
            with _active_browsers_lock:
                _active_browsers.discard(self)
            if self._owns_run_lock and self._lock.locked():
                self._owns_run_lock = False
                self._lock.release()
            raise

    def navigate(self, url: str):
        """导航到指定 URL。"""
        if not self.page:
            raise RuntimeError("浏览器未启动，请先调用 start()")
        self.page.get(url)
        logger.debug(f"导航到: {url}")

    def close(self):
        """关闭浏览器并释放运行锁。"""
        with self._state_lock:
            self._closing = True
            page = self.page
            self.page = None
            owns_run_lock = self._owns_run_lock
            self._owns_run_lock = False

        with _active_browsers_lock:
            _active_browsers.discard(self)

        if page:
            try:
                page.quit()
                logger.info(f"浏览器已关闭 [账号ID={self.account_id}]")
            except Exception as e:
                logger.warning(f"关闭浏览器时出错: {e}")

        # 释放运行锁
        if owns_run_lock and self._lock.locked():
            self._lock.release()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False


def is_account_busy(account_id: int) -> bool:
    """检查指定账号是否正在运行浏览器。"""
    lock = _get_run_lock(account_id)
    return lock.locked()


def close_all_active_browsers():
    """关闭所有活跃浏览器，供程序退出时清理后台实例。"""
    with _active_browsers_lock:
        browsers = list(_active_browsers)
    for browser in browsers:
        browser.close()
