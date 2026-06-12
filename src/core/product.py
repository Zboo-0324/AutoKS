"""
商品管理模块
支持自有商品（快手小店）和联盟商品（好物联盟）的管理。
"""

from loguru import logger
from src.utils import database as db


def add_product(source: str, product_id: str = None,
                product_name: str = None, product_link: str = None,
                product_image: str = None, price: str = None,
                commission: str = None, command_text: str = None,
                sales_info: str = None, praise_rate: str = None) -> int:
    """
    添加商品。

    Args:
        source: 'own'=自有商品, 'alliance'=联盟商品
        product_id: 商品 ID
        product_name: 商品名称
        product_link: 商品链接
        product_image: 商品图片路径
        price: 价格
        commission: 佣金比例（联盟商品）
        command_text: 原始口令文本
        sales_info: 销量信息（如"已售1700+"）
        praise_rate: 好评率（如"98%好评"）

    Returns:
        商品 ID
    """
    conn = db.get_connection()
    from datetime import datetime
    now = datetime.now().isoformat()
    cursor = conn.execute(
        """INSERT INTO products (source, product_id, product_name,
           product_link, product_image, price, commission, status, created_at,
           command_text, sales_info, praise_rate)
           VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)""",
        (source, product_id, product_name, product_link,
         product_image, price, commission, now, command_text, sales_info, praise_rate)
    )
    conn.commit()
    product_row_id = cursor.lastrowid
    logger.info(f"商品已添加: {product_name} (ID={product_row_id})")
    return product_row_id


def get_products(source: str = None) -> list[dict]:
    """获取商品列表。"""
    conn = db.get_connection()
    conditions = []
    params = []

    if source:
        conditions.append("source=?")
        params.append(source)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = conn.execute(
        f"SELECT * FROM products {where} ORDER BY created_at DESC", params
    ).fetchall()
    return [dict(r) for r in rows]


def get_product(product_id: int) -> dict | None:
    """获取单个商品。"""
    conn = db.get_connection()
    row = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    return dict(row) if row else None


def update_product(product_id: int, **kwargs):
    """更新商品信息。"""
    conn = db.get_connection()
    allowed = {"product_name", "product_link", "product_image", "price",
               "commission", "status", "product_id"}
    updates = []
    params = []
    for key, value in kwargs.items():
        if key in allowed:
            updates.append(f"{key}=?")
            params.append(value)

    if not updates:
        return

    params.append(product_id)
    conn.execute(f"UPDATE products SET {', '.join(updates)} WHERE id=?", params)
    conn.commit()


def delete_product(product_id: int):
    """删除商品。"""
    conn = db.get_connection()
    conn.execute("DELETE FROM products WHERE id=?", (product_id,))
    conn.commit()
    logger.info(f"商品 {product_id} 已删除")


def search_products(keyword: str) -> list[dict]:
    """搜索商品。"""
    conn = db.get_connection()
    conditions = ["(product_name LIKE ? OR product_id LIKE ?)"]
    params = [f"%{keyword}%", f"%{keyword}%"]

    where = f"WHERE {' AND '.join(conditions)}"
    rows = conn.execute(
        f"SELECT * FROM products {where} ORDER BY created_at DESC", params
    ).fetchall()
    return [dict(r) for r in rows]


def import_products_from_list(source: str, items: list[dict]) -> int:
    """
    批量导入商品。

    Args:
        source: 商品来源
        items: [{"name": ..., "id": ..., "link": ..., "price": ..., "commission": ...}, ...]

    Returns:
        成功导入数量
    """
    count = 0
    for item in items:
        try:
            add_product(
                source=source,
                product_id=item.get("id"),
                product_name=item.get("name"),
                product_link=item.get("link"),
                price=item.get("price"),
                commission=item.get("commission"),
            )
            count += 1
        except Exception as e:
            logger.warning(f"导入商品失败: {e}")
    return count
