"""
安全模块
提供 Windows DPAPI 加密/解密、日志脱敏和敏感信息保护。
"""

import os
import re
import json
import ctypes
import ctypes.wintypes
from pathlib import Path
from loguru import logger

# 敏感字段关键词，用于日志脱敏
_SENSITIVE_KEYWORDS = [
    "cookie", "cookies", "token", "authorization", "api_key", "apikey",
    "password", "secret", "credential", "session", "dpapi",
]

# 脱敏正则模式
_PATTERNS = [
    # 匹配 Cookie 值
    (re.compile(r'(cookie[s]?["\s:=]+)[^\s;,}]+', re.IGNORECASE), r'\1***REDACTED***'),
    # 匹配 Authorization 头
    (re.compile(r'(authorization["\s:=]+)[^\s;,}]+', re.IGNORECASE), r'\1***REDACTED***'),
    # 匹配 Bearer token
    (re.compile(r'(bearer\s+)[^\s;,}]+', re.IGNORECASE), r'\1***REDACTED***'),
    # 匹配 API Key
    (re.compile(r'(api[_-]?key["\s:=]+)[^\s;,}]+', re.IGNORECASE), r'\1***REDACTED***'),
]


class DPAPI:
    """Windows DPAPI 加密/解密封装。"""

    _CRYPTPROTECT_UI_FORBIDDEN = 0x01

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", ctypes.wintypes.DWORD),
                     ("pbData", ctypes.POINTER(ctypes.c_char))]

    @staticmethod
    def _create_blob(data: bytes):
        blob = DPAPI.DATA_BLOB()
        blob.cbData = len(data)
        blob.pbData = ctypes.create_string_buffer(data, len(data))
        return blob

    @staticmethod
    def encrypt(plaintext: str) -> bytes:
        """使用 DPAPI 加密字符串，返回密文字节。"""
        data = plaintext.encode("utf-8")
        input_blob = DPAPI._create_blob(data)
        output_blob = DPAPI.DATA_BLOB()

        if ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(input_blob),
            None,
            None,
            None,
            None,
            DPAPI._CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(output_blob),
        ):
            encrypted = ctypes.string_at(output_blob.pbData, output_blob.cbData)
            ctypes.windll.kernel32.LocalFree(output_blob.pbData)
            return encrypted
        else:
            raise OSError(f"DPAPI 加密失败，错误码: {ctypes.GetLastError()}")

    @staticmethod
    def decrypt(ciphertext: bytes) -> str:
        """使用 DPAPI 解密密文字节，返回明文字符串。"""
        input_blob = DPAPI._create_blob(ciphertext)
        output_blob = DPAPI.DATA_BLOB()

        if ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(input_blob),
            None,
            None,
            None,
            None,
            DPAPI._CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(output_blob),
        ):
            decrypted = ctypes.string_at(output_blob.pbData, output_blob.cbData)
            ctypes.windll.kernel32.LocalFree(output_blob.pbData)
            return decrypted.decode("utf-8")
        else:
            raise OSError(f"DPAPI 解密失败，错误码: {ctypes.GetLastError()}")


def encrypt_cookies(cookies: list[dict]) -> bytes:
    """将 cookies 列表加密为字节，用于数据库存储。"""
    json_str = json.dumps(cookies, ensure_ascii=False)
    return DPAPI.encrypt(json_str)


def decrypt_cookies(encrypted: bytes) -> list[dict]:
    """从加密字节解密 cookies 列表。"""
    json_str = DPAPI.decrypt(encrypted)
    return json.loads(json_str)


def encrypt_text(plaintext: str) -> bytes:
    """加密任意文本。"""
    return DPAPI.encrypt(plaintext)


def decrypt_text(ciphertext: bytes) -> str:
    """解密任意文本。"""
    return DPAPI.decrypt(ciphertext)


def redact_message(message: str) -> str:
    """对日志消息进行脱敏处理。"""
    result = message
    for pattern, replacement in _PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def setup_log_security():
    """保留接口兼容，实际脱敏已在 logger sink 中实现。"""
    pass


def get_data_dir() -> Path:
    """获取数据目录路径。"""
    data_dir = Path(__file__).resolve().parent.parent.parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_accounts_dir() -> Path:
    """获取账号数据目录路径。"""
    accounts_dir = get_data_dir() / "accounts"
    accounts_dir.mkdir(parents=True, exist_ok=True)
    return accounts_dir


def get_account_profile_dir(account_id: int) -> Path:
    """获取指定账号的浏览器 Profile 目录。"""
    profile_dir = get_accounts_dir() / f"account_{account_id}"
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir


def set_file_permissions(path: Path):
    """设置文件/目录的本地访问权限（仅当前用户可读写）。"""
    # Windows 上使用 icacls 限制权限
    try:
        username = os.environ.get("USERNAME", "")
        if username:
            os.system(f'icacls "{path}" /inheritance:r /grant:r "{username}:(OI)(CI)F" /Q')
    except Exception as e:
        logger.warning(f"设置文件权限失败: {e}")
