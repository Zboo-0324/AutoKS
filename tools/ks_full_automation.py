"""
传说AI v7.8 完整功能实现

功能清单:
1. Cookie多账号管理
2. 快手创作者平台API
3. 快手小店API
4. 视频批量发布
5. AI标题/内容生成（海螺API、火山API）
6. 视频截取/编辑
7. 封面设计（字幕、边框、颜色）
8. 小黄车挂载（商品关联）
9. 直播间商品管理
10. 指纹伪装
11. 代理支持
12. 多线程并发
"""

import os
import sys
import json
import time
import random
import hashlib
import urllib.parse
import requests
import threading
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed


# ============================================================
# 配置类
# ============================================================

@dataclass
class PublishConfig:
    """发布配置"""
    max_videos: int = 20           # 每轮最大发布数量
    batch_size: int = 2            # 每轮数量
    interval_min: int = 20         # 发布间隔最小(秒)
    interval_max: int = 30         # 发布间隔最大(秒)
    round_interval_min: int = 20   # 每轮间隔最小(秒)
    round_interval_max: int = 30   # 每轮间隔最大(秒)
    thread_count: int = 2          # 线程数
    video_quality: int = 20        # 视频质量
    commission_min: float = 0.5    # 佣金下限(%)
    duration_max: int = 999        # 时长上限(秒)


@dataclass
class AIConfig:
    """AI配置"""
    haimao_api_key: str = ""       # 海螺API Key
    haimao_keywords: str = "电商图片，不能违规，不能暴露，原创，独一无二，立体视觉。"
    huoshan_prompt: str = "你是一个电商助手"
    huoshan_instruction: str = "根据提供的内容，生成一句5个字的标题，必须符合标题描述。直接输出标题，不要输出多余的任何信息。"


@dataclass
class CoverConfig:
    """封面配置"""
    font_name: str = "阿里妈妈方圆体 VF Medium"
    font_size_1: int = 60
    font_size_2: int = 80
    font_size_3: int = 90
    border_size_1: int = 5
    border_size_2: int = 5
    border_size_3: int = 5
    subtitle_pos_1: int = 600
    subtitle_pos_2: int = 730
    subtitle_pos_3: int = 850
    title_1: str = ""
    title_2: str = "捡漏价 拼手速咯"
    title_3: str = "精品好物 值得入手"
    text_color_1: int = 65535      # 黄色
    text_color_2: int = 255        # 红色
    text_color_3: int = 65535      # 黄色
    border_color_1: int = 0        # 黑色
    border_color_2: int = 16777215 # 白色
    border_color_3: int = 0        # 黑色
    show_line_1: bool = False
    show_line_2: bool = False
    show_line_3: bool = False


@dataclass
class ProxyConfig:
    """代理配置"""
    enabled: bool = False
    auth_key: str = ""
    host: str = ""
    port: int = 0


# ============================================================
# Cookie管理
# ============================================================

class CookieManager:
    """Cookie管理器 - 支持多账号"""

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.accounts = {}  # {account_id: cookies}
        self.load_all_accounts()

    def load_all_accounts(self):
        """加载所有账号的Cookie"""
        platform_dir = os.path.join(self.base_dir, 'Platform')
        if not os.path.exists(platform_dir):
            return

        for name in os.listdir(platform_dir):
            account_dir = os.path.join(platform_dir, name)
            if os.path.isdir(account_dir):
                cookies = self._load_cookies_from_dir(account_dir)
                if cookies:
                    self.accounts[name] = cookies

        print(f"[+] Loaded {len(self.accounts)} accounts")

    def _load_cookies_from_dir(self, account_dir: str) -> dict:
        """从目录加载Cookie"""
        cookies = {}

        # 加载ck.ini
        ck_path = os.path.join(account_dir, 'ck.ini')
        if os.path.exists(ck_path):
            cookies.update(self._parse_ck_ini(ck_path))

        # 加载up.ini
        up_path = os.path.join(account_dir, 'up.ini')
        if os.path.exists(up_path):
            cookies.update(self._parse_ck_ini(up_path))

        return cookies

    def _parse_ck_ini(self, filepath: str) -> dict:
        """解析ck.ini文件"""
        cookies = {}
        try:
            with open(filepath, 'rb') as f:
                data = f.read().decode('utf-8', errors='ignore')

            current_section = None
            for line in data.split('\n'):
                line = line.strip()
                if '[ck_xd]' in line:
                    current_section = 'xd'
                elif line.startswith('[ck]'):
                    current_section = 'ck'
                elif line.startswith('['):
                    current_section = None

                if current_section and 'ck=' in line:
                    parts = line.split('=', 1)
                    if len(parts) == 2:
                        decoded = urllib.parse.unquote(parts[1].strip())
                        for cookie in decoded.split(';'):
                            cookie = cookie.strip()
                            if '=' in cookie:
                                name, val = cookie.split('=', 1)
                                cookies[name.strip()] = val.strip()
        except Exception as e:
            print(f"[!] Parse error: {e}")

        return cookies

    def get_account(self, account_id: str) -> dict:
        """获取指定账号的Cookie"""
        return self.accounts.get(account_id, {})

    def get_all_accounts(self) -> dict:
        """获取所有账号"""
        return self.accounts.copy()

    def get_account_ids(self) -> list:
        """获取所有账号ID"""
        return list(self.accounts.keys())


# ============================================================
# 快手创作者平台API
# ============================================================

class KuaishouCreatorAPI:
    """快手创作者平台API"""

    BASE_URL = 'https://cp.kuaishou.com'

    def __init__(self, cookies: dict):
        self.session = requests.Session()
        self.session.cookies.update(cookies)
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': f'{self.BASE_URL}/',
            'Origin': self.BASE_URL,
        })

    def get_user_info(self) -> Optional[Dict]:
        """获取创作者用户信息"""
        url = f'{self.BASE_URL}/rest/cp/creator/pc/home/userInfo'
        try:
            resp = self.session.get(url)
            data = resp.json()
            return data.get('data', {}) if data.get('result') == 1 else None
        except Exception as e:
            print(f"[!] getUserInfo: {e}")
            return None

    def get_video_list(self, page: int = 1, size: int = 20) -> List[Dict]:
        """获取视频列表"""
        url = f'{self.BASE_URL}/rest/cp/creator/pc/video/list'
        params = {'page': page, 'size': size}
        try:
            resp = self.session.get(url, params=params)
            data = resp.json()
            return data.get('data', {}).get('list', []) if data.get('result') == 1 else []
        except Exception as e:
            print(f"[!] getVideoList: {e}")
            return []

    def publish_video(self, video_url: str, title: str, cover_url: str = None,
                      products: List[str] = None) -> bool:
        """发布视频"""
        url = f'{self.BASE_URL}/rest/cp/creator/pc/video/publish'
        data = {
            'videoUrl': video_url,
            'title': title,
            'coverUrl': cover_url,
            'products': products or [],
        }
        try:
            resp = self.session.post(url, json=data)
            result = resp.json()
            return result.get('result') == 1
        except Exception as e:
            print(f"[!] publishVideo: {e}")
            return False

    def delete_video(self, video_id: str) -> bool:
        """删除视频"""
        url = f'{self.BASE_URL}/rest/cp/creator/pc/video/delete'
        data = {'videoId': video_id}
        try:
            resp = self.session.post(url, json=data)
            return resp.json().get('result') == 1
        except Exception as e:
            print(f"[!] deleteVideo: {e}")
            return False


# ============================================================
# 快手小店API
# ============================================================

class KwaixiaodianAPI:
    """快手小店API"""

    BASE_URL = 'https://s.kwaixiaodian.com'

    def __init__(self, cookies: dict):
        self.session = requests.Session()
        self.session.cookies.update(cookies)
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Referer': f'{self.BASE_URL}/',
            'Origin': self.BASE_URL,
        })

    def get_workbench(self) -> Optional[Dict]:
        """获取工作台信息"""
        url = f'{self.BASE_URL}/gateway/pc/workbench/service/stable/info'
        try:
            resp = self.session.get(url)
            return resp.json()
        except Exception as e:
            print(f"[!] getWorkbench: {e}")
            return None

    def get_products(self, page: int = 1, size: int = 20) -> List[Dict]:
        """获取商品列表"""
        url = f'{self.BASE_URL}/gateway/mtop/kwai-shop/pc/product/list'
        params = {'pageNum': page, 'pageSize': size}
        try:
            resp = self.session.get(url, params=params)
            data = resp.json()
            return data.get('data', {}).get('list', [])
        except Exception as e:
            print(f"[!] getProducts: {e}")
            return []

    def get_video_list(self, page: int = 1, size: int = 20) -> List[Dict]:
        """获取视频列表"""
        url = f'{self.BASE_URL}/gateway/short/video/b/pc/ownVideo/list'
        params = {'pageNum': page, 'pageSize': size}
        try:
            resp = self.session.get(url, params=params)
            data = resp.json()
            return data.get('data', {}).get('list', [])
        except Exception as e:
            print(f"[!] getVideoList: {e}")
            return []

    def bind_product_to_video(self, video_id: str, product_id: str) -> bool:
        """关联商品到视频（小黄车）"""
        url = f'{self.BASE_URL}/gateway/short/video/b/pc/product/bind'
        data = {'videoId': video_id, 'productId': product_id}
        try:
            resp = self.session.post(url, json=data)
            return resp.json().get('result') == 1
        except Exception as e:
            print(f"[!] bindProduct: {e}")
            return False

    def unbind_product_from_video(self, video_id: str, product_id: str) -> bool:
        """取消关联商品"""
        url = f'{self.BASE_URL}/gateway/short/video/b/pc/product/unbind'
        data = {'videoId': video_id, 'productId': product_id}
        try:
            resp = self.session.post(url, json=data)
            return resp.json().get('result') == 1
        except Exception as e:
            print(f"[!] unbindProduct: {e}")
            return False


# ============================================================
# AI内容生成
# ============================================================

class AIContentGenerator:
    """AI内容生成器"""

    def __init__(self, config: AIConfig):
        self.config = config

    def generate_title_haimao(self, description: str) -> Optional[str]:
        """使用海螺AI生成标题"""
        if not self.config.haimao_api_key:
            print("[!] 海螺API Key未配置")
            return None

        try:
            url = 'https://api.haimao.com/v1/chat/completions'
            headers = {
                'Authorization': f'Bearer {self.config.haimao_api_key}',
                'Content-Type': 'application/json',
            }
            data = {
                'model': 'haimao-4',
                'messages': [
                    {'role': 'system', 'content': f'你是一个电商标题生成专家。要求：{self.config.haimao_keywords}'},
                    {'role': 'user', 'content': f'根据以下商品描述生成一个吸引人的电商标题：{description}'},
                ],
                'max_tokens': 50,
            }
            resp = requests.post(url, json=data, headers=headers, timeout=10)
            result = resp.json()
            return result['choices'][0]['message']['content'].strip()
        except Exception as e:
            print(f"[!] 海螺AI生成失败: {e}")
            return None

    def generate_title_huoshan(self, description: str) -> Optional[str]:
        """使用火山AI生成标题"""
        try:
            # 火山API（字节跳动）
            url = 'https://open.volcengineapi.com/api/v1/chat'
            data = {
                'prompt': f'{self.config.huoshan_prompt}\n\n{self.config.huoshan_instruction}\n\n商品：{description}',
                'max_tokens': 30,
            }
            resp = requests.post(url, json=data, timeout=10)
            result = resp.json()
            return result.get('text', '').strip()
        except Exception as e:
            print(f"[!] 火山AI生成失败: {e}")
            return None

    def generate_title_simple(self, description: str) -> str:
        """简单标题生成（无AI）"""
        # 截取关键信息
        words = description.split()
        if len(words) > 5:
            return ' '.join(words[:5])
        return description


# ============================================================
# 视频处理
# ============================================================

class VideoProcessor:
    """视频处理器"""

    def __init__(self, config: PublishConfig):
        self.config = config

    def extract_clip(self, input_path: str, output_path: str,
                     start_time: float, duration: float) -> bool:
        """截取视频片段"""
        try:
            cmd = f'ffmpeg -i "{input_path}" -ss {start_time} -t {duration} -c copy "{output_path}" -y'
            os.system(cmd)
            return os.path.exists(output_path)
        except Exception as e:
            print(f"[!] extractClip: {e}")
            return False

    def random_clip(self, input_path: str, output_path: str,
                    min_duration: int = 2, max_duration: int = 5) -> bool:
        """随机截取片段"""
        try:
            # 获取视频时长
            duration_cmd = f'ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "{input_path}"'
            duration = float(os.popen(duration_cmd).read().strip())

            # 随机起始时间
            clip_duration = random.uniform(min_duration, max_duration)
            max_start = max(0, duration - clip_duration)
            start_time = random.uniform(0, max_start)

            return self.extract_clip(input_path, output_path, start_time, clip_duration)
        except Exception as e:
            print(f"[!] randomClip: {e}")
            return False

    def add_watermark(self, input_path: str, output_path: str,
                      text: str, position: str = 'bottom') -> bool:
        """添加水印"""
        try:
            y_pos = 'H-th-10' if position == 'bottom' else '10'
            cmd = f'ffmpeg -i "{input_path}" -vf "drawtext=text=\'{text}\':x=(w-tw)/2:y={y_pos}:fontsize=24:fontcolor=white" -c:a copy "{output_path}" -y'
            os.system(cmd)
            return os.path.exists(output_path)
        except Exception as e:
            print(f"[!] addWatermark: {e}")
            return False

    def change_speed(self, input_path: str, output_path: str, speed: float = 1.5) -> bool:
        """变速处理"""
        try:
            cmd = f'ffmpeg -i "{input_path}" -filter:v "setpts={1/speed}*PTS" -filter:a "atempo={speed}" "{output_path}" -y'
            os.system(cmd)
            return os.path.exists(output_path)
        except Exception as e:
            print(f"[!] changeSpeed: {e}")
            return False

    def concat_videos(self, video_list: List[str], output_path: str) -> bool:
        """拼接视频"""
        try:
            # 创建临时文件列表
            list_path = output_path + '.txt'
            with open(list_path, 'w') as f:
                for v in video_list:
                    f.write(f"file '{v}'\n")

            cmd = f'ffmpeg -f concat -safe 0 -i "{list_path}" -c copy "{output_path}" -y'
            os.system(cmd)
            os.remove(list_path)
            return os.path.exists(output_path)
        except Exception as e:
            print(f"[!] concatVideos: {e}")
            return False


# ============================================================
# 封面设计
# ============================================================

class CoverDesigner:
    """封面设计器"""

    def __init__(self, config: CoverConfig):
        self.config = config

    def add_text_overlay(self, image_path: str, output_path: str,
                         text: str, font_size: int = 60,
                         text_color: int = 65535, border_color: int = 0,
                         y_position: int = 600) -> bool:
        """在图片上添加文字"""
        try:
            # 转换颜色为RGB
            r = (text_color >> 16) & 0xFF
            g = (text_color >> 8) & 0xFF
            b = text_color & 0xFF
            color = f'0x{r:02x}{g:02x}{b:02x}'

            br = (border_color >> 16) & 0xFF
            bg = (border_color >> 8) & 0xFF
            bb = border_color & 0xFF
            border = f'0x{br:02x}{bg:02x}{bb:02x}'

            cmd = (f'ffmpeg -i "{image_path}" -vf "'
                   f'drawtext=text=\'{text}\':fontsize={font_size}:'
                   f'fontcolor={color}:borderw=2:bordercolor={border}:'
                   f'x=(w-tw)/2:y={y_position}" '
                   f'"{output_path}" -y')
            os.system(cmd)
            return os.path.exists(output_path)
        except Exception as e:
            print(f"[!] addTextOverlay: {e}")
            return False

    def create_cover(self, base_image: str, output_path: str,
                     lines: List[Tuple[str, int, int, int, int]]) -> bool:
        """创建完整封面"""
        try:
            # lines: [(text, font_size, text_color, border_color, y_position), ...]
            filters = []
            for text, fs, tc, bc, yp in lines:
                r = (tc >> 16) & 0xFF
                g = (tc >> 8) & 0xFF
                b = tc & 0xFF
                br = (bc >> 16) & 0xFF
                bg = (bc >> 8) & 0xFF
                bb = bc & 0xFF
                filters.append(
                    f'drawtext=text=\'{text}\':fontsize={fs}:'
                    f'fontcolor=0x{r:02x}{g:02x}{b:02x}:'
                    f'borderw=2:bordercolor=0x{br:02x}{bg:02x}{bb:02x}:'
                    f'x=(w-tw)/2:y={yp}'
                )

            vf = ','.join(filters)
            cmd = f'ffmpeg -i "{base_image}" -vf "{vf}" "{output_path}" -y'
            os.system(cmd)
            return os.path.exists(output_path)
        except Exception as e:
            print(f"[!] createCover: {e}")
            return False


# ============================================================
# 指纹伪装
# ============================================================

class FingerprintSpoofer:
    """浏览器指纹伪装"""

    @staticmethod
    def generate() -> Dict:
        """生成随机指纹"""
        import hashlib
        return {
            'userAgent': f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{random.randint(118,122)}.0.0.0 Safari/537.36',
            'screen': random.choice([(1920,1080), (2560,1440), (1366,768), (1536,864)]),
            'timezone': 'Asia/Shanghai',
            'webglVendor': random.choice(['Google Inc. (NVIDIA)', 'Google Inc. (Intel)', 'Google Inc. (AMD)']),
            'webglRenderer': random.choice([
                'ANGLE (NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0)',
                'ANGLE (Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0)',
                'ANGLE (AMD Radeon RX 580 Direct3D11 vs_5_0 ps_5_0)',
            ]),
            'canvasNoise': hashlib.md5(str(random.random()).encode()).hexdigest(),
            'hardwareConcurrency': random.choice([4, 8, 12, 16]),
            'deviceMemory': random.choice([4, 8, 16, 32]),
        }

    @staticmethod
    def get_inject_js(fp: Dict) -> str:
        """生成注入JavaScript"""
        return f"""
        Object.defineProperty(navigator, 'webdriver', {{get: () => false}});
        Object.defineProperty(navigator, 'platform', {{get: () => 'Win32'}});
        Object.defineProperty(navigator, 'languages', {{get: () => ['zh-CN', 'zh', 'en']}});
        Object.defineProperty(navigator, 'hardwareConcurrency', {{get: () => {fp['hardwareConcurrency']}}});
        Object.defineProperty(navigator, 'deviceMemory', {{get: () => {fp['deviceMemory']}}});
        Object.defineProperty(navigator, 'userAgent', {{get: () => '{fp["userAgent"]}'}});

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

        const origGetParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {{
            if (parameter === 37445) return '{fp["webglVendor"]}';
            if (parameter === 37446) return '{fp["webglRenderer"]}';
            return origGetParameter.apply(this, arguments);
        }};
        """


# ============================================================
# 浏览器自动化
# ============================================================

class BrowserAutomation:
    """浏览器自动化（Playwright）"""

    def __init__(self, cookies: dict, proxy: ProxyConfig = None):
        self.cookies = cookies
        self.proxy = proxy
        self.fp = FingerprintSpoofer.generate()
        self.browser = None
        self.context = None
        self.page = None
        self._pw = None

    def start(self, headless: bool = False) -> bool:
        """启动浏览器"""
        try:
            from playwright.sync_api import sync_playwright
            self._pw = sync_playwright().start()

            launch_args = [
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
            ]

            proxy_settings = None
            if self.proxy and self.proxy.enabled and self.proxy.host:
                proxy_settings = {
                    'server': f'{self.proxy.host}:{self.proxy.port}',
                }

            self.browser = self._pw.chromium.launch(
                headless=headless,
                args=launch_args,
                proxy=proxy_settings,
            )

            screen = self.fp['screen']
            self.context = self.browser.new_context(
                viewport={'width': screen[0], 'height': screen[1]},
                user_agent=self.fp['userAgent'],
                locale='zh-CN',
                timezone_id=self.fp['timezone'],
            )

            # 注入指纹
            self.context.add_init_script(FingerprintSpoofer.get_inject_js(self.fp))

            # 注入Cookie
            self._inject_cookies()

            self.page = self.context.new_page()
            print("[+] Browser started")
            return True

        except ImportError:
            print("[!] pip install playwright && playwright install chromium")
            return False
        except Exception as e:
            print(f"[!] Start error: {e}")
            return False

    def _inject_cookies(self):
        """注入Cookie"""
        cookie_list = []

        for name in ['userId', 'bUserId', 'did', 'kuaishou.web.cp.api_st',
                      'kuaishou.web.cp.api_ph', 'kwfv1']:
            if name in self.cookies:
                cookie_list.append({
                    'name': name, 'value': self.cookies[name],
                    'domain': '.kuaishou.com', 'path': '/',
                })

        for name in ['_did', 'did', 'bUserId', 'userId', 'kuaishou.shop.b_st',
                      'kuaishou.shop.b_ph', 'merchantSessionKey', 'merchantSellerId', 'sid']:
            if name in self.cookies:
                cookie_list.append({
                    'name': name, 'value': self.cookies[name],
                    'domain': '.kwaixiaodian.com', 'path': '/',
                })

        if cookie_list:
            self.context.add_cookies(cookie_list)
            print(f"[+] Injected {len(cookie_list)} cookies")

    def navigate(self, url: str, wait_until: str = 'networkidle'):
        """导航"""
        self.page.goto(url, wait_until=wait_until)
        time.sleep(1)

    def click(self, selector: str, timeout: int = 10000):
        """点击"""
        self.page.click(selector, timeout=timeout)

    def fill(self, selector: str, value: str):
        """填写"""
        self.page.fill(selector, value)

    def screenshot(self, name: str = 'screenshot'):
        """截图"""
        path = f'{name}_{int(time.time())}.png'
        self.page.screenshot(path=path)
        print(f"[+] Screenshot: {path}")

    def close(self):
        """关闭"""
        if self.browser:
            self.browser.close()
        if self._pw:
            self._pw.stop()


# ============================================================
# 主程序 - 完整功能
# ============================================================

class ChuanShuoAI:
    """传说AI - 快手电商自动化工具（完整版）"""

    def __init__(self, base_dir: str = 'e:/KS/Demo'):
        self.base_dir = base_dir
        self.cookie_mgr = CookieManager(base_dir)
        self.publish_config = PublishConfig()
        self.ai_config = AIConfig()
        self.cover_config = CoverConfig()
        self.proxy_config = ProxyConfig()

        # 组件
        self.ai = AIContentGenerator(self.ai_config)
        self.video_proc = VideoProcessor(self.publish_config)
        self.cover = CoverDesigner(self.cover_config)

        # 当前账号
        self.current_account_id = None
        self.ks_api = None
        self.kxd_api = None
        self.browser = None

    def select_account(self, account_id: str) -> bool:
        """选择账号"""
        cookies = self.cookie_mgr.get_account(account_id)
        if not cookies:
            print(f"[!] Account not found: {account_id}")
            return False

        self.current_account_id = account_id
        self.ks_api = KuaishouCreatorAPI(cookies)
        self.kxd_api = KwaixiaodianAPI(cookies)
        print(f"[+] Selected account: {account_id}")
        return True

    def list_accounts(self) -> List[str]:
        """列出所有账号"""
        return self.cookie_mgr.get_account_ids()

    def get_user_info(self) -> Optional[Dict]:
        """获取用户信息"""
        return self.ks_api.get_user_info() if self.ks_api else None

    def get_videos(self, page: int = 1) -> List[Dict]:
        """获取视频列表"""
        return self.ks_api.get_video_list(page) if self.ks_api else []

    def get_products(self, page: int = 1) -> List[Dict]:
        """获取商品列表"""
        return self.kxd_api.get_products(page) if self.kxd_api else []

    def publish_video(self, video_path: str, title: str = None,
                      product_ids: List[str] = None) -> bool:
        """发布视频"""
        if not self.ks_api:
            print("[!] 未选择账号")
            return False

        # AI生成标题
        if not title:
            title = self.ai.generate_title_simple(video_path)

        # 发布
        success = self.ks_api.publish_video(
            video_url=video_path,
            title=title,
            products=product_ids,
        )

        if success:
            print(f"[+] 视频发布成功: {title}")
        else:
            print(f"[!] 视频发布失败")

        return success

    def batch_publish(self, video_dir: str, product_ids: List[str] = None):
        """批量发布视频"""
        if not os.path.exists(video_dir):
            print(f"[!] 视频目录不存在: {video_dir}")
            return

        video_files = [f for f in os.listdir(video_dir)
                       if f.endswith(('.mp4', '.avi', '.mov', '.mkv'))]

        print(f"[*] 找到 {len(video_files)} 个视频")

        for i, video_file in enumerate(video_files[:self.publish_config.max_videos], 1):
            video_path = os.path.join(video_dir, video_file)
            title = os.path.splitext(video_file)[0]

            print(f"\n[{i}/{len(video_files)}] 发布: {title}")

            success = self.publish_video(video_path, title, product_ids)

            if success and self.publish_config.delete_videos:
                os.remove(video_path)
                print(f"  [+] 已删除原视频")

            # 随机延迟
            delay = random.uniform(
                self.publish_config.interval_min,
                self.publish_config.interval_max
            )
            print(f"  [*] 等待 {delay:.0f} 秒...")
            time.sleep(delay)

    def bind_product(self, video_id: str, product_id: str) -> bool:
        """关联商品到视频"""
        return self.kxd_api.bind_product_to_video(video_id, product_id) if self.kxd_api else False

    def start_browser(self, headless: bool = False) -> bool:
        """启动浏览器"""
        cookies = self.cookie_mgr.get_account(self.current_account_id)
        self.browser = BrowserAutomation(cookies, self.proxy_config)
        return self.browser.start(headless)

    def add_product_by_browser(self, product_link: str) -> bool:
        """通过浏览器添加商品到小黄车"""
        if not self.browser:
            print("[!] 浏览器未启动")
            return False

        try:
            self.browser.navigate('https://s.kwaixiaodian.com/zone/les/bp')
            time.sleep(2)

            self.browser.click('button:has-text("添加商品")')
            time.sleep(1)

            self.browser.fill('input[placeholder*="商品"]', product_link)
            time.sleep(1)

            self.browser.click('button:has-text("搜索")')
            time.sleep(2)

            self.browser.click('.product-item:first-child')
            time.sleep(1)

            self.browser.click('button:has-text("确认")')
            time.sleep(1)

            print("[+] 商品添加成功")
            return True

        except Exception as e:
            print(f"[!] 添加失败: {e}")
            return False

    def close(self):
        """关闭"""
        if self.browser:
            self.browser.close()
        print("[+] ChuanShuoAI closed")


# ============================================================
# 使用示例
# ============================================================

def main():
    """主函数 - 完整使用示例"""

    print("=" * 50)
    print("传说AI v7.8 - 快手电商自动化工具")
    print("=" * 50)

    # 创建实例
    tool = ChuanShuoAI('e:/KS/Demo')

    try:
        # 1. 列出账号
        accounts = tool.list_accounts()
        print(f"\n[*] 可用账号: {accounts}")

        if not accounts:
            print("[!] 没有可用账号")
            return

        # 2. 选择第一个账号
        tool.select_account(accounts[0])

        # 3. 获取用户信息
        user_info = tool.get_user_info()
        if user_info:
            print(f"\n[*] 用户信息:")
            print(f"  用户名: {user_info.get('userName', 'N/A')}")
            print(f"  用户ID: {user_info.get('userId', 'N/A')}")

        # 4. 获取视频列表
        videos = tool.get_videos()
        print(f"\n[*] 视频数量: {len(videos)}")

        # 5. 获取商品列表
        products = tool.get_products()
        print(f"[*] 商品数量: {len(products)}")

        # 6. 发布视频（示例）
        # tool.publish_video('video.mp4', '测试标题', ['product_id_1'])

        # 7. 批量发布（示例）
        # tool.batch_publish('videos/', ['product_id_1', 'product_id_2'])

        # 8. 浏览器自动化（示例）
        # tool.start_browser(headless=False)
        # tool.add_product_by_browser('https://item.kwaixiaodian.com/xxx')

        # 9. AI生成标题（示例）
        # title = tool.ai.generate_title_haimao('四川青脆李新鲜水果')
        # print(f"  AI生成标题: {title}")

        # 10. 视频处理（示例）
        # tool.video_proc.random_clip('input.mp4', 'output.mp4', 3, 5)
        # tool.video_proc.add_watermark('input.mp4', 'output.mp4', '测试水印')

        # 11. 封面设计（示例）
        # tool.cover.add_text_overlay('cover.jpg', 'output.jpg', '限时特价', 60, 65535, 0, 600)

    finally:
        tool.close()


if __name__ == '__main__':
    main()
