"""
快手商品分享口令解析模块
========================
解析快手商品分享口令，提取商品名称、价格、销量、好评率等结构化信息。

示例口令：
【顺丰】狼蛛F87键机械键盘三模便携电脑游戏办公游戏机械键盘 ￥88 好物推荐，已售1700+，98%好评，手慢无。长按复制此条消息，打开【快手】查看商品详情 😈蜃气晨昏平稳感动鼻头
"""

import re
from dataclasses import dataclass
from loguru import logger


@dataclass
class ParsedCommand:
    """解析后的口令信息。"""
    product_name: str       # 商品名称
    price: str              # 价格（如 "88"）
    sales_info: str         # 销量信息（如 "已售1700+"）
    praise_rate: str        # 好评率（如 "98%好评"）
    raw_text: str           # 原始口令文本
    command_code: str       # 口令码（末尾随机字符）

    def to_dict(self) -> dict:
        return {
            "product_name": self.product_name,
            "price": self.price,
            "sales_info": self.sales_info,
            "praise_rate": self.praise_rate,
            "raw_text": self.raw_text,
            "command_code": self.command_code,
        }


def parse_kuaishou_command(text: str) -> ParsedCommand | None:
    """
    解析快手商品分享口令。

    Args:
        text: 口令文本（支持包含换行符的完整口令）

    Returns:
        ParsedCommand 或 None（解析失败时）
    """
    if not text or not text.strip():
        return None

    text = text.strip()

    # 提取【】中的商品名称
    name_match = re.search(r'【[^】]+】(.+?)(?:\s+￥|\s*，|\s*。)', text)
    product_name = name_match.group(1).strip() if name_match else ""

    # 如果没匹配到【】内的内容，尝试其他方式
    if not product_name:
        # 尝试匹配到价格前的内容
        name_match2 = re.search(r'】(.+?)(?:\s+￥)', text)
        if name_match2:
            product_name = name_match2.group(1).strip()

    # 提取价格（￥数字）
    price_match = re.search(r'￥(\d+(?:\.\d+)?)', text)
    price = price_match.group(1) if price_match else ""

    # 提取销量信息（已售xxx+）
    sales_match = re.search(r'已售(\d+\+?)', text)
    sales_info = f"已售{sales_match.group(1)}" if sales_match else ""

    # 提取好评率（xx%好评）
    praise_match = re.search(r'(\d+%好评)', text)
    praise_rate = praise_match.group(1) if praise_match else ""

    # 提取口令码（最后一段非中文、非标点的字符）
    # 通常在"查看商品详情"之后
    code_match = re.search(r'查看商品详情\s*(.+?)$', text)
    command_code = code_match.group(1).strip() if code_match else ""

    # 清理口令码中的 emoji
    if command_code:
        # 移除 emoji 和空白，只保留字母数字和特殊符号
        command_code = re.sub(r'[\U00010000-\U0010ffff\s]', '', command_code).strip()

    # 基本校验：至少要有商品名称或价格
    if not product_name and not price:
        logger.warning(f"口令解析失败，无法提取有效信息: {text[:80]}...")
        return None

    parsed = ParsedCommand(
        product_name=product_name,
        price=price,
        sales_info=sales_info,
        praise_rate=praise_rate,
        raw_text=text,
        command_code=command_code,
    )

    logger.info(f"口令解析成功: {parsed.product_name} ￥{parsed.price}")
    return parsed


def parse_multiple_commands(text: str) -> list[ParsedCommand]:
    """
    解析多条口令（支持批量粘贴）。

    口令之间以换行分隔，或以"【"作为新口令的开始标记。
    """
    results = []

    # 按换行分割，过滤空行
    lines = [line.strip() for line in text.split('\n') if line.strip()]

    # 如果每行都是一条完整口令
    for line in lines:
        parsed = parse_kuaishou_command(line)
        if parsed:
            results.append(parsed)

    # 如果没有解析出来，尝试把整个文本当作一条口令
    if not results:
        parsed = parse_kuaishou_command(text)
        if parsed:
            results.append(parsed)

    return results
