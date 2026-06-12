"""
传说AI v7.8 功能复现 - 快手电商自动化工具

功能:
1. Cookie登录管理
2. 快手创作者平台API
3. 快手小店API
4. 浏览器自动化（小黄车挂载）
5. 视频管理
6. 指纹伪装
"""

import os
import json
import time
import random
import hashlib
import urllib.parse
import requests
from typing import Optional, Dict, List


# ============================================================
# 1. Cookie管理模块
# ============================================================

class CookieManager:
    """Cookie管理器 - 从ck.ini读取和管理Cookie"""

    def __init__(self, platform_dir: str):
        self.platform_dir = platform_dir
        self.cookies = {}
        self.load_cookies()

    def load_cookies(self):
        """从ck.ini加载Cookie"""
        ck_path = os.path.join(self.platform_dir, 'ck.ini')
        if not os.path.exists(ck_path):
            print(f"[!] ck.ini not found: {ck_path}")
            return

        with open(ck_path, 'rb') as f:
            data = f.read().decode('utf-8', errors='ignore')

        current_section = None
        for line in data.split('\n'):
            line = line.strip()
            if '[ck_xd]' in line:
                current_section = 'xd'
                continue
            elif line.startswith('[ck]'):
                current_section = 'ck'
                continue
            elif line.startswith('['):
                current_section = None
                continue

            if current_section and 'ck=' in line:
                parts = line.split('=', 1)
                if len(parts) == 2:
                    decoded = urllib.parse.unquote(parts[1].strip())
                    for cookie in decoded.split(';'):
                        cookie = cookie.strip()
                        if '=' in cookie:
                            name, val = cookie.split('=', 1)
                            self.cookies[name.strip()] = val.strip()

        print(f"[+] Loaded {len(self.cookies)} cookies")

    def get_dict(self) -> Dict[str, str]:
        """返回Cookie字典"""
        return self.cookies.copy()

    def get_string(self) -> str:
        """返回Cookie字符串"""
        return '; '.join(f'{k}={v}' for k, v in self.cookies.items())

    def get(self, name: str) -> Optional[str]:
        """获取指定Cookie"""
        return self.cookies.get(name)

    def set(self, name: str, value: str):
        """设置Cookie"""
        self.cookies[name] = value


# ============================================================
# 2. 快手API模块
# ============================================================

class KuaishouAPI:
    """快手创作者平台API"""

    BASE_URL = 'https://cp.kuaishou.com'

    def __init__(self, cookie_manager: CookieManager):
        self.cm = cookie_manager
        self.session = requests.Session()
        self._update_session()

    def _update_session(self):
        """更新Session的Cookie和Headers"""
        self.session.cookies.update(self.cm.get_dict())
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': 'https://cp.kuaishou.com/',
            'Origin': 'https://cp.kuaishou.com',
        })

    def get_user_info(self) -> Optional[Dict]:
        """获取创作者用户信息"""
        url = f'{self.BASE_URL}/rest/cp/creator/pc/home/userInfo'
        try:
            resp = self.session.get(url)
            data = resp.json()
            if data.get('result') == 1:
                return data.get('data', {})
            else:
                print(f"[!] getUserInfo failed: {data}")
                return None
        except Exception as e:
            print(f"[!] getUserInfo error: {e}")
            return None

    def get_profile(self) -> Optional[Dict]:
        """获取创作者主页信息"""
        url = f'{self.BASE_URL}/profile'
        try:
            resp = self.session.get(url)
            return resp.json()
        except Exception as e:
            print(f"[!] getProfile error: {e}")
            return None


# ============================================================
# 3. 快手小店API模块
# ============================================================

class KwaixiaodianAPI:
    """快手小店API"""

    BASE_URL = 'https://s.kwaixiaodian.com'

    def __init__(self, cookie_manager: CookieManager):
        self.cm = cookie_manager
        self.session = requests.Session()
        self._update_session()

    def _update_session(self):
        """更新Session"""
        self.session.cookies.update(self.cm.get_dict())
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': 'https://s.kwaixiaodian.com/',
            'Origin': 'https://s.kwaixiaodian.com',
        })

    def get_workbench_info(self) -> Optional[Dict]:
        """获取工作台信息"""
        url = f'{self.BASE_URL}/gateway/pc/workbench/service/stable/info'
        try:
            resp = self.session.get(url)
            return resp.json()
        except Exception as e:
            print(f"[!] getWorkbenchInfo error: {e}")
            return None

    def get_video_list(self, page_num: int = 1, page_size: int = 20) -> Optional[Dict]:
        """获取视频列表"""
        url = f'{self.BASE_URL}/gateway/short/video/b/pc/ownVideo/list'
        params = {
            'pageNum': page_num,
            'pageSize': page_size,
        }
        try:
            resp = self.session.get(url, params=params)
            return resp.json()
        except Exception as e:
            print(f"[!] getVideoList error: {e}")
            return None

    def get_product_list(self, page_num: int = 1, page_size: int = 20) -> Optional[Dict]:
        """获取商品列表"""
        url = f'{self.BASE_URL}/gateway/mtop/kwai-shop/pc/product/list'
        params = {
            'pageNum': page_num,
            'pageSize': page_size,
        }
        try:
            resp = self.session.get(url, params=params)
            return resp.json()
        except Exception as e:
            print(f"[!] getProductList error: {e}")
            return None

    def add_product_to_video(self, video_id: str, product_id: str) -> Optional[Dict]:
        """关联商品到视频（小黄车挂载）"""
        url = f'{self.BASE_URL}/gateway/short/video/b/pc/product/bind'
        data = {
            'videoId': video_id,
            'productId': product_id,
        }
        try:
            resp = self.session.post(url, json=data)
            return resp.json()
        except Exception as e:
            print(f"[!] addProductToVideo error: {e}")
            return None


# ============================================================
# 4. 指纹伪装模块
# ============================================================

class FingerprintSpoofer:
    """浏览器指纹伪装器"""

    # 常见User-Agent列表
    USER_AGENTS = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0',
    ]

    # 屏幕分辨率
    SCREEN_RESOLUTIONS = [
        (1920, 1080), (2560, 1440), (1366, 768),
        (1536, 864), (1440, 900), (1280, 720),
    ]

    # 时区
    TIMEZONES = [
        'Asia/Shanghai', 'Asia/Beijing', 'Asia/Chongqing',
    ]

    # WebGL厂商
    WEBGL_VENDORS = [
        'Google Inc. (NVIDIA)', 'Google Inc. (Intel)',
        'Google Inc. (AMD)', 'Google Inc. (Microsoft)',
    ]

    # WebGL渲染器
    WEBGL_RENDERERS = [
        'ANGLE (NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0)',
        'ANGLE (Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0)',
        'ANGLE (AMD Radeon RX 580 Direct3D11 vs_5_0 ps_5_0)',
        'ANGLE (NVIDIA GeForce GTX 1660 SUPER Direct3D11 vs_5_0 ps_5_0)',
    ]

    @staticmethod
    def random_user_agent() -> str:
        return random.choice(FingerprintSpoofer.USER_AGENTS)

    @staticmethod
    def random_screen() -> tuple:
        return random.choice(FingerprintSpoofer.SCREEN_RESOLUTIONS)

    @staticmethod
    def random_timezone() -> str:
        return random.choice(FingerprintSpoofer.TIMEZONES)

    @staticmethod
    def random_webgl_vendor() -> str:
        return random.choice(FingerprintSpoofer.WEBGL_VENDORS)

    @staticmethod
    def random_webgl_renderer() -> str:
        return random.choice(FingerprintSpoofer.WEBGL_RENDERERS)

    @staticmethod
    def random_canvas_noise() -> str:
        """生成Canvas指纹噪声"""
        return hashlib.md5(str(random.random()).encode()).hexdigest()

    @staticmethod
    def random_webgl_noise() -> str:
        """生成WebGL指纹噪声"""
        return hashlib.sha256(str(random.random()).encode()).hexdigest()

    @staticmethod
    def random_audio_noise() -> float:
        """生成音频指纹噪声"""
        return random.uniform(0.0000001, 0.000001)

    @staticmethod
    def generate_fingerprint() -> Dict:
        """生成完整的浏览器指纹"""
        screen = FingerprintSpoofer.random_screen()
        return {
            'userAgent': FingerprintSpoofer.random_user_agent(),
            'screen': {'width': screen[0], 'height': screen[1]},
            'timezone': FingerprintSpoofer.random_timezone(),
            'webglVendor': FingerprintSpoofer.random_webgl_vendor(),
            'webglRenderer': FingerprintSpoofer.random_webgl_renderer(),
            'canvasNoise': FingerprintSpoofer.random_canvas_noise(),
            'webglNoise': FingerprintSpoofer.random_webgl_noise(),
            'audioNoise': FingerprintSpoofer.random_audio_noise(),
            'hardwareConcurrency': random.choice([4, 8, 12, 16]),
            'deviceMemory': random.choice([4, 8, 16, 32]),
            'platform': 'Win32',
            'languages': ['zh-CN', 'zh', 'en'],
            'cookieEnabled': True,
            'webdriver': False,
            'online': True,
        }


# ============================================================
# 5. 浏览器自动化模块
# ============================================================

class BrowserAutomation:
    """浏览器自动化 - 使用Playwright"""

    def __init__(self, cookie_manager: CookieManager):
        self.cm = cookie_manager
        self.fp = FingerprintSpoofer.generate_fingerprint()
        self.browser = None
        self.context = None
        self.page = None

    def start(self, headless: bool = False):
        """启动浏览器"""
        try:
            from playwright.sync_api import sync_playwright
            self._pw = sync_playwright().start()

            # 启动浏览器
            self.browser = self._pw.chromium.launch(
                headless=headless,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-features=IsolateOrigins,site-per-process',
                ]
            )

            # 创建上下文（带指纹伪装）
            screen = self.fp['screen']
            self.context = self.browser.new_context(
                viewport={'width': screen['width'], 'height': screen['height']},
                user_agent=self.fp['userAgent'],
                locale='zh-CN',
                timezone_id=self.fp['timezone'],
            )

            # 注入Cookie
            self._inject_cookies()

            # 注入指纹伪装脚本
            self._inject_fingerprint()

            print("[+] Browser started with fingerprint spoofing")
            return True

        except ImportError:
            print("[!] playwright not installed. Run: pip install playwright && playwright install chromium")
            return False
        except Exception as e:
            print(f"[!] Browser start error: {e}")
            return False

    def _inject_cookies(self):
        """注入Cookie到浏览器"""
        cookies = self.cm.get_dict()
        cookie_list = []

        # 快手创作者平台Cookie
        for name in ['userId', 'bUserId', 'did', 'kuaishou.web.cp.api_st',
                      'kuaishou.web.cp.api_ph', 'kwfv1']:
            if name in cookies:
                cookie_list.append({
                    'name': name,
                    'value': cookies[name],
                    'domain': '.kuaishou.com',
                    'path': '/',
                })

        # 快手小店Cookie
        for name in ['_did', 'did', 'bUserId', 'userId', 'kuaishou.shop.b_st',
                      'kuaishou.shop.b_ph', 'merchantSessionKey', 'merchantSellerId', 'sid']:
            if name in cookies:
                cookie_list.append({
                    'name': name,
                    'value': cookies[name],
                    'domain': '.kwaixiaodian.com',
                    'path': '/',
                })

        if cookie_list:
            self.context.add_cookies(cookie_list)
            print(f"[+] Injected {len(cookie_list)} cookies")

    def _inject_fingerprint(self):
        """注入指纹伪装JavaScript"""
        fp = self.fp
        js = f"""
        // 覆盖navigator属性
        Object.defineProperty(navigator, 'webdriver', {{get: () => false}});
        Object.defineProperty(navigator, 'platform', {{get: () => '{fp["platform"]}'}});
        Object.defineProperty(navigator, 'languages', {{get: () => {json.dumps(fp['languages'])}}});
        Object.defineProperty(navigator, 'cookieEnabled', {{get: () => true}});
        Object.defineProperty(navigator, 'onLine', {{get: () => true}});
        Object.defineProperty(navigator, 'hardwareConcurrency', {{get: () => {fp['hardwareConcurrency']}}});
        Object.defineProperty(navigator, 'deviceMemory', {{get: () => {fp['deviceMemory']}}});
        Object.defineProperty(navigator, 'userAgent', {{get: () => '{fp["userAgent"]}'}});

        // 覆盖屏幕属性
        Object.defineProperty(screen, 'width', {{get: () => {fp['screen']['width']}}});
        Object.defineProperty(screen, 'height', {{get: () => {fp['screen']['height']}}});
        Object.defineProperty(screen, 'availWidth', {{get: () => {fp['screen']['width']}}});
        Object.defineProperty(screen, 'availHeight', {{get: () => {fp['screen']['height'] - 40}}});

        // Canvas指纹噪声
        const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
        HTMLCanvasElement.prototype.toDataURL = function(type) {{
            const ctx = this.getContext('2d');
            if (ctx) {{
                const imageData = ctx.getImageData(0, 0, this.width, this.height);
                for (let i = 0; i < imageData.data.length; i += 4) {{
                    imageData.data[i] = imageData.data[i] ^ 1;
                }}
                ctx.putImageData(imageData, 0, 0);
            }}
            return origToDataURL.apply(this, arguments);
        }};

        // WebGL指纹伪装
        const origGetParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {{
            if (parameter === 37445) return '{fp["webglVendor"]}';
            if (parameter === 37446) return '{fp["webglRenderer"]}';
            return origGetParameter.apply(this, arguments);
        }};

        // 隐藏自动化特征
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
        """

        self.context.add_init_script(js)
        print("[+] Fingerprint spoofing injected")

    def navigate(self, url: str):
        """导航到URL"""
        if self.page is None:
            self.page = self.context.new_page()
        self.page.goto(url, wait_until='networkidle')
        print(f"[+] Navigated to: {url}")

    def click_element(self, selector: str):
        """点击元素"""
        if self.page:
            self.page.click(selector)
            print(f"[+] Clicked: {selector}")

    def set_value(self, selector: str, value: str):
        """设置输入框值"""
        if self.page:
            self.page.fill(selector, value)
            print(f"[+] Set value: {selector} = {value[:30]}...")

    def get_text(self, selector: str) -> str:
        """获取元素文本"""
        if self.page:
            return self.page.text_content(selector) or ''
        return ''

    def execute_js(self, script: str):
        """执行JavaScript"""
        if self.page:
            return self.page.evaluate(script)
        return None

    def screenshot(self, path: str = 'screenshot.png'):
        """截图"""
        if self.page:
            self.page.screenshot(path=path)
            print(f"[+] Screenshot saved: {path}")

    def close(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.close()
        if self._pw:
            self._pw.stop()
            print("[+] Browser closed")


# ============================================================
# 6. 小黄车挂载模块
# ============================================================

class ShoppingCartManager:
    """小黄车（商品橱窗）管理"""

    def __init__(self, api: KwaixiaodianAPI, browser: BrowserAutomation):
        self.api = api
        self.browser = browser

    def add_product_by_link(self, product_link: str) -> bool:
        """通过商品链接添加到小黄车"""
        print(f"[*] Adding product: {product_link[:50]}...")

        # 方法1: 通过API添加
        try:
            result = self.api.add_product_to_video('', product_link)
            if result and result.get('result') == 1:
                print("[+] Product added via API")
                return True
        except Exception as e:
            print(f"[!] API method failed: {e}")

        # 方法2: 通过浏览器自动化添加
        try:
            self.browser.navigate('https://s.kwaixiaodian.com/zone/les/bp')
            time.sleep(2)

            # 点击"添加商品"按钮
            self.browser.click_element('button:has-text("添加商品")')
            time.sleep(1)

            # 输入商品链接
            self.browser.set_value('input[placeholder*="商品链接"]', product_link)
            time.sleep(1)

            # 点击搜索/确认
            self.browser.click_element('button:has-text("搜索")')
            time.sleep(2)

            # 选择商品
            self.browser.click_element('.product-item:first-child')
            time.sleep(1)

            # 确认添加
            self.browser.click_element('button:has-text("确认")')
            time.sleep(1)

            print("[+] Product added via browser automation")
            return True

        except Exception as e:
            print(f"[!] Browser method failed: {e}")
            return False

    def add_product_to_live(self, product_id: str) -> bool:
        """添加商品到直播间小黄车"""
        print(f"[*] Adding product {product_id} to live cart...")

        try:
            self.browser.navigate('https://live.kuaishou.com')
            time.sleep(2)

            # 打开商品管理
            self.browser.click_element('[data-testid="product-manager"]')
            time.sleep(1)

            # 添加商品
            self.browser.set_value('input[placeholder*="商品ID"]', product_id)
            self.browser.click_element('button:has-text("添加")')
            time.sleep(2)

            print("[+] Product added to live cart")
            return True

        except Exception as e:
            print(f"[!] Add to live failed: {e}")
            return False

    def batch_add_products(self, product_links: List[str]) -> Dict:
        """批量添加商品"""
        results = {'success': 0, 'failed': 0, 'errors': []}

        for link in product_links:
            try:
                if self.add_product_by_link(link):
                    results['success'] += 1
                else:
                    results['failed'] += 1
                    results['errors'].append(link)
                time.sleep(random.uniform(2, 5))  # 随机延迟
            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"{link}: {e}")

        return results


# ============================================================
# 7. 视频管理模块
# ============================================================

class VideoManager:
    """视频管理"""

    def __init__(self, api: KwaixiaodianAPI, browser: BrowserAutomation):
        self.api = api
        self.browser = browser

    def get_videos(self, page: int = 1) -> List[Dict]:
        """获取视频列表"""
        result = self.api.get_video_list(page_num=page)
        if result and 'data' in result:
            return result['data'].get('list', [])
        return []

    def publish_video(self, video_path: str, title: str, products: List[str] = None) -> bool:
        """发布视频"""
        print(f"[*] Publishing video: {title}")

        try:
            self.browser.navigate('https://cp.kuaishou.com')
            time.sleep(2)

            # 上传视频
            self.browser.click_element('button:has-text("发布视频")')
            time.sleep(1)

            # 设置标题
            self.browser.set_value('input[placeholder*="标题"]', title)
            time.sleep(0.5)

            # 关联商品（小黄车）
            if products:
                for product in products:
                    self.browser.click_element('button:has-text("添加商品")')
                    time.sleep(1)
                    self.browser.set_value('input[placeholder*="商品"]', product)
                    self.browser.click_element('button:has-text("确认")')
                    time.sleep(1)

            # 发布
            self.browser.click_element('button:has-text("发布")')
            time.sleep(3)

            print("[+] Video published")
            return True

        except Exception as e:
            print(f"[!] Publish failed: {e}")
            return False

    def delete_video(self, video_id: str) -> bool:
        """删除视频"""
        print(f"[*] Deleting video: {video_id}")

        try:
            self.browser.navigate(f'https://cp.kuaishou.com/video/{video_id}')
            time.sleep(2)

            self.browser.click_element('button:has-text("删除")')
            time.sleep(1)
            self.browser.click_element('button:has-text("确认删除")')
            time.sleep(1)

            print("[+] Video deleted")
            return True

        except Exception as e:
            print(f"[!] Delete failed: {e}")
            return False


# ============================================================
# 8. 主程序
# ============================================================

class ChuanShuoAI:
    """传说AI - 快手电商自动化工具"""

    def __init__(self, platform_dir: str):
        self.platform_dir = platform_dir
        self.cm = CookieManager(platform_dir)
        self.ks_api = KuaishouAPI(self.cm)
        self.kxd_api = KwaixiaodianAPI(self.cm)
        self.browser = BrowserAutomation(self.cm)
        self.cart = ShoppingCartManager(self.kxd_api, self.browser)
        self.video = VideoManager(self.kxd_api, self.browser)

    def login(self) -> bool:
        """登录验证"""
        print("[*] Verifying login...")

        # 检查Cookie是否有效
        user_info = self.ks_api.get_user_info()
        if user_info:
            print(f"[+] Logged in as: {user_info.get('userName', 'Unknown')}")
            return True
        else:
            print("[!] Login failed - invalid cookies")
            return False

    def start_browser(self, headless: bool = False) -> bool:
        """启动浏览器"""
        return self.browser.start(headless=headless)

    def get_status(self) -> Dict:
        """获取系统状态"""
        status = {}

        # 用户信息
        user_info = self.ks_api.get_user_info()
        status['user'] = user_info

        # 工作台信息
        workbench = self.kxd_api.get_workbench_info()
        status['workbench'] = workbench

        # 视频列表
        videos = self.video.get_videos()
        status['video_count'] = len(videos)

        return status

    def run_automation(self, config: Dict):
        """运行自动化任务"""
        print("[*] Starting automation...")

        # 获取商品列表
        products = config.get('products', [])
        if not products:
            print("[!] No products configured")
            return

        # 批量添加商品到小黄车
        results = self.cart.batch_add_products(products)

        print(f"\n[*] Automation complete:")
        print(f"  Success: {results['success']}")
        print(f"  Failed: {results['failed']}")
        if results['errors']:
            print(f"  Errors: {results['errors']}")

    def close(self):
        """关闭工具"""
        self.browser.close()
        print("[+] ChuanShuoAI closed")


# ============================================================
# 9. 使用示例
# ============================================================

def main():
    """主函数 - 使用示例"""

    # 平台目录（包含Cookie数据）
    platform_dir = 'e:/KS/Demo/Platform/302ad279c8607a2b17e3d89987513950'

    # 创建工具实例
    tool = ChuanShuoAI(platform_dir)

    try:
        # 1. 登录验证
        if not tool.login():
            print("[!] Cannot proceed without valid login")
            return

        # 2. 获取状态
        print("\n=== System Status ===")
        status = tool.get_status()
        print(f"User: {status.get('user', {})}")
        print(f"Videos: {status.get('video_count', 0)}")

        # 3. 启动浏览器（可选）
        # tool.start_browser(headless=False)

        # 4. 添加商品到小黄车
        # tool.cart.add_product_by_link('https://item.kwaixiaodian.com/xxx')

        # 5. 批量添加
        # config = {
        #     'products': [
        #         'https://item.kwaixiaodian.com/product1',
        #         'https://item.kwaixiaodian.com/product2',
        #     ]
        # }
        # tool.run_automation(config)

    finally:
        tool.close()


if __name__ == '__main__':
    main()
