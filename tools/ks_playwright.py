"""
传说AI 浏览器自动化 - Playwright版本

使用Playwright实现快手电商自动化操作
需要安装: pip install playwright && playwright install chromium
"""

import os
import json
import time
import random
import urllib.parse
from typing import Optional, Dict, List


class KuaishouAutomation:
    """快手电商浏览器自动化"""

    def __init__(self, platform_dir: str):
        self.platform_dir = platform_dir
        self.cookies = {}
        self.browser = None
        self.context = None
        self.page = None
        self._pw = None

        self._load_cookies()

    def _load_cookies(self):
        """加载Cookie"""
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
                            self.cookies[name.strip()] = val.strip()

        print(f"[+] Loaded {len(self.cookies)} cookies")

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
                    '--no-sandbox',
                ]
            )

            # 创建上下文
            self.context = self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                locale='zh-CN',
                timezone_id='Asia/Shanghai',
            )

            # 注入指纹伪装
            self._inject_fingerprint()

            # 注入Cookie
            self._inject_cookies()

            # 创建页面
            self.page = self.context.new_page()

            print("[+] Browser started")
            return True

        except ImportError:
            print("[!] playwright not installed")
            print("    Run: pip install playwright && playwright install chromium")
            return False
        except Exception as e:
            print(f"[!] Start error: {e}")
            return False

    def _inject_fingerprint(self):
        """注入指纹伪装"""
        js = """
        // 隐藏WebDriver
        Object.defineProperty(navigator, 'webdriver', {get: () => false});

        // 覆盖navigator属性
        Object.defineProperty(navigator, 'platform', {get: () => 'Win32'});
        Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
        Object.defineProperty(navigator, 'hardwareConcurrency', {get: () => 8});
        Object.defineProperty(navigator, 'deviceMemory', {get: () => 16});

        // Canvas指纹噪声
        const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
        HTMLCanvasElement.prototype.toDataURL = function(type) {
            const ctx = this.getContext('2d');
            if (ctx) {
                const imageData = ctx.getImageData(0, 0, this.width, this.height);
                for (let i = 0; i < imageData.data.length; i += 4) {
                    imageData.data[i] = imageData.data[i] ^ 1;
                }
                ctx.putImageData(imageData, 0, 0);
            }
            return origToDataURL.apply(this, arguments);
        };

        // WebGL指纹伪装
        const origGetParameter = WebGLRenderingContext.prototype.getParameter;
        WebGLRenderingContext.prototype.getParameter = function(parameter) {
            if (parameter === 37445) return 'Google Inc. (NVIDIA)';
            if (parameter === 37446) return 'ANGLE (NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0)';
            return origGetParameter.apply(this, arguments);
        };

        // 隐藏自动化特征
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
        """
        self.context.add_init_script(js)

    def _inject_cookies(self):
        """注入Cookie"""
        cookie_list = []

        # 快手创作者平台Cookie
        for name in ['userId', 'bUserId', 'did', 'kuaishou.web.cp.api_st',
                      'kuaishou.web.cp.api_ph', 'kwfv1']:
            if name in self.cookies:
                cookie_list.append({
                    'name': name,
                    'value': self.cookies[name],
                    'domain': '.kuaishou.com',
                    'path': '/',
                })

        # 快手小店Cookie
        for name in ['_did', 'did', 'bUserId', 'userId', 'kuaishou.shop.b_st',
                      'kuaishou.shop.b_ph', 'merchantSessionKey', 'merchantSellerId', 'sid']:
            if name in self.cookies:
                cookie_list.append({
                    'name': name,
                    'value': self.cookies[name],
                    'domain': '.kwaixiaodian.com',
                    'path': '/',
                })

        if cookie_list:
            self.context.add_cookies(cookie_list)
            print(f"[+] Injected {len(cookie_list)} cookies")

    def navigate(self, url: str, wait_until: str = 'networkidle'):
        """导航到URL"""
        print(f"[*] Navigating to: {url}")
        self.page.goto(url, wait_until=wait_until)
        time.sleep(1)

    def click(self, selector: str, timeout: int = 10000):
        """点击元素"""
        print(f"[*] Clicking: {selector}")
        self.page.click(selector, timeout=timeout)

    def fill(self, selector: str, value: str):
        """填写输入框"""
        print(f"[*] Filling: {selector}")
        self.page.fill(selector, value)

    def type_text(self, selector: str, text: str, delay: int = 50):
        """模拟打字"""
        print(f"[*] Typing: {selector}")
        self.page.type(selector, text, delay=delay)

    def wait_for(self, selector: str, timeout: int = 10000):
        """等待元素出现"""
        print(f"[*] Waiting for: {selector}")
        self.page.wait_for_selector(selector, timeout=timeout)

    def screenshot(self, name: str = 'screenshot'):
        """截图"""
        path = f'{name}_{int(time.time())}.png'
        self.page.screenshot(path=path)
        print(f"[+] Screenshot: {path}")

    def get_text(self, selector: str) -> str:
        """获取元素文本"""
        try:
            return self.page.text_content(selector) or ''
        except:
            return ''

    def execute_js(self, script: str):
        """执行JavaScript"""
        return self.page.evaluate(script)

    # ============================================================
    # 业务功能
    # ============================================================

    def login_kuaishou(self) -> bool:
        """登录快手创作者平台"""
        print("\n=== 登录快手创作者平台 ===")

        self.navigate('https://cp.kuaishou.com/profile')
        time.sleep(2)

        # 检查是否已登录
        try:
            # 如果能获取到用户信息，说明已登录
            user_info = self.get_text('.user-name, .username, [class*="userName"]')
            if user_info:
                print(f"[+] 已登录: {user_info}")
                return True
        except:
            pass

        print("[!] 未登录或Cookie已过期")
        return False

    def login_kwaixiaodian(self) -> bool:
        """登录快手小店"""
        print("\n=== 登录快手小店 ===")

        self.navigate('https://s.kwaixiaodian.com')
        time.sleep(2)

        # 检查是否已登录
        try:
            url = self.page.url
            if 'login' in url:
                print("[!] 未登录，需要重新登录")
                return False
            else:
                print("[+] 已登录快手小店")
                return True
        except:
            return False

    def get_video_list(self) -> List[Dict]:
        """获取视频列表"""
        print("\n=== 获取视频列表 ===")

        self.navigate('https://cp.kuaishou.com/profile')
        time.sleep(2)

        videos = []
        try:
            # 等待视频列表加载
            self.wait_for('.video-list, .video-item, [class*="video"]')

            # 获取视频元素
            video_elements = self.page.query_selector_all('.video-item, [class*="videoItem"]')

            for elem in video_elements[:10]:  # 最多获取10个
                try:
                    title = elem.query_selector('.title, .video-title, [class*="title"]')
                    title_text = title.text_content() if title else 'N/A'

                    videos.append({
                        'title': title_text.strip(),
                        'element': elem,
                    })
                except:
                    continue

            print(f"[+] 找到 {len(videos)} 个视频")
            return videos

        except Exception as e:
            print(f"[!] 获取视频列表失败: {e}")
            return []

    def add_product_to_cart(self, product_link: str) -> bool:
        """添加商品到小黄车"""
        print(f"\n=== 添加商品到小黄车 ===")
        print(f"商品链接: {product_link[:50]}...")

        try:
            # 导航到商品管理页面
            self.navigate('https://s.kwaixiaodian.com/zone/les/bp')
            time.sleep(2)

            # 点击"添加商品"按钮
            try:
                self.click('button:has-text("添加商品"), [class*="addProduct"]')
                time.sleep(1)
            except:
                print("[!] 未找到添加商品按钮")
                return False

            # 输入商品链接
            try:
                self.fill('input[placeholder*="商品"], input[placeholder*="链接"], input[type="text"]', product_link)
                time.sleep(1)
            except:
                print("[!] 未找到输入框")
                return False

            # 点击搜索
            try:
                self.click('button:has-text("搜索"), button:has-text("查询")')
                time.sleep(2)
            except:
                print("[!] 未找到搜索按钮")

            # 选择商品
            try:
                self.click('.product-item:first-child, .goods-item:first-child')
                time.sleep(1)
            except:
                print("[!] 未找到商品项")

            # 确认添加
            try:
                self.click('button:has-text("确认"), button:has-text("添加"), button:has-text("确定")')
                time.sleep(1)
                print("[+] 商品添加成功")
                return True
            except:
                print("[!] 未找到确认按钮")
                return False

        except Exception as e:
            print(f"[!] 添加商品失败: {e}")
            return False

    def batch_add_products(self, product_links: List[str]) -> Dict:
        """批量添加商品"""
        print(f"\n=== 批量添加 {len(product_links)} 个商品 ===")

        results = {
            'success': 0,
            'failed': 0,
            'errors': [],
        }

        for i, link in enumerate(product_links, 1):
            print(f"\n[{i}/{len(product_links)}] 处理商品...")

            if self.add_product_to_cart(link):
                results['success'] += 1
            else:
                results['failed'] += 1
                results['errors'].append(link)

            # 随机延迟
            delay = random.uniform(2, 5)
            print(f"[*] 等待 {delay:.1f} 秒...")
            time.sleep(delay)

        print(f"\n=== 批量添加完成 ===")
        print(f"成功: {results['success']}")
        print(f"失败: {results['failed']}")
        if results['errors']:
            print(f"失败列表: {results['errors']}")

        return results

    def publish_video_with_product(self, video_url: str, title: str, product_link: str = None) -> bool:
        """发布视频并关联商品"""
        print(f"\n=== 发布视频 ===")
        print(f"标题: {title}")

        try:
            # 导航到发布页面
            self.navigate('https://cp.kuaishou.com')
            time.sleep(2)

            # 点击发布按钮
            try:
                self.click('button:has-text("发布"), [class*="publish"]')
                time.sleep(1)
            except:
                print("[!] 未找到发布按钮")
                return False

            # 填写标题
            try:
                self.fill('input[placeholder*="标题"], textarea[placeholder*="标题"]', title)
                time.sleep(0.5)
            except:
                print("[!] 未找到标题输入框")

            # 关联商品
            if product_link:
                try:
                    self.click('button:has-text("添加商品"), [class*="addProduct"]')
                    time.sleep(1)
                    self.fill('input[placeholder*="商品"]', product_link)
                    self.click('button:has-text("确认")')
                    time.sleep(1)
                except:
                    print("[!] 关联商品失败")

            # 发布
            try:
                self.click('button:has-text("发布"), button:has-text("确认发布")')
                time.sleep(3)
                print("[+] 视频发布成功")
                return True
            except:
                print("[!] 发布失败")
                return False

        except Exception as e:
            print(f"[!] 发布视频失败: {e}")
            return False

    def close(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.close()
        if self._pw:
            self._pw.stop()
        print("[+] 浏览器已关闭")


# ============================================================
# 使用示例
# ============================================================

def main():
    """主函数"""

    # 平台目录
    platform_dir = 'e:/KS/Demo/Platform/302ad279c8607a2b17e3d89987513950'

    # 创建自动化实例
    auto = KuaishouAutomation(platform_dir)

    try:
        # 启动浏览器
        if not auto.start(headless=False):
            return

        # 登录
        auto.login_kuaishou()
        auto.login_kwaixiaodian()

        # 获取视频列表
        videos = auto.get_video_list()

        # 添加商品到小黄车
        # auto.add_product_to_cart('https://item.kwaixiaodian.com/xxx')

        # 批量添加
        # products = [
        #     'https://item.kwaixiaodian.com/product1',
        #     'https://item.kwaixiaodian.com/product2',
        # ]
        # auto.batch_add_products(products)

        # 发布视频
        # auto.publish_video_with_product(
        #     video_url='video.mp4',
        #     title='测试视频',
        #     product_link='https://item.kwaixiaodian.com/xxx'
        # )

        # 截图
        auto.screenshot('final')

        # 等待用户操作
        input("\n按回车键关闭浏览器...")

    finally:
        auto.close()


if __name__ == '__main__':
    main()
