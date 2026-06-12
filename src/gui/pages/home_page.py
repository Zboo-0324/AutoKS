"""
首页 - 仪表盘
展示账号概况和发布统计。
"""

from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QWidget
from qfluentwidgets import SubtitleLabel, BodyLabel, StrongBodyLabel, SimpleCardWidget
from src.utils import database as db


class StatCard(SimpleCardWidget):
    """统计卡片。"""

    def __init__(self, title: str, value: str = "0", parent=None):
        super().__init__(parent)
        self.setFixedSize(180, 90)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        self.title_label = BodyLabel(title)
        self.title_label.setStyleSheet("color: #666;")
        self.value_label = StrongBodyLabel(value)
        self.value_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addStretch()

    def update_value(self, value: str):
        self.value_label.setText(value)


class HomePage(QWidget):
    """首页。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self.refresh()

    def showEvent(self, event):
        """页面显示时刷新数据。"""
        super().showEvent(event)
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        title = SubtitleLabel("仪表盘")
        layout.addWidget(title)

        # 统计卡片行
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(12)

        self.account_card = StatCard("账号总数", "0")
        self.logged_card = StatCard("已登录", "0")
        self.pending_card = StatCard("待发布任务", "0")
        self.published_card = StatCard("已完成任务", "0")

        stats_layout.addWidget(self.account_card)
        stats_layout.addWidget(self.logged_card)
        stats_layout.addWidget(self.pending_card)
        stats_layout.addWidget(self.published_card)
        stats_layout.addStretch()

        layout.addLayout(stats_layout)

        # 第二行统计
        stats_layout2 = QHBoxLayout()
        stats_layout2.setSpacing(12)
        self.success_card = StatCard("发布成功", "0")
        self.failed_card = StatCard("发布失败", "0")
        stats_layout2.addWidget(self.success_card)
        stats_layout2.addWidget(self.failed_card)
        stats_layout2.addStretch()
        layout.addLayout(stats_layout2)

        layout.addStretch()

    def refresh(self):
        """刷新统计数据。"""
        accounts = db.get_all_accounts()
        total = len(accounts)
        logged_in = sum(1 for a in accounts if a.get("login_status") == "logged_in")

        self.account_card.update_value(str(total))
        self.logged_card.update_value(str(logged_in))

        # 任务统计
        conn = db.get_connection()
        try:
            row = conn.execute(
                "SELECT "
                "SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) as pending, "
                "SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as success, "
                "SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) as failed "
                "FROM publish_tasks"
            ).fetchone()
            if row:
                self.pending_card.update_value(str(row["pending"] or 0))
                self.published_card.update_value(str(row["success"] or 0))
                self.failed_card.update_value(str(row["failed"] or 0))
        except Exception:
            pass
