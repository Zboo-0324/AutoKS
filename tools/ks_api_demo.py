"""
传说AI 功能演示 - 纯API版本（无需Playwright）

演示如何使用存储的Cookie调用快手电商API
"""

import os
import json
import urllib.parse
import requests


def load_cookies(platform_dir: str) -> dict:
    """从ck.ini加载Cookie"""
    cookies = {}
    ck_path = os.path.join(platform_dir, 'ck.ini')

    if not os.path.exists(ck_path):
        print(f"[!] ck.ini not found: {ck_path}")
        return cookies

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
                        cookies[name.strip()] = val.strip()

    return cookies


def demo_kuaishou_api(cookies: dict):
    """演示快手创作者平台API"""
    print("\n=== 快手创作者平台API ===")

    session = requests.Session()
    session.cookies.update(cookies)
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/json',
        'Referer': 'https://cp.kuaishou.com/',
    })

    # 获取用户信息
    print("\n[1] 获取用户信息...")
    try:
        resp = session.get('https://cp.kuaishou.com/rest/cp/creator/pc/home/userInfo')
        data = resp.json()
        if data.get('result') == 1:
            user = data.get('data', {})
            print(f"  用户名: {user.get('userName', 'N/A')}")
            print(f"  用户ID: {user.get('userId', 'N/A')}")
            print(f"  粉丝数: {user.get('fansCount', 'N/A')}")
            print(f"  作品数: {user.get('workCount', 'N/A')}")
        else:
            print(f"  失败: {data.get('error_msg', 'Unknown error')}")
    except Exception as e:
        print(f"  错误: {e}")


def demo_kwaixiaodian_api(cookies: dict):
    """演示快手小店API"""
    print("\n=== 快手小店API ===")

    session = requests.Session()
    session.cookies.update(cookies)
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/json',
        'Referer': 'https://s.kwaixiaodian.com/',
    })

    # 获取工作台信息
    print("\n[1] 获取工作台信息...")
    try:
        resp = session.get('https://s.kwaixiaodian.com/gateway/pc/workbench/service/stable/info')
        data = resp.json()
        print(f"  响应: {json.dumps(data, ensure_ascii=False, indent=2)[:500]}")
    except Exception as e:
        print(f"  错误: {e}")

    # 获取视频列表
    print("\n[2] 获取视频列表...")
    try:
        resp = session.get('https://s.kwaixiaodian.com/gateway/short/video/b/pc/ownVideo/list', params={'pageNum': 1, 'pageSize': 10})
        data = resp.json()
        print(f"  响应: {json.dumps(data, ensure_ascii=False, indent=2)[:500]}")
    except Exception as e:
        print(f"  错误: {e}")


def demo_fingerprint():
    """演示指纹伪装参数"""
    print("\n=== 指纹伪装参数 ===")

    import random
    import hashlib

    fingerprint = {
        'userAgent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'screen': {'width': 1920, 'height': 1080},
        'timezone': 'Asia/Shanghai',
        'webglVendor': 'Google Inc. (NVIDIA)',
        'webglRenderer': 'ANGLE (NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0)',
        'canvasNoise': hashlib.md5(str(random.random()).encode()).hexdigest(),
        'hardwareConcurrency': 8,
        'deviceMemory': 16,
        'platform': 'Win32',
        'languages': ['zh-CN', 'zh', 'en'],
        'webdriver': False,
    }

    for key, value in fingerprint.items():
        print(f"  {key}: {value}")


def demo_cookie_info(cookies: dict):
    """显示Cookie信息"""
    print("\n=== Cookie信息 ===")

    important_keys = [
        'userId', 'bUserId', 'did',
        'kuaishou.web.cp.api_st', 'kuaishou.web.cp.api_ph',
        'kuaishou.shop.b_st', 'kuaishou.shop.b_ph',
        'merchantSessionKey', 'merchantSellerId', 'sid',
    ]

    for key in important_keys:
        value = cookies.get(key, 'N/A')
        if len(value) > 40:
            value = value[:40] + '...'
        print(f"  {key}: {value}")


def main():
    """主函数"""
    print("=" * 50)
    print("传说AI v7.8 功能演示")
    print("=" * 50)

    # 平台目录
    platform_dir = 'e:/KS/Demo/Platform/302ad279c8607a2b17e3d89987513950'

    # 加载Cookie
    print("\n[*] 加载Cookie...")
    cookies = load_cookies(platform_dir)
    print(f"[+] 加载了 {len(cookies)} 个Cookie")

    if not cookies:
        print("[!] 没有找到Cookie，请检查平台目录")
        return

    # 演示各项功能
    demo_cookie_info(cookies)
    demo_fingerprint()
    demo_kuaishou_api(cookies)
    demo_kwaixiaodian_api(cookies)

    print("\n" + "=" * 50)
    print("演示完成")
    print("=" * 50)


if __name__ == '__main__':
    main()
