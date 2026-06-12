"""
数据库管理模块
提供 SQLite 数据库初始化、版本迁移和常用操作。
"""

import sqlite3
import threading
from pathlib import Path
from datetime import datetime
from loguru import logger

# 数据库文件路径
DB_DIR = Path(__file__).resolve().parent.parent.parent / "data"
DB_PATH = DB_DIR / "autoks.db"

# 当前数据库版本
DB_VERSION = 4

# 线程本地存储，保证每个线程使用独立连接
_local = threading.local()


def get_connection() -> sqlite3.Connection:
    """获取当前线程的数据库连接（懒初始化）。"""
    if not hasattr(_local, "conn") or _local.conn is None:
        DB_DIR.mkdir(parents=True, exist_ok=True)
        # 避免数据库写锁竞争时让 Qt 主线程长时间无响应。
        _local.conn = sqlite3.connect(str(DB_PATH), timeout=5)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA journal_mode=WAL")
        _local.conn.execute("PRAGMA foreign_keys=ON")
        _local.conn.execute("PRAGMA busy_timeout=5000")
    return _local.conn


def close_connection():
    """关闭当前线程的数据库连接。"""
    if hasattr(_local, "conn") and _local.conn is not None:
        _local.conn.close()
        _local.conn = None


def init_database():
    """初始化数据库：创建表、索引，执行迁移。"""
    conn = get_connection()
    cursor = conn.cursor()

    # 版本信息表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS db_meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    # 检查当前版本
    cursor.execute("SELECT value FROM db_meta WHERE key = 'version'")
    row = cursor.fetchone()
    current_version = int(row["value"]) if row else 0

    if current_version < DB_VERSION:
        _run_migrations(conn, current_version)
        logger.info(f"数据库已升级到版本 {DB_VERSION}")
    else:
        logger.debug(f"数据库版本 {current_version}，无需迁移")

    conn.commit()


def _run_migrations(conn: sqlite3.Connection, from_version: int):
    """执行数据库迁移。"""
    cursor = conn.cursor()

    if from_version < 1:
        _migration_v1(cursor)
    if from_version < 2:
        _migration_v2(cursor)
    if from_version < 3:
        _migration_v3(cursor)
    if from_version < 4:
        _migration_v4(cursor)

    # 更新版本号
    cursor.execute(
        "INSERT OR REPLACE INTO db_meta (key, value) VALUES ('version', ?)",
        (str(DB_VERSION),)
    )


def _migration_v1(cursor: sqlite3.Cursor):
    """版本 1：创建初始表结构和索引。"""
    # 账号表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            platform TEXT NOT NULL DEFAULT 'kuaishou',
            user_id TEXT,
            profile_path TEXT,
            cookies_encrypted BLOB,
            status INTEGER NOT NULL DEFAULT 1,
            login_status TEXT DEFAULT 'logged_out',
            last_verified_at TIMESTAMP,
            pending_today INTEGER DEFAULT 0,
            total_published INTEGER DEFAULT 0,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL
        )
    """)

    # 商品表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            product_id TEXT,
            product_name TEXT,
            product_link TEXT,
            product_image TEXT,
            price TEXT,
            commission TEXT,
            status INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL
        )
    """)

    # 发布记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS publish_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            video_path TEXT,
            title TEXT,
            description TEXT,
            product_id TEXT,
            status INTEGER NOT NULL DEFAULT 2,
            error_msg TEXT,
            published_at TIMESTAMP,
            FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
        )
    """)

    # 发布任务表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS publish_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id INTEGER NOT NULL,
            video_path TEXT NOT NULL,
            title TEXT,
            description TEXT,
            product_id TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            retry_count INTEGER DEFAULT 0,
            max_retries INTEGER DEFAULT 3,
            scheduled_at TIMESTAMP,
            created_at TIMESTAMP NOT NULL,
            updated_at TIMESTAMP NOT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
        )
    """)

    # 发布尝试记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS publish_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            attempt_no INTEGER NOT NULL,
            stage TEXT,
            status TEXT,
            error_code TEXT,
            error_msg TEXT,
            started_at TIMESTAMP,
            finished_at TIMESTAMP,
            FOREIGN KEY (task_id) REFERENCES publish_tasks(id) ON DELETE CASCADE
        )
    """)

    # 创建索引
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_source ON products(source)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_publish_tasks_account ON publish_tasks(account_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_publish_tasks_status ON publish_tasks(status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_publish_tasks_scheduled ON publish_tasks(scheduled_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_publish_attempts_task ON publish_attempts(task_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_publish_logs_account ON publish_logs(account_id)")

    logger.info("数据库表结构 v1 创建完成")


def _migration_v2(cursor: sqlite3.Cursor):
    """版本 2：商品表新增口令相关字段。"""
    # 检查字段是否已存在（防止重复迁移）
    cursor.execute("PRAGMA table_info(products)")
    columns = {row[1] for row in cursor.fetchall()}

    if "command_text" not in columns:
        cursor.execute("ALTER TABLE products ADD COLUMN command_text TEXT")
    if "sales_info" not in columns:
        cursor.execute("ALTER TABLE products ADD COLUMN sales_info TEXT")
    if "praise_rate" not in columns:
        cursor.execute("ALTER TABLE products ADD COLUMN praise_rate TEXT")

    logger.info("数据库表结构 v2 迁移完成（products 新增口令字段）")


def _migration_v3(cursor: sqlite3.Cursor):
    """版本 3：发布任务新增错误信息字段。"""
    cursor.execute("PRAGMA table_info(publish_tasks)")
    columns = {row[1] for row in cursor.fetchall()}

    if "error_msg" not in columns:
        cursor.execute("ALTER TABLE publish_tasks ADD COLUMN error_msg TEXT")

    logger.info("数据库表结构 v3 迁移完成（publish_tasks 新增 error_msg）")


def _migration_v4(cursor: sqlite3.Cursor):
    """版本 4：商品改为全局商品库，不再随账号删除。"""
    cursor.execute("PRAGMA foreign_keys=OFF")
    cursor.execute("DROP TABLE IF EXISTS products_v4")
    cursor.execute("""
        CREATE TABLE products_v4 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            product_id TEXT,
            product_name TEXT,
            product_link TEXT,
            product_image TEXT,
            price TEXT,
            commission TEXT,
            status INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP NOT NULL,
            command_text TEXT,
            sales_info TEXT,
            praise_rate TEXT
        )
    """)
    cursor.execute("""
        INSERT INTO products_v4 (
            id, source, product_id, product_name, product_link, product_image,
            price, commission, status, created_at, command_text, sales_info, praise_rate
        )
        SELECT
            id, source, product_id, product_name, product_link, product_image,
            price, commission, status, created_at, command_text, sales_info, praise_rate
        FROM products
    """)
    cursor.execute("DROP TABLE products")
    cursor.execute("ALTER TABLE products_v4 RENAME TO products")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_source ON products(source)")
    cursor.execute("PRAGMA foreign_keys=ON")
    logger.info("数据库表结构 v4 迁移完成（商品改为全局商品库）")


# ============ 账号操作 ============

def add_account(name: str, platform: str = "kuaishou") -> int:
    """添加账号，返回账号 ID。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    cursor = conn.execute(
        """INSERT INTO accounts (name, platform, status, login_status, created_at, updated_at)
           VALUES (?, ?, 1, 'logged_out', ?, ?)""",
        (name, platform, now, now)
    )
    conn.commit()
    return cursor.lastrowid


def update_account_cookies(account_id: int, cookies_encrypted: bytes):
    """更新账号加密后的 cookies。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        """UPDATE accounts SET cookies_encrypted=?, login_status='logged_in',
           last_verified_at=?, updated_at=? WHERE id=?""",
        (cookies_encrypted, now, now, account_id)
    )
    conn.commit()


def update_account_profile(account_id: int, profile_path: str):
    """更新账号的浏览器 Profile 路径。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "UPDATE accounts SET profile_path=?, updated_at=? WHERE id=?",
        (profile_path, now, account_id)
    )
    conn.commit()


def update_account_name(account_id: int, name: str):
    """更新账号备注名。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "UPDATE accounts SET name=?, updated_at=? WHERE id=?",
        (name, now, account_id)
    )
    conn.commit()


def update_account_status(account_id: int, login_status: str):
    """更新账号登录状态。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "UPDATE accounts SET login_status=?, updated_at=? WHERE id=?",
        (login_status, now, account_id)
    )
    conn.commit()


def update_account_user_id(account_id: int, user_id: str):
    """更新账号的快手用户 ID。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "UPDATE accounts SET user_id=?, updated_at=? WHERE id=?",
        (user_id, now, account_id)
    )
    conn.commit()


def update_account_stats(account_id: int, pending_today: int = None, total_published: int = None):
    """更新账号统计数据。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    updates = ["updated_at=?"]
    params = [now]
    if pending_today is not None:
        updates.append("pending_today=?")
        params.append(pending_today)
    if total_published is not None:
        updates.append("total_published=?")
        params.append(total_published)
    params.append(account_id)
    conn.execute(f"UPDATE accounts SET {', '.join(updates)} WHERE id=?", params)
    conn.commit()


def get_account(account_id: int) -> dict | None:
    """获取单个账号信息。"""
    conn = get_connection()
    row = conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone()
    return dict(row) if row else None


def get_all_accounts() -> list[dict]:
    """获取所有账号。"""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM accounts ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def get_account_display_name(account: dict) -> str:
    """获取适合界面展示的账号名称。"""
    name = account.get("name") or "未命名账号"
    user_id = account.get("user_id")
    if name == "新账号" and user_id:
        return f"快手用户 {user_id}"
    return name


def delete_account(account_id: int):
    """删除账号及其关联数据。"""
    conn = get_connection()
    # 先删关联数据（外键级联可能未生效）
    conn.execute("DELETE FROM publish_attempts WHERE task_id IN (SELECT id FROM publish_tasks WHERE account_id=?)", (account_id,))
    conn.execute("DELETE FROM publish_tasks WHERE account_id=?", (account_id,))
    conn.execute("DELETE FROM publish_logs WHERE account_id=?", (account_id,))
    conn.execute("DELETE FROM accounts WHERE id=?", (account_id,))
    conn.commit()
    logger.info(f"账号 {account_id} 及关联数据已删除")


# ============ 任务操作 ============

def create_task(account_id: int, video_path: str, title: str = None,
                description: str = None, product_id: str = None) -> int:
    """创建发布任务，返回任务 ID。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    cursor = conn.execute(
        """INSERT INTO publish_tasks (account_id, video_path, title, description,
           product_id, status, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)""",
        (account_id, video_path, title, description, product_id, now, now)
    )
    conn.commit()
    return cursor.lastrowid


def update_task_status(task_id: int, status: str, error_msg: str = None):
    """更新任务状态。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        "UPDATE publish_tasks SET status=?, updated_at=?, error_msg=? WHERE id=?",
        (status, now, error_msg, task_id)
    )
    conn.commit()


def get_task(task_id: int) -> dict | None:
    """获取单个任务。"""
    conn = get_connection()
    row = conn.execute("SELECT * FROM publish_tasks WHERE id=?", (task_id,)).fetchone()
    return dict(row) if row else None


def get_pending_tasks(account_id: int = None) -> list[dict]:
    """获取待处理任务。"""
    conn = get_connection()
    if account_id:
        rows = conn.execute(
            "SELECT * FROM publish_tasks WHERE status='pending' AND account_id=? ORDER BY created_at",
            (account_id,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM publish_tasks WHERE status='pending' ORDER BY created_at"
        ).fetchall()
    return [dict(r) for r in rows]


# ============ 尝试记录操作 ============

def add_attempt(task_id: int, attempt_no: int, stage: str = None) -> int:
    """添加发布尝试记录。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    cursor = conn.execute(
        """INSERT INTO publish_attempts (task_id, attempt_no, stage, status, started_at)
           VALUES (?, ?, ?, 'running', ?)""",
        (task_id, attempt_no, stage, now)
    )
    conn.commit()
    return cursor.lastrowid


def finish_attempt(attempt_id: int, status: str, error_code: str = None, error_msg: str = None):
    """完成发布尝试记录。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    conn.execute(
        """UPDATE publish_attempts SET status=?, error_code=?, error_msg=?, finished_at=?
           WHERE id=?""",
        (status, error_code, error_msg, now, attempt_id)
    )
    conn.commit()


# ============ 发布日志操作 ============

def add_publish_log(account_id: int, video_path: str, title: str = None,
                    description: str = None, product_id: str = None,
                    status: int = 1, error_msg: str = None) -> int:
    """添加发布日志。"""
    conn = get_connection()
    now = datetime.now().isoformat()
    cursor = conn.execute(
        """INSERT INTO publish_logs (account_id, video_path, title, description,
           product_id, status, error_msg, published_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (account_id, video_path, title, description, product_id, status, error_msg, now)
    )
    conn.commit()
    return cursor.lastrowid
