"""
账号卡片组件
展示单个账号的状态信息和操作按钮。
"""

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from PySide6.QtCore import Signal, Qt
from qfluentwidgets import (
    SimpleCardWidget, BodyLabel, StrongBodyLabel,
    PrimaryPushButton, PushButton, FluentIcon as FIF,
)


class AccountCard(SimpleCardWidget):
    """账号信息卡片。"""

    # 信号
    login_clicked = Signal(int)
    delete_clicked = Signal(int)
    name_edit_clicked = Signal(int)

    def __init__(self, account_id: int, name: str, user_id: str = "",
                 login_status: str = "logged_out",
                 pending_today: int = 0, total_published: int = 0,
                 last_verified: str = "", parent=None):
        super().__init__(parent)
        self.account_id = account_id
        self._setup_ui(name, user_id, login_status, pending_today, total_published, last_verified)

    def _setup_ui(self, name, user_id, login_status, pending_today, total_published, last_verified):
        self.setFixedHeight(130)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 12, 16, 12)
        main_layout.setSpacing(6)

        # 顶部：名称 + 编辑按钮 + 状态
        top_layout = QHBoxLayout()
        self.name_label = StrongBodyLabel(name)
        self.name_edit_btn = PushButton(FIF.EDIT, "编辑")
        self.name_edit_btn.setFixedWidth(90)
        self.name_edit_btn.setToolTip("修改备注名")
        self.name_edit_btn.clicked.connect(lambda: self.name_edit_clicked.emit(self.account_id))

        self.status_label = BodyLabel(self._status_text(login_status))
        self.status_label.setStyleSheet(self._status_style(login_status))
        top_layout.addWidget(self.name_label)
        top_layout.addWidget(self.name_edit_btn)
        top_layout.addStretch()
        top_layout.addWidget(self.status_label)
        main_layout.addLayout(top_layout)

        # 用户 ID 行
        id_layout = QHBoxLayout()
        self.user_id_label = BodyLabel(f"ID: {user_id or '登录后获取'}")
        self.user_id_label.setStyleSheet("color: #888; font-size: 12px;")
        id_layout.addWidget(self.user_id_label)
        id_layout.addStretch()
        main_layout.addLayout(id_layout)

        # 中部：统计信息
        stats_layout = QHBoxLayout()
        self.pending_label = BodyLabel(f"待发: {pending_today}")
        self.total_label = BodyLabel(f"总计: {total_published}")
        self.verified_label = BodyLabel(f"验证: {last_verified or '无'}")
        stats_layout.addWidget(self.pending_label)
        stats_layout.addWidget(self.total_label)
        stats_layout.addWidget(self.verified_label)
        stats_layout.addStretch()
        main_layout.addLayout(stats_layout)

        # 底部：操作按钮
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        self.login_btn = PrimaryPushButton(FIF.PLAY, "登录")
        self.login_btn.setFixedWidth(100)
        self.login_btn.clicked.connect(lambda: self.login_clicked.emit(self.account_id))

        self.delete_btn = PushButton(FIF.DELETE, "删除")
        self.delete_btn.setFixedWidth(100)
        self.delete_btn.clicked.connect(lambda: self.delete_clicked.emit(self.account_id))

        btn_layout.addWidget(self.login_btn)
        btn_layout.addWidget(self.delete_btn)
        btn_layout.addStretch()
        main_layout.addLayout(btn_layout)

    def update_status(self, login_status: str):
        """更新登录状态显示。"""
        self.status_label.setText(self._status_text(login_status))
        self.status_label.setStyleSheet(self._status_style(login_status))
        if login_status == "logged_in":
            self.login_btn.setText("重新登录")
        else:
            self.login_btn.setText("登录")

    def update_stats(self, pending_today: int = None, total_published: int = None,
                     last_verified: str = None):
        """更新统计数据。"""
        if pending_today is not None:
            self.pending_label.setText(f"待发: {pending_today}")
        if total_published is not None:
            self.total_label.setText(f"总计: {total_published}")
        if last_verified is not None:
            self.verified_label.setText(f"验证: {last_verified or '无'}")

    @staticmethod
    def _status_text(status: str) -> str:
        mapping = {
            "logged_in": "✅ 已登录",
            "logged_out": "⚪ 未登录",
            "login_expired": "⚠️ 登录过期",
            "login_error": "❌ 登录错误",
            "login_timeout": "⏰ 登录超时",
            "need_manual": "🔧 需人工处理",
        }
        return mapping.get(status, f"❓ {status}")

    @staticmethod
    def _status_style(status: str) -> str:
        if status == "logged_in":
            return "color: #0a7e07; font-weight: bold;"
        elif status in ("login_expired", "login_error", "login_timeout", "need_manual"):
            return "color: #c42b1c; font-weight: bold;"
        else:
            return "color: #666;"
