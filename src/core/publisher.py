"""
视频发布模块
实现视频上传、信息填写、发布的完整流程。
"""

import os
import json
import time
from pathlib import Path
from loguru import logger
from src.core.browser import BrowserManager
from src.core.merchant import MerchantOperator
from src.core import selectors as S
from src.core import product as product_mgr
from src.utils import database as db


class PublishError(Exception):
    """发布过程异常。"""

    def __init__(self, message: str, keep_browser: bool = False):
        super().__init__(message)
        self.keep_browser = keep_browser


class VideoPublisher:
    """单视频发布器。"""

    SUPPORTED_FORMATS = {".mp4", ".mov", ".flv", ".f4v", ".webm", ".mkv",
                        ".rm", ".rmvb", ".m4v", ".3gp", ".3g2", ".wmv",
                        ".avi", ".asf", ".mpg", ".mpeg", ".ts"}
    MAX_FILE_SIZE = 12 * 1024 * 1024 * 1024  # 12GB

    def __init__(self, browser_manager: BrowserManager, account_id: int):
        self.browser = browser_manager
        self.account_id = account_id
        self.page = browser_manager.page
        self._task_id = None
        self._attempt_id = None
        self._attempt_no = 0

    def publish(self, video_path: str, title: str = None,
                description: str = None, cover_path: str = None,
                product_id: str = None, on_progress=None) -> dict:
        """
        执行完整的视频发布流程。

        Returns:
            {"success": bool, "status": str, "message": str}
        """
        def _progress(stage, progress, msg):
            logger.info(f"[发布] {stage}: {msg} ({progress:.0%})")
            if on_progress:
                on_progress(stage, progress, msg)

        self._validate_video(video_path)
        _progress("校验", 0.0, "文件校验通过")

        # 创建持久化任务
        self._task_id = db.create_task(
            self.account_id, video_path, title, description, product_id
        )
        db.update_task_status(self._task_id, "preprocessing")
        self._attempt_no = 1
        self._attempt_id = db.add_attempt(self._task_id, self._attempt_no, "uploading")
        _progress("任务", 0.05, f"任务已创建 (ID={self._task_id})")

        try:
            # 导航到发布页
            _progress("导航", 0.1, "正在打开发布页...")
            self._navigate_to_publish_page()
            self._check_captcha()

            # 上传视频
            _progress("上传", 0.15, "正在上传视频...")
            db.update_task_status(self._task_id, "uploading")
            self._upload_video(video_path)
            _progress("上传", 0.5, "视频上传完成")

            # 填写信息
            _progress("填写", 0.55, "正在填写视频信息...")
            db.update_task_status(self._task_id, "publishing")
            title_filled = self._fill_title(title)
            time.sleep(0.5)
            # 当前快手发布页部分版本只有"作品描述"，没有独立标题输入框。
            # 此时将标题合并到描述开头，避免用户填写的标题丢失。
            effective_description = description
            if title and not title_filled:
                effective_description = f"{title}\n{description or ''}".strip()
            self._fill_description(effective_description)
            time.sleep(0.5)
            if cover_path:
                self._select_cover(cover_path)
            _progress("填写", 0.7, "信息填写完成")

            # 发布
            _progress("发布", 0.8, "正在发布...")
            result = self._click_publish()

            # 发布成功后，通过快手小店挂载小黄车
            if result.get("success") and product_id:
                product = product_mgr.get_product(product_id)
                if not product:
                    logger.warning(f"小黄车商品不存在（本地ID={product_id}），跳过挂载")
                else:
                    _progress("小黄车", 0.85, f"正在通过小店挂载: {product.get('product_name', '')}")
                    try:
                        attach_result = self._attach_product_via_merchant(product, title)
                        if attach_result.get("success"):
                            _progress("小黄车", 0.95, "商品挂载成功")
                        else:
                            logger.warning(f"小黄车挂载失败: {attach_result.get('message')}")
                            # 挂载失败不影响发布结果，只记录日志
                    except Exception as e:
                        logger.warning(f"小黄车挂载异常: {e}")

            _progress("完成", 1.0, result["message"])

            # 记录结果
            self._record_result(result, video_path, title, description, product_id)
            return result

        except PublishError as e:
            return self._handle_error(e, video_path, title, description, product_id)
        except Exception as e:
            return self._handle_error(
                PublishError(str(e)), video_path, title, description, product_id
            )

    def _navigate_to_publish_page(self):
        """导航到视频发布页。"""
        current = self.page.url
        if "/article/publish/video" not in current:
            self.page.get(S.PUBLISH_VIDEO_URL)
        time.sleep(3)

        # 确认到达发布页
        if "/publish" not in self.page.url:
            raise PublishError(f"无法打开发布页，当前URL: {self.page.url}")

    def _validate_video(self, video_path: str):
        """校验视频文件。"""
        path = Path(video_path)
        if not path.exists():
            raise PublishError(f"视频文件不存在: {video_path}")
        if path.suffix.lower() not in self.SUPPORTED_FORMATS:
            raise PublishError(f"不支持的视频格式: {path.suffix}（支持: {', '.join(sorted(self.SUPPORTED_FORMATS))}）")
        size = path.stat().st_size
        if size > self.MAX_FILE_SIZE:
            raise PublishError(f"视频文件过大: {size / (1024**3):.1f}GB（最大12GB）")
        if size == 0:
            raise PublishError("视频文件为空")

    def _upload_video(self, video_path: str):
        """上传视频文件。"""
        abs_path = str(Path(video_path).resolve())

        # 查找文件上传 input
        file_input = self.page.ele(S.FILE_INPUT, timeout=15)
        if not file_input:
            # 备选：查找所有 file input
            file_input = self.page.ele("css:input[type=file]", timeout=5)
        if not file_input:
            raise PublishError("找不到文件上传入口")

        file_input.input(abs_path)
        logger.debug(f"已选择文件: {abs_path}")

        self._wait_upload_complete(timeout=600)

    def _wait_upload_complete(self, timeout: int = 600):
        """等待视频上传完成。"""
        start = time.time()
        last_progress = ""
        info_page_seen = False

        while time.time() - start < timeout:
            # 文案输入框在视频仍上传/处理中就可能出现，不能单独作为完成标志。
            title_el = self.page.ele(S.TITLE_INPUT, timeout=1)
            if title_el:
                info_page_seen = True

            upload_state = self._get_upload_state()
            if upload_state.get("complete"):
                logger.info(f"视频上传完成: {upload_state.get('reason', '页面已就绪')}")
                return True
            if upload_state.get("error"):
                raise PublishError(f"视频上传失败: {upload_state['error']}")
            progress = upload_state.get("progress", "")
            if progress and progress != last_progress:
                logger.debug(f"上传进度: {progress}")
                last_progress = progress

            # 检查进度
            progress_el = self.page.ele(S.UPLOAD_PROGRESS, timeout=1)
            if progress_el:
                try:
                    pct = progress_el.text
                    if pct and pct != last_progress:
                        logger.debug(f"上传进度: {pct}")
                        last_progress = pct
                except Exception:
                    pass

            time.sleep(3)

        if info_page_seen:
            raise PublishError(f"视频已进入编辑页，但上传/处理在 {timeout} 秒内未完成")
        raise PublishError(f"视频上传超时（{timeout}秒）")

    def _get_upload_state(self) -> dict:
        """读取发布页上传/处理状态，避免在作者服务仍禁用时提前继续。"""
        try:
            result = self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                };
                const texts = [...document.querySelectorAll('div, span, button, p')]
                    .filter(visible)
                    .map(el => (el.innerText || '').trim())
                    .filter(Boolean);
                const unique = [...new Set(texts)];
                const error = unique.find(t => /上传失败|处理失败|转码失败/.test(t));
                if (error) return {complete: false, error: error.slice(0, 200), progress: ''};
                const progress = unique.find(t => /^\\d{1,3}%$/.test(t)) || '';
                const readyText = unique.find(t =>
                    ['重新上传', '更换视频', '上传成功', '处理完成'].includes(t)
                );
                if (readyText) return {complete: true, reason: readyText, progress};
                if (progress === '100%') return {complete: true, reason: '进度100%', progress};
                return {complete: false, error: '', progress};
            """)
            return result if isinstance(result, dict) else {}
        except Exception:
            return {}

    def _fill_title(self, title: str):
        """填写视频标题。"""
        if not title:
            return True

        # 多种选择器尝试
        selectors = [
            S.TITLE_INPUT,
            "css:input[placeholder*='标题']",
            "css:input[placeholder*='title']",
            "css:[class*=title] input",
            "css:[class*=title] [contenteditable=true]",
        ]

        for sel in selectors:
            try:
                el = self.page.ele(sel, timeout=3)
                if el:
                    el.clear()
                    time.sleep(0.3)
                    el.input(title)
                    logger.debug(f"标题已填写: {title}")
                    return True
            except Exception:
                continue

        logger.warning("找不到独立标题输入框，将标题合并到作品描述")
        return False

    def _fill_description(self, description: str):
        """填写视频描述。"""
        if not description:
            return

        selectors = [
            S.DESC_INPUT,
            "css:textarea[placeholder*='描述']",
            "css:textarea[placeholder*='内容']",
            "css:[class*=desc] textarea",
            "css:[class*=content] [contenteditable=true]",
            "css:[class*=editor] [contenteditable=true]",
        ]

        for sel in selectors:
            try:
                el = self.page.ele(sel, timeout=3)
                if el:
                    el.clear()
                    time.sleep(0.3)
                    el.input(description)
                    logger.debug(f"描述已填写")
                    return
            except Exception:
                continue

        logger.warning("找不到描述输入框，跳过描述填写")

    def _select_cover(self, cover_path: str):
        """选择自定义封面。"""
        if not cover_path:
            return

        path = Path(cover_path)
        if not path.exists():
            logger.warning(f"封面文件不存在: {cover_path}")
            return

        valid_formats = {".jpg", ".jpeg", ".png", ".bmp"}
        if path.suffix.lower() not in valid_formats:
            logger.warning(f"不支持的封面格式: {path.suffix}")
            return

        try:
            cover_input = self.page.ele("css:input[type=file][accept*=image]", timeout=5)
            if cover_input:
                cover_input.input(str(path.resolve()))
                logger.debug(f"封面已选择: {cover_path}")
                time.sleep(3)
            else:
                logger.warning("找不到封面上传入口")
        except Exception as e:
            logger.warning(f"选择封面失败: {e}")

    def _attach_product(self, product: dict):
        """旧版挂载方法（通过创作者平台作者服务），已废弃。"""
        raise PublishError(
            "creator platform author service does not support product mounting",
            keep_browser=True,
        )

    def _attach_product_via_merchant(self, product: dict, video_title: str) -> dict:
        """
        发布成功后，通过快手小店挂载小黄车。

        流程：
        1. 导航到快手小店
        2. 验证登录状态
        3. 在视频列表中找到刚发布的视频
        4. 为视频关联商品

        Args:
            product: 商品信息 dict
            video_title: 刚发布的视频标题（用于在小店中匹配）

        Returns:
            {"success": bool, "message": str}
        """
        merchant = MerchantOperator(self.page)

        # 确保已登录快手小店
        if not merchant.ensure_shop_login(timeout=30):
            return {
                "success": False,
                "message": "快手小店登录失败，请先在浏览器中手动登录 s.kwaixiaodian.com",
                "keep_browser": True,
            }

        # 在视频列表中查找刚发布的视频
        video = merchant.find_video_by_title(video_title)
        if not video:
            return {
                "success": False,
                "message": f"在小店视频列表中找不到标题为[{video_title}]的视频",
                "keep_browser": True,
            }

        # 挂载商品
        return merchant.attach_product(video, product)

    def _wait_author_service_ready(self, timeout: int = 180) -> dict:
        """等待作者服务下拉框出现且解除禁用。"""
        start = time.time()
        last_state = {}
        while time.time() - start < timeout:
            try:
                state = self.page.run_js("""
                    const visible = el => {
                        const r = el.getBoundingClientRect();
                        const s = getComputedStyle(el);
                        return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                               s.visibility !== 'hidden';
                    };
                    const nodes = [...document.querySelectorAll(
                        'input, button, [role="button"], [role="combobox"], div, span'
                    )].filter(visible).filter(el => {
                        const text = (el.innerText || el.getAttribute('placeholder') || '').trim();
                        return text === '选择服务类型' || text.includes('选择服务类型');
                    });
                    if (!nodes.length) return {ready: false, summary: '未找到选择服务类型'};
                    const el = nodes.sort((a, b) => {
                        const ar = a.getBoundingClientRect(), br = b.getBoundingClientRect();
                        return ar.width * ar.height - br.width * br.height;
                    })[0];
                    const control = el.closest(
                        'button, [role="button"], [role="combobox"], .ant-select, [class*="select"]'
                    ) || el;
                    const disabled = control.disabled ||
                        control.getAttribute('aria-disabled') === 'true' ||
                        control.className.toString().toLowerCase().includes('disabled') ||
                        getComputedStyle(control).pointerEvents === 'none';
                    return {
                        ready: !disabled,
                        summary: disabled ? '选择服务类型仍处于禁用状态' : '选择服务类型已可用'
                    };
                """)
                if isinstance(state, dict):
                    last_state = state
                    if state.get("ready"):
                        return state
            except Exception as e:
                last_state = {"ready": False, "summary": str(e)}
            time.sleep(3)
        return last_state or {"ready": False, "summary": "等待作者服务超时"}

    def _open_service_type_selector(self) -> bool:
        """精准打开作者服务的服务类型下拉框。"""
        try:
            marked = self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                };
                const nodes = [...document.querySelectorAll(
                    'input, button, [role="button"], [role="combobox"], div, span'
                )].filter(visible).filter(el => {
                    const text = (el.innerText || el.getAttribute('placeholder') || '').trim();
                    return text === '选择服务类型' || text.includes('选择服务类型');
                }).map(el => el.closest(
                    'button, [role="button"], [role="combobox"], .ant-select, [class*="select"]'
                ) || el).filter(el =>
                    el.getAttribute('aria-disabled') !== 'true' &&
                    !el.className.toString().toLowerCase().includes('disabled')
                );
                if (!nodes.length) return false;
                nodes[0].setAttribute('data-autoks-service-select', 'true');
                nodes[0].scrollIntoView({block: 'center'});
                return true;
            """)
            if not marked:
                return False
            target = self.page.ele("css:[data-autoks-service-select='true']", timeout=2)
            if not target:
                return False
            try:
                target.click()
            except Exception:
                target.click(by_js=True)
            return True
        except Exception:
            return False

    def _click_service_option(self) -> bool:
        """从已打开的服务下拉框选择商品/电商相关服务。"""
        try:
            marked = self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                };
                const keywords = ['商品', '电商', '小店', '小黄车', '好物', '购物'];
                const scopes = [...document.querySelectorAll(
                    '[role="listbox"], .ant-select-dropdown, [class*="dropdown"], [class*="popup"]'
                )].filter(visible);
                const scope = scopes.at(-1) || document;
                const options = [...scope.querySelectorAll(
                    '[role="option"], .ant-select-item-option, li, [class*="option"], [class*="item"]'
                )].filter(visible).filter(el => {
                    const text = (el.innerText || '').trim();
                    return text && keywords.some(k => text.includes(k));
                }).sort((a, b) => {
                    const ar = a.getBoundingClientRect(), br = b.getBoundingClientRect();
                    return ar.width * ar.height - br.width * br.height;
                });
                if (!options.length) return false;
                options[0].setAttribute('data-autoks-service-option', 'true');
                options[0].scrollIntoView({block: 'center'});
                return true;
            """)
            if not marked:
                return False
            option = self.page.ele("css:[data-autoks-service-option='true']", timeout=2)
            if not option:
                return False
            try:
                option.click()
            except Exception:
                option.click(by_js=True)
            return True
        except Exception:
            return False

    def _get_visible_service_options(self) -> str:
        """读取当前下拉框的可见选项，用于页面版本诊断。"""
        try:
            return self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                };
                const scopes = [...document.querySelectorAll(
                    '[role="listbox"], .ant-select-dropdown, [class*="dropdown"], [class*="popup"]'
                )].filter(visible);
                const scope = scopes.at(-1) || document;
                const texts = [...scope.querySelectorAll(
                    '[role="option"], .ant-select-item-option, li, [class*="option"]'
                )].filter(visible).map(el => (el.innerText || '').trim()).filter(Boolean);
                return [...new Set(texts)].join(' | ').slice(0, 500);
            """) or ""
        except Exception:
            return ""

    def _click_visible_text(self, texts: list[str], prefer_exact: bool = False) -> bool:
        """点击页面中与给定文本匹配的最合适可见元素。"""
        text_json = json.dumps([t for t in texts if t], ensure_ascii=False)
        exact_json = "true" if prefer_exact else "false"
        try:
            result = self.page.run_js(f"""
                const texts = {text_json};
                const preferExact = {exact_json};
                const visible = el => {{
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden' && r.bottom > 0;
                }};
                const all = [...document.querySelectorAll(
                    'button, [role="button"], [role="option"], .ant-select-item, div, span'
                )].filter(visible);
                const candidates = all.filter(el => {{
                    const text = (el.innerText || '').trim();
                    return text && texts.some(t => preferExact ? text === t : (text === t || text.includes(t)));
                }}).map(el => {{
                    const clickable = el.closest(
                        'button, [role="button"], [role="option"], .ant-select-item, [class*="option"], [class*="item"]'
                    ) || el;
                    const r = clickable.getBoundingClientRect();
                    const text = (clickable.innerText || '').trim();
                    const exact = texts.some(t => text === t);
                    return {{el: clickable, exact, area: r.width * r.height}};
                }}).filter(x => visible(x.el))
                  .sort((a, b) => Number(b.exact) - Number(a.exact) || a.area - b.area);
                if (!candidates.length) return false;
                document.querySelectorAll('[data-autoks-target]').forEach(
                    el => el.removeAttribute('data-autoks-target')
                );
                candidates[0].el.setAttribute('data-autoks-target', 'true');
                candidates[0].el.scrollIntoView({{block: 'center'}});
                return true;
            """)
            if not result:
                return False
            target = self.page.ele("css:[data-autoks-target='true']", timeout=2)
            if not target:
                return False
            try:
                target.click()
            except Exception:
                target.click(by_js=True)
            return True
        except Exception as e:
            logger.debug(f"点击文本元素失败 {texts}: {e}")
            return False

    def _click_product_match(self, terms: list[str]) -> bool:
        """在已打开的商品列表/弹窗中点击目标商品。"""
        terms_json = json.dumps([t for t in terms if t], ensure_ascii=False)
        if terms_json == "[]":
            return False
        try:
            marked = self.page.run_js(f"""
                const terms = {terms_json};
                const visible = el => {{
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                }};
                const scope = document.querySelector(
                    '[role="dialog"], .ant-modal, [class*="drawer"], [class*="popup"]'
                ) || document;
                const nodes = [...scope.querySelectorAll(
                    '[role="option"], tr, li, [class*="product"], [class*="goods"], [class*="item"], [class*="card"]'
                )].filter(visible).filter(el => {{
                    const text = (el.innerText || '').trim();
                    return text && terms.some(t => text.includes(t));
                }}).sort((a, b) => {{
                    const ar = a.getBoundingClientRect(), br = b.getBoundingClientRect();
                    return ar.width * ar.height - br.width * br.height;
                }});
                if (!nodes.length) return false;
                const target = nodes[0].closest(
                    '[role="option"], tr, li, button, [role="button"], [class*="product"], [class*="goods"], [class*="item"], [class*="card"]'
                ) || nodes[0];
                target.setAttribute('data-autoks-product', 'true');
                target.scrollIntoView({{block: 'center'}});
                return true;
            """)
            if not marked:
                return False
            target = self.page.ele("css:[data-autoks-product='true']", timeout=2)
            if not target:
                return False
            try:
                target.click()
            except Exception:
                target.click(by_js=True)
            return True
        except Exception as e:
            logger.debug(f"点击商品搜索结果失败: {e}")
            return False

    def _is_product_attached(self, terms: list[str]) -> bool:
        """确认作者服务区域已显示目标商品或明确的关联成功提示。"""
        terms_json = json.dumps([t for t in terms if t], ensure_ascii=False)
        try:
            return bool(self.page.run_js(f"""
                const terms = {terms_json};
                const visible = el => {{
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                }};
                const success = [...document.querySelectorAll('div, span')]
                    .filter(visible)
                    .some(el => /已关联|挂载成功|关联完成/.test((el.innerText || '').trim()));
                if (success) return true;
                const labels = [...document.querySelectorAll('div, span, label')]
                    .filter(visible)
                    .filter(el => (el.innerText || '').trim() === '作者服务');
                return labels.some(label => {{
                    let el = label.parentElement;
                    for (let i = 0; el && i < 5; i++, el = el.parentElement) {{
                        const r = el.getBoundingClientRect();
                        const text = (el.innerText || '').trim();
                        if (r.height < 260 && terms.some(t => text.includes(t))) return true;
                    }}
                    return false;
                }});
            """))
        except Exception:
            return False

    def _click_dialog_confirm(self) -> bool:
        """仅点击商品弹窗内的确认按钮，避免误点发布页其它"添加"按钮。"""
        try:
            marked = self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                };
                const dialog = [...document.querySelectorAll(
                    '[role="dialog"], .ant-modal, [class*="drawer"], [class*="popup"]'
                )].filter(visible).at(-1);
                if (!dialog) return false;
                const labels = ['确认关联', '确定', '确认', '添加'];
                const buttons = [...dialog.querySelectorAll('button, [role="button"]')]
                    .filter(visible)
                    .filter(el => labels.includes((el.innerText || '').trim()));
                if (!buttons.length) return false;
                buttons[0].setAttribute('data-autoks-dialog-confirm', 'true');
                return true;
            """)
            if not marked:
                return False
            button = self.page.ele("css:[data-autoks-dialog-confirm='true']", timeout=2)
            if not button:
                return False
            try:
                button.click()
            except Exception:
                button.click(by_js=True)
            return True
        except Exception:
            return False

    def _click_publish(self) -> dict:
        """点击发布按钮并检测结果。"""
        # 检查验证码
        self._check_captcha()

        try:
            click_result = self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden' && r.bottom > 0;
                };
                const candidates = [...document.querySelectorAll('button, [role="button"], div')]
                    .filter(el => ['发布', '发布视频'].includes((el.innerText || '').trim()))
                    .filter(visible)
                    .filter(el => !el.disabled && el.getAttribute('aria-disabled') !== 'true')
                    .sort((a, b) => b.getBoundingClientRect().bottom - a.getBoundingClientRect().bottom);
                if (!candidates.length) {
                    const disabled = [...document.querySelectorAll('button, [role="button"], div')]
                        .find(el => ['发布', '发布视频'].includes((el.innerText || '').trim()) && visible(el));
                    return disabled ? 'disabled' : 'not_found';
                }
                document.querySelectorAll('[data-autoks-submit]').forEach(
                    el => el.removeAttribute('data-autoks-submit')
                );
                candidates[0].setAttribute('data-autoks-submit', 'true');
                candidates[0].scrollIntoView({block: 'center'});
                return 'marked';
            """)
        except Exception as e:
            logger.warning(f"通过 JS 点击发布按钮失败: {e}")
            click_result = "not_found"

        if click_result != "marked":
            validation = self._get_visible_validation_message()
            if click_result == "disabled":
                message = validation or "发布按钮不可用，请检查页面必填项"
            else:
                message = validation or "找不到页面底部的发布按钮"
            return {
                "success": False, "status": "failed", "message": message,
                "keep_browser": True,
            }

        try:
            submit_btn = self.page.ele("css:[data-autoks-submit='true']", timeout=2)
            if not submit_btn:
                raise PublishError("已定位发布按钮，但无法获取按钮元素")
            logger.info(f"准备点击页面底部发布按钮: {getattr(submit_btn, 'text', '')}")
            try:
                submit_btn.click()
            except Exception:
                submit_btn.click(by_js=True)
        except Exception as e:
            return {
                "success": False, "status": "failed",
                "message": f"点击页面底部发布按钮失败: {e}",
                "keep_browser": True,
            }

        logger.info("已点击页面底部发布按钮")
        time.sleep(3)

        # 处理弹窗
        self._handle_dialogs()

        # 等待结果
        return self._wait_publish_result(timeout=60)

    def _handle_dialogs(self):
        """处理发布过程中的弹窗。"""
        selectors = [
            "xpath://button[normalize-space(.)='确认发布']",
            "xpath://button[normalize-space(.)='确认']",
            S.DIALOG_CONFIRM,
            "css:.ant-modal button.ant-btn-primary",
        ]
        for selector in selectors:
            try:
                confirm = self.page.ele(selector, timeout=1)
                if confirm:
                    self._check_captcha()
                    confirm.click()
                    time.sleep(1)
                    return
            except Exception:
                continue

    def _wait_publish_result(self, timeout: int = 60) -> dict:
        """等待发布结果。"""
        start = time.time()

        while time.time() - start < timeout:
            self._check_captcha()

            validation = self._get_visible_validation_message()
            if validation:
                return {
                    "success": False, "status": "failed", "message": validation,
                    "keep_browser": True,
                }

            # 成功标识
            for sel in [
                "xpath://*[contains(normalize-space(.),'发布成功')]",
                "xpath://*[contains(normalize-space(.),'作品发布成功')]",
                S.PUBLISH_SUCCESS,
                "css:[class*=toast-success]",
            ]:
                try:
                    el = self.page.ele(sel, timeout=1)
                    if el:
                        return {"success": True, "status": "success", "message": "视频发布成功！"}
                except Exception:
                    pass

            # 失败标识
            for sel in [
                "xpath://*[contains(normalize-space(.),'发布失败')]",
                "xpath://*[contains(normalize-space(.),'发布异常')]",
                S.PUBLISH_FAIL,
                "css:[class*=toast-error]",
            ]:
                try:
                    el = self.page.ele(sel, timeout=1)
                    if el:
                        return {"success": False, "status": "failed", "message": f"发布失败: {el.text}"}
                except Exception:
                    pass

            # URL 跳转（发布成功后通常跳转到作品管理页）
            url = self.page.url
            if "/publish" not in url and "cp.kuaishou.com" in url:
                return {"success": True, "status": "success", "message": "页面已跳转，视频已发布"}

            time.sleep(2)

        page_state = self._get_page_state_summary()
        message = "发布结果无法确认，浏览器将保持打开，请在页面中检查"
        if page_state:
            message += f"（页面提示: {page_state}）"
        return {
            "success": False, "status": "result_unknown", "message": message,
            "keep_browser": True,
        }

    def _get_visible_validation_message(self) -> str:
        """获取页面上可见的必填校验或发布错误提示。"""
        try:
            return self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                };
                const keywords = ['必填', '请选择', '请填写', '不能为空', '发布失败',
                                  '上传失败', '违规', '错误', '失败'];
                const selectors = [
                    '[class*="error"]', '[class*="invalid"]',
                    '[class*="message"]', '[class*="toast"]', '[role="alert"]'
                ];
                for (const el of document.querySelectorAll(selectors.join(','))) {
                    const text = (el.innerText || '').trim();
                    if (visible(el) && text && keywords.some(k => text.includes(k))) {
                        return text.slice(0, 300);
                    }
                }
                return '';
            """) or ""
        except Exception:
            return ""

    def _get_page_state_summary(self) -> str:
        """获取结果未知时的页面可见提示，便于定位页面变化。"""
        try:
            return self.page.run_js("""
                const visible = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
                           s.visibility !== 'hidden';
                };
                const texts = [...document.querySelectorAll('[role="alert"], [class*="toast"], [class*="message"]')]
                    .filter(visible).map(el => (el.innerText || '').trim()).filter(Boolean);
                return [...new Set(texts)].join(' | ').slice(0, 300);
            """) or ""
        except Exception:
            return ""

    def _check_captcha(self):
        """检查验证码/人机验证。"""
        try:
            captcha = self.page.ele(S.CAPTCHA, timeout=1)
            if captcha:
                raise PublishError("检测到验证码/人机验证，需要人工处理")
        except PublishError:
            raise
        except Exception:
            pass

    def _record_result(self, result: dict, video_path: str, title: str,
                       description: str, product_id: str = None):
        """记录发布结果到数据库。"""
        status = result["status"]
        if status == "success":
            db.update_task_status(self._task_id, "success")
            db.finish_attempt(self._attempt_id, "success")
            db.add_publish_log(
                self.account_id, video_path, title, description, product_id, status=1
            )
        elif status == "result_unknown":
            db.update_task_status(self._task_id, "result_unknown", result["message"])
            db.finish_attempt(
                self._attempt_id, "result_unknown", error_msg=result["message"]
            )
        else:
            db.update_task_status(self._task_id, "failed", result["message"])
            db.finish_attempt(self._attempt_id, "failed", error_msg=result["message"])
            db.add_publish_log(
                self.account_id, video_path, title, description, product_id,
                status=0, error_msg=result["message"]
            )

    def _handle_error(self, error: PublishError, video_path, title, description,
                      product_id: str = None) -> dict:
        """处理发布异常。"""
        msg = str(error)
        logger.exception(f"发布失败: {msg}")

        if self._task_id:
            db.update_task_status(self._task_id, "failed", msg)
        if self._attempt_id:
            db.finish_attempt(self._attempt_id, "failed", error_msg=msg)
        db.add_publish_log(
            self.account_id, video_path, title, description, product_id,
            status=0, error_msg=msg
        )

        result = {"success": False, "status": "failed", "message": msg}
        if getattr(error, "keep_browser", False):
            result["keep_browser"] = True
        return result
