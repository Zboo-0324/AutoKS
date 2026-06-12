"""
快手小店操作模块
在 s.kwaixiaodian.com 上完成商品挂载（小黄车）等操作。

挂载流程参考逆向分析报告中"传说AI"的实现：
1. 登录快手小店（验证 merchantSessionKey）
2. 通过 API 获取已发布视频列表
3. 找到目标视频
4. 在视频管理页面关联商品
"""

import time
import json
from loguru import logger


# 快手小店 URL
SHOP_URL = "https://s.kwaixiaodian.com"

# 视频列表 API（相对路径，浏览器内调用时自动带上域名）
VIDEO_LIST_API = "/gateway/short/video/b/pc/ownVideo/list"


class MerchantError(Exception):
    """小店操作异常。"""

    def __init__(self, message: str, keep_browser: bool = False):
        super().__init__(message)
        self.keep_browser = keep_browser


class MerchantOperator:
    """快手小店操作器，负责在小店内完成商品挂载。"""

    def __init__(self, page):
        """
        Args:
            page: DrissionPage 的 ChromiumPage 实例（复用当前浏览器）
        """
        self.page = page

    # ------------------------------------------------------------------
    # 登录
    # ------------------------------------------------------------------

    def ensure_shop_login(self, timeout: int = 30) -> bool:
        """
        导航到快手小店并验证登录状态。

        由于浏览器 Profile 已包含创作者平台的登录 Cookie，
        访问 s.kwaixiaodian.com 时会自动跳转登录。
        如果 Profile 中已有小店 Cookie 则直接进入后台。

        Returns:
            True 表示已登录，False 表示登录失败
        """
        logger.info("正在导航到快手小店...")
        self.page.get(SHOP_URL)
        time.sleep(5)

        # 检测是否已登录：验证 merchantSessionKey cookie 是否存在
        start = time.time()
        while time.time() - start < timeout:
            login_state = self._check_shop_login_state()
            logger.debug(f"小店登录检测: {login_state}")

            if login_state == "logged_in":
                logger.info("快手小店登录成功")
                return True
            elif login_state == "login_page":
                # 可能需要跳转登录，等待自动跳转或用户操作
                logger.info("小店显示登录页，等待自动跳转...")
                time.sleep(3)
            elif login_state == "redirecting":
                # 正在跳转中
                time.sleep(2)
            else:
                time.sleep(3)

        logger.warning(f"快手小店登录超时（{timeout}秒）")
        return False

    def _check_shop_login_state(self) -> str:
        """
        通过 JS 检测快手小店的登录状态。

        Returns:
            "logged_in" | "login_page" | "redirecting" | "unknown"
        """
        try:
            return self.page.run_js("""
                try {
                    var cookies = document.cookie;
                    var url = window.location.href;

                    // 已登录标志：merchantSessionKey cookie 存在
                    if (cookies.indexOf('merchantSessionKey=') >= 0) {
                        return 'logged_in';
                    }
                    // 也检查 kuaishou.shop.b_st
                    if (cookies.indexOf('kuaishou.shop.b_st=') >= 0) {
                        return 'logged_in';
                    }

                    // 正在跳转到登录页
                    if (url.indexOf('login.kwaixiaodian.com') >= 0 ||
                        url.indexOf('/login') >= 0 ||
                        url.indexOf('/passport') >= 0) {
                        return 'login_page';
                    }

                    // 可能还在加载/跳转
                    if (url.indexOf('s.kwaixiaodian.com') >= 0 &&
                        cookies.indexOf('userId=') >= 0) {
                        return 'redirecting';
                    }

                    return 'unknown';
                } catch(e) {
                    return 'unknown';
                }
            """) or "unknown"
        except Exception:
            return "unknown"

    # ------------------------------------------------------------------
    # 视频列表
    # ------------------------------------------------------------------

    def get_video_list(self, page_num: int = 1) -> list:
        """
        通过快手小店 API 获取已发布视频列表。

        Args:
            page_num: 页码，从 1 开始

        Returns:
            视频列表，每项包含 videoId, title, status 等字段
        """
        try:
            result = self.page.run_js(f"""
                try {{
                    var resp = await fetch('{VIDEO_LIST_API}?pageNum={page_num}', {{
                        credentials: 'include'
                    }});
                    var data = await resp.json();
                    return JSON.stringify(data);
                }} catch(e) {{
                    return JSON.stringify({{error: e.message}});
                }}
            """)

            if not result:
                logger.warning("视频列表 API 返回为空")
                return []

            data = json.loads(result) if isinstance(result, str) else result

            if "error" in data:
                logger.warning(f"获取视频列表失败: {data['error']}")
                return []

            # 快手 API 通常返回格式: {result: {list: [...], ...}}
            video_list = []
            if isinstance(data, dict):
                inner = data.get("result", data)
                if isinstance(inner, dict):
                    video_list = inner.get("list", inner.get("videoList", []))
                elif isinstance(inner, list):
                    video_list = inner

            logger.info(f"获取到 {len(video_list)} 个视频")
            return video_list

        except Exception as e:
            logger.warning(f"获取视频列表异常: {e}")
            return []

    def find_video_by_title(self, title: str, max_pages: int = 3) -> dict | None:
        """
        在视频列表中按标题查找目标视频。

        Args:
            title: 视频标题（支持模糊匹配）
            max_pages: 最多搜索几页

        Returns:
            匹配的视频信息 dict，未找到返回 None
        """
        if not title:
            return None

        title_lower = title.strip().lower()

        for page_num in range(1, max_pages + 1):
            videos = self.get_video_list(page_num)
            if not videos:
                break

            for video in videos:
                video_title = (video.get("title") or video.get("caption") or "").strip()
                if not video_title:
                    continue

                # 精确匹配优先
                if video_title == title.strip():
                    logger.info(f"精确匹配到视频: {video_title}")
                    return video

                # 模糊匹配：标题包含关系
                if title_lower in video_title.lower() or video_title.lower() in title_lower:
                    logger.info(f"模糊匹配到视频: {video_title}")
                    return video

        logger.warning(f"未找到标题包含“{title}”的视频（搜索了 {max_pages} 页）")
        return None

    # ------------------------------------------------------------------
    # 商品挂载
    # ------------------------------------------------------------------

    def attach_product(self, video: dict, product: dict) -> dict:
        """
        在快手小店中为指定视频关联商品（挂小黄车）。

        流程：
        1. 导航到视频的商品管理页面
        2. 点击"添加商品"或"关联商品"
        3. 搜索商品（按 ID / 链接 / 名称）
        4. 选择商品并确认
        5. 验证关联成功

        Args:
            video: 视频信息（来自 get_video_list）
            product: 商品信息（来自本地数据库）

        Returns:
            {"success": bool, "message": str}
        """
        video_id = video.get("videoId") or video.get("id") or video.get("vid", "")
        video_title = video.get("title") or video.get("caption", "未知")
        product_name = (product.get("product_name") or "").strip()
        platform_id = (product.get("product_id") or "").strip()
        link = (product.get("product_link") or "").strip()

        search_value = platform_id or (link if link.startswith("http") else product_name)
        if not search_value:
            return {"success": False, "message": "商品缺少可搜索的 ID、链接或名称"}

        logger.info(f"准备为视频“{video_title}”挂载商品: {product_name or search_value}")

        # 步骤1：导航到视频管理/编辑页面
        if not self._navigate_to_video_manage(video_id, video_title):
            return {"success": False, "message": "无法打开视频管理页面", "keep_browser": True}

        # 步骤2：打开商品关联入口
        if not self._open_product_association():
            return {"success": False, "message": "未找到商品关联入口", "keep_browser": True}

        # 步骤3：搜索并选择商品
        if not self._search_and_select_product(search_value, product_name):
            return {"success": False, "message": f"未找到商品“{search_value}”", "keep_browser": True}

        # 步骤4：确认关联
        self._confirm_association()
        time.sleep(2)

        # 步骤5：验证挂载成功
        if self._verify_product_attached(product_name or search_value):
            logger.info(f"小黄车挂载成功: {product_name or search_value}")
            return {"success": True, "message": "商品挂载成功"}

        return {"success": False, "message": "商品已选择但未验证到挂载成功", "keep_browser": True}

    def _navigate_to_video_manage(self, video_id: str, video_title: str) -> bool:
        """导航到视频管理/编辑页面。"""
        # 方式1：通过视频ID直接构造URL
        if video_id:
            manage_urls = [
                f"{SHOP_URL}/zone/les/bp/video/edit/{video_id}",
                f"{SHOP_URL}/zone/les/bp/video/manage",
                f"{SHOP_URL}/zone/les/bp",
            ]
        else:
            manage_urls = [
                f"{SHOP_URL}/zone/les/bp",
            ]

        for url in manage_urls:
            try:
                self.page.get(url)
                time.sleep(3)

                # 检查是否到达了管理页面
                current = self.page.url
                if "kwaixiaodian.com" in current and "/login" not in current:
                    logger.info(f"已进入小店管理页: {current}")
                    return True
            except Exception as e:
                logger.debug(f"导航到 {url} 失败: {e}")
                continue

        return False

    def _open_product_association(self) -> bool:
        """在视频管理页面找到并点击商品关联入口。"""
        try:
            marked = self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 &&
                           s.display !== 'none' && s.visibility !== 'hidden';
                };

                // 查找商品关联相关的按钮/链接
                const keywords = ['添加商品', '关联商品', '商品推广', '挂载商品',
                                  '选择商品', '小黄车', '商品管理'];
                const candidates = [...document.querySelectorAll(
                    'button, a, [role="button"], div[class*="btn"], span'
                )].filter(visible).filter(el => {
                    const text = (el.innerText || '').trim();
                    return text && keywords.some(k => text.includes(k));
                }).sort((a, b) => {
                    const ar = a.getBoundingClientRect();
                    const br = b.getBoundingClientRect();
                    return ar.width * ar.height - br.width * br.height;
                });

                if (!candidates.length) return false;
                candidates[0].setAttribute('data-autoks-merchant-product', 'true');
                candidates[0].scrollIntoView({block: 'center'});
                return true;
            """)

            if not marked:
                return False

            target = self.page.ele("css:[data-autoks-merchant-product='true']", timeout=2)
            if not target:
                return False

            try:
                target.click()
            except Exception:
                target.click(by_js=True)

            time.sleep(2)
            return True

        except Exception as e:
            logger.debug(f"打开商品关联入口失败: {e}")
            return False

    def _search_and_select_product(self, search_value: str, product_name: str) -> bool:
        """在商品搜索弹窗中搜索并选择商品。"""
        try:
            # 查找搜索输入框
            search_input = None
            for selector in [
                "css:input[placeholder*='商品']",
                "css:input[placeholder*='搜索']",
                "css:input[placeholder*='链接']",
                "css:input[placeholder*='ID']",
                "css:.ant-modal input",
                "css:[role=dialog] input",
                "css:input[type=text]",
            ]:
                try:
                    search_input = self.page.ele(selector, timeout=2)
                    if search_input:
                        break
                except Exception:
                    continue

            if not search_input:
                logger.warning("未找到商品搜索输入框")
                return False

            # 输入搜索内容
            search_input.clear()
            time.sleep(0.3)
            search_input.input(search_value)
            time.sleep(0.5)

            # 点击搜索按钮
            self._click_text_button(["搜索", "查询", "确定"])
            time.sleep(2)

            # 在搜索结果中选择商品
            return self._click_product_in_list(search_value, product_name)

        except Exception as e:
            logger.warning(f"搜索商品失败: {e}")
            return False

    def _click_product_in_list(self, search_value: str, product_name: str) -> bool:
        """在商品列表/搜索结果中点击目标商品。"""
        terms = [t for t in [search_value, product_name] if t]
        if not terms:
            return False

        terms_json = json.dumps(terms, ensure_ascii=False)
        try:
            marked = self.page.run_js(f"""
                const terms = {terms_json};
                const visible = el => {{
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 &&
                           s.display !== 'none' && s.visibility !== 'hidden';
                }};

                // 在弹窗或页面中查找商品列表项
                const scope = document.querySelector(
                    '[role="dialog"], .ant-modal, [class*="drawer"], [class*="popup"], [class*="list"]'
                ) || document;

                const items = [...scope.querySelectorAll(
                    '[role="option"], tr, li, [class*="product"], [class*="goods"], ' +
                    '[class*="item"], [class*="card"], [class*="row"]'
                )].filter(visible).filter(el => {{
                    const text = (el.innerText || '').trim();
                    return text && terms.some(t => text.includes(t));
                }}).sort((a, b) => {{
                    const ar = a.getBoundingClientRect();
                    const br = b.getBoundingClientRect();
                    return ar.width * ar.height - br.width * br.height;
                }});

                if (!items.length) return false;

                const target = items[0].closest(
                    '[role="option"], tr, li, button, [role="button"], ' +
                    '[class*="product"], [class*="goods"], [class*="item"], [class*="card"]'
                ) || items[0];
                target.setAttribute('data-autoks-merchant-item', 'true');
                target.scrollIntoView({{block: 'center'}});
                return true;
            """)

            if not marked:
                return False

            target = self.page.ele("css:[data-autoks-merchant-item='true']", timeout=2)
            if not target:
                return False

            try:
                target.click()
            except Exception:
                target.click(by_js=True)

            time.sleep(1)
            return True

        except Exception as e:
            logger.debug(f"点击商品列表项失败: {e}")
            return False

    def _confirm_association(self) -> bool:
        """点击确认关联按钮。"""
        return self._click_text_button([
            "确认关联", "确认", "确定", "关联", "添加"
        ])

    def _verify_product_attached(self, product_term: str) -> bool:
        """验证商品是否已成功关联。"""
        try:
            term_json = json.dumps(product_term, ensure_ascii=False)
            return bool(self.page.run_js(f"""
                const term = {term_json};
                const visible = el => {{
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 &&
                           s.display !== 'none' && s.visibility !== 'hidden';
                }};

                // 检查是否有明确的成功提示
                const successTexts = ['已关联', '挂载成功', '关联成功', '添加成功'];
                const hasSuccess = [...document.querySelectorAll('div, span, p')]
                    .filter(visible)
                    .some(el => {{
                        const text = (el.innerText || '').trim();
                        return successTexts.some(s => text.includes(s));
                    }});
                if (hasSuccess) return true;

                // 检查页面中是否出现了商品名称/ID
                const hasProduct = [...document.querySelectorAll('div, span, label')]
                    .filter(visible)
                    .some(el => (el.innerText || '').includes(term));
                return hasProduct;
            """))
        except Exception:
            return False

    def _click_text_button(self, texts: list) -> bool:
        """点击页面中与给定文本匹配的按钮。"""
        texts_json = json.dumps([t for t in texts if t], ensure_ascii=False)
        try:
            result = self.page.run_js(f"""
                const texts = {texts_json};
                const visible = el => {{
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 &&
                           s.display !== 'none' && s.visibility !== 'hidden' &&
                           r.bottom > 0;
                }};
                const all = [...document.querySelectorAll(
                    'button, [role="button"], a, [class*="btn"]'
                )].filter(visible);
                const candidates = all.filter(el => {{
                    const text = (el.innerText || '').trim();
                    return text && texts.some(t => text === t || text.includes(t));
                }}).map(el => {{
                    const r = el.getBoundingClientRect();
                    const text = (el.innerText || '').trim();
                    const exact = texts.some(t => text === t);
                    return {{el, exact, area: r.width * r.height}};
                }}).filter(x => visible(x.el))
                  .sort((a, b) => Number(b.exact) - Number(a.exact) || a.area - b.area);

                if (!candidates.length) return false;
                candidates[0].el.setAttribute('data-autoks-click', 'true');
                candidates[0].el.scrollIntoView({{block: 'center'}});
                return true;
            """)

            if not result:
                return False

            target = self.page.ele("css:[data-autoks-click='true']", timeout=2)
            if not target:
                return False

            try:
                target.click()
            except Exception:
                target.click(by_js=True)

            return True

        except Exception as e:
            logger.debug(f"点击按钮失败 {texts}: {e}")
            return False
