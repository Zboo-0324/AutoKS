"""
登录认证模块
实现快手创作者平台的登录、cookies 管理和账号状态维护。
"""

import time
import json
from loguru import logger
from src.core.browser import BrowserManager
from src.core.merchant import SHOP_URL
from src.utils.security import encrypt_cookies, decrypt_cookies
from src.utils import database as db


# 快手创作者平台 URL
KUAISHOU_CP_URL = "https://cp.kuaishou.com"

# 用 JS 检测登录状态的脚本
# 登录后页面会注入用户信息到 window.__INITIAL_STATE__ 或 cookie 中包含 userId
JS_CHECK_LOGIN = """
try {
    // 检查 cookie 中是否包含关键登录标识
    var cookies = document.cookie;
    if (cookies.indexOf('userId=') >= 0 || cookies.indexOf('did=') >= 0) {
        // 进一步确认：检查页面是否有用户头像或用户名
        var avatar = document.querySelector('.avatar, .user-avatar, [class*=avatar]');
        var userName = document.querySelector('.user-name, .username, [class*=userName]');
        if (avatar || userName) {
            return 'logged_in';
        }
        // 有 userId cookie 但没有明确的 UI 元素，可能还在加载
        return 'maybe_logged_in';
    }
    // 检查是否有登录表单/二维码
    var qr = document.querySelector('img[src*=qr], canvas[class*=qr], [class*=qrcode]');
    var loginForm = document.querySelector('[class*=login], input[type=tel]');
    if (qr || loginForm) {
        return 'login_page';
    }
    return 'unknown';
} catch(e) {
    return 'error:' + e.message;
}
"""


class AuthManager:
    """登录认证管理器。"""

    def __init__(self, account_id: int):
        self.account_id = account_id
        self.browser: BrowserManager | None = None

    def login_interactive(self, on_status_change=None) -> dict:
        """
        交互式登录：打开浏览器，等待用户手动扫码或输入验证码。
        不自动关闭浏览器，由调用方控制。

        Returns:
            {"success": bool, "user_id": str|None, "message": str}
        """
        self.browser = BrowserManager(self.account_id)

        def _update(status: str, msg: str):
            logger.info(f"[账号{self.account_id}] {msg}")
            if on_status_change:
                on_status_change(status, msg)

        try:
            _update("starting", "正在启动浏览器...")
            page = self.browser.start()

            _update("navigating", "正在打开快手创作者平台...")
            page.get(KUAISHOU_CP_URL)
            time.sleep(3)

            _update("waiting", "请在浏览器中完成登录，检测成功后浏览器会自动关闭...")

            # 等待登录成功：用 JS 轮询检测，需要连续 2 次确认才算成功
            max_wait = 600  # 最长等待 10 分钟
            start_time = time.time()
            confirm_count = 0

            while time.time() - start_time < max_wait:
                try:
                    result = page.run_js(JS_CHECK_LOGIN)
                    logger.debug(f"登录检测: {result}")

                    if result == "logged_in":
                        confirm_count += 1
                        if confirm_count >= 2:
                            _update("success", "登录成功！正在保存 cookies 和用户信息...")
                            time.sleep(1)

                            # 尝试获取用户 ID
                            user_id = self._extract_user_id(page)

                            self._save_cookies(page)
                            db.update_account_status(self.account_id, "logged_in")
                            if user_id:
                                db.update_account_user_id(self.account_id, user_id)

                            # 访问快手小店，让 Profile 自动获取小店 Cookie
                            # 这样后续挂载小黄车时可以直接使用小店登录态
                            _update("shop", "正在获取快手小店登录态...")
                            try:
                                page.get(SHOP_URL)
                                time.sleep(5)
                                self._save_cookies(page)
                                logger.info("快手小店 Cookie 已获取")
                            except Exception as e:
                                logger.warning(f"获取快手小店 Cookie 失败: {e}")

                            _update("done", f"登录完成！用户ID: {user_id or '未知'}")
                            return {"success": True, "user_id": user_id, "message": "登录成功"}
                    else:
                        confirm_count = 0

                except Exception as e:
                    logger.debug(f"轮询检查异常: {e}")

                time.sleep(3)

            _update("timeout", "登录超时（10分钟），请重试")
            db.update_account_status(self.account_id, "login_timeout")
            return {"success": False, "user_id": None, "message": "登录超时"}

        except Exception as e:
            _update("error", f"登录过程出错: {e}")
            logger.exception(f"登录异常 [账号ID={self.account_id}]")
            return {"success": False, "user_id": None, "message": str(e)}

        finally:
            if self.browser:
                self.browser.close()

    def restore_login(self) -> bool:
        """
        恢复已保存的登录态。
        """
        account = db.get_account(self.account_id)
        if not account:
            logger.error(f"账号 {self.account_id} 不存在")
            return False

        if not account["cookies_encrypted"]:
            logger.warning(f"账号 {self.account_id} 没有已保存的 cookies")
            return False

        self.browser = BrowserManager(self.account_id)
        try:
            page = self.browser.start()

            # 先访问目标站点
            page.get(KUAISHOU_CP_URL)
            time.sleep(1)

            # 解密并注入 cookies
            cookies = decrypt_cookies(account["cookies_encrypted"])
            for cookie in cookies:
                page.set.cookies(cookie)

            # 刷新页面验证
            page.get(KUAISHOU_CP_URL)
            time.sleep(5)

            # 用 JS 检测登录状态
            result = page.run_js(JS_CHECK_LOGIN)
            if result in ("logged_in", "maybe_logged_in"):
                logger.info(f"账号 {self.account_id} 登录态恢复成功")
                db.update_account_status(self.account_id, "logged_in")
                db.update_account_stats(self.account_id)
                return True
            else:
                logger.warning(f"账号 {self.account_id} 登录态已失效 (检测结果: {result})")
                db.update_account_status(self.account_id, "login_expired")
                return False

        except Exception as e:
            logger.exception(f"恢复登录态异常: {e}")
            db.update_account_status(self.account_id, "login_error")
            return False

        finally:
            if self.browser:
                self.browser.close()

    def _extract_user_id(self, page) -> str | None:
        """从页面提取快手用户 ID。"""
        try:
            # 尝试从 cookie 中提取 userId
            cookies = page.cookies()
            if isinstance(cookies, list):
                for c in cookies:
                    if isinstance(c, dict):
                        name = c.get("name", "")
                        if name in ("userId", "userid", "kuaishou.userId"):
                            return str(c.get("value", ""))
            elif isinstance(cookies, dict):
                for key in ("userId", "userid", "kuaishou.userId"):
                    if key in cookies:
                        return str(cookies[key])

            # 尝试从页面 JS 变量中提取
            user_id = page.run_js("""
                try {
                    var m = document.cookie.match(/userId=([^;]+)/);
                    if (m) return m[1];
                    var m2 = document.cookie.match(/userid=([^;]+)/);
                    if (m2) return m2[1];
                    return null;
                } catch(e) { return null; }
            """)
            if user_id:
                return str(user_id)

        except Exception as e:
            logger.debug(f"提取用户ID失败: {e}")

        return None

    def _save_cookies(self, page):
        """提取并加密保存 cookies。"""
        try:
            cookies = page.cookies()
            if isinstance(cookies, dict):
                cookies_list = [cookies]
            elif isinstance(cookies, list):
                cookies_list = cookies
            else:
                cookies_list = list(cookies) if cookies else []

            encrypted = encrypt_cookies(cookies_list)
            db.update_account_cookies(self.account_id, encrypted)
            logger.info(f"Cookies 已保存 [账号ID={self.account_id}]")

        except Exception as e:
            logger.exception(f"保存 cookies 失败: {e}")
            raise


def login_new_account(on_status_change=None) -> dict:
    """
    添加新账号流程：创建临时记录 → 打开浏览器登录 → 返回结果。

    Returns:
        {"account_id": int, "success": bool, "user_id": str|None, "message": str}
    """
    account_id = db.add_account("新账号")
    logger.info(f"已创建临时账号记录 (ID={account_id})")

    auth = AuthManager(account_id)
    result = auth.login_interactive(on_status_change)
    return {"account_id": account_id, **result}


def restore_account_login(account_id: int) -> bool:
    """恢复指定账号的登录态。"""
    auth = AuthManager(account_id)
    return auth.restore_login()


def relogin_account(account_id: int) -> bool:
    """打开账号独立浏览器，等待用户完成交互登录。"""
    auth = AuthManager(account_id)
    return auth.login_interactive()["success"]
