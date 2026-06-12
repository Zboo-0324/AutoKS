"""
账号管理页面
展示账号列表，支持添加、删除和登录操作。
"""

import threading
from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QWidget
from PySide6.QtCore import Signal, Qt, QMetaObject, Q_ARG, Slot, QEvent
from qfluentwidgets import (
    ScrollArea, PrimaryPushButton, FluentIcon as FIF,
    SubtitleLabel, BodyLabel, InfoBar, InfoBarPosition,
    MessageBox, LineEdit, Dialog,
)
from src.gui.components.account_card import AccountCard
from src.utils import database as db
from src.core.auth import login_new_account, relogin_account


class AccountPage(QWidget):
    """账号管理页面。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cards: dict[int, AccountCard] = {}
        self._setup_ui()
        self._load_accounts()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # 标题栏
        header_layout = QHBoxLayout()
        title = SubtitleLabel("账号管理")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.add_btn = PrimaryPushButton(FIF.ADD, "添加账号")
        self.add_btn.setFixedWidth(120)
        self.add_btn.clicked.connect(self._on_add_account)
        header_layout.addWidget(self.add_btn)
        layout.addLayout(header_layout)

        # 提示文字
        hint = BodyLabel("点击「添加账号」将打开浏览器，请在浏览器中扫码登录快手创作者平台。")
        hint.setStyleSheet("color: #666;")
        layout.addWidget(hint)

        # 账号列表（可滚动）
        self.scroll_area = ScrollArea()
        self.scroll_widget = QWidget()
        self.card_layout = QVBoxLayout(self.scroll_widget)
        self.card_layout.setContentsMargins(0, 0, 0, 0)
        self.card_layout.setSpacing(8)
        self.card_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_widget)
        self.scroll_area.setWidgetResizable(True)
        layout.addWidget(self.scroll_area)

    def showEvent(self, event):
        """页面显示时刷新数据。"""
        super().showEvent(event)
        self._load_accounts()

    def _load_accounts(self):
        """从数据库加载账号列表，同步卡片状态（新增、更新、移除）。"""
        accounts = db.get_all_accounts()
        account_ids = {acc["id"] for acc in accounts}

        # 移除已删除的账号卡片
        for aid in list(self.cards.keys()):
            if aid not in account_ids:
                card = self.cards.pop(aid)
                card.setParent(None)
                card.deleteLater()

        # 新增或更新卡片
        for acc in accounts:
            if acc["id"] not in self.cards:
                self._add_card(acc)
            else:
                card = self.cards[acc["id"]]
                card.update_status(acc.get("login_status", "logged_out"))
                card.update_stats(
                    pending_today=acc.get("pending_today", 0),
                    total_published=acc.get("total_published", 0),
                    last_verified=acc.get("last_verified_at", ""),
                )
                # 更新用户名显示
                user_id = acc.get("user_id", "")
                card.name_label.setText(db.get_account_display_name(acc))
                card.user_id_label.setText(f"ID: {user_id or '登录后获取'}")

    def _add_card(self, account: dict):
        """添加一张账号卡片。"""
        user_id = account.get("user_id", "")
        display_name = db.get_account_display_name(account)

        card = AccountCard(
            account_id=account["id"],
            name=display_name,
            user_id=user_id,
            login_status=account.get("login_status", "logged_out"),
            pending_today=account.get("pending_today", 0),
            total_published=account.get("total_published", 0),
            last_verified=account.get("last_verified_at", ""),
        )
        card.login_clicked.connect(self._on_login)
        card.delete_clicked.connect(self._on_delete)
        card.name_edit_clicked.connect(self._on_edit_name)

        self.cards[account["id"]] = card
        self.card_layout.insertWidget(self.card_layout.count() - 1, card)

    def _on_add_account(self):
        """添加账号：直接打开浏览器登录，成功后自动获取用户 ID。"""
        self.add_btn.setEnabled(False)
        self.add_btn.setText("登录中...")

        InfoBar.info("提示", "正在打开浏览器，请在浏览器中扫码登录...",
                     position=InfoBarPosition.TOP, parent=self, duration=5000)

        def _login_thread():
            result = login_new_account()

            QMetaObject.invokeMethod(
                self, "_on_login_finished",
                Qt.ConnectionType.QueuedConnection,
                Q_ARG(int, result["account_id"]),
                Q_ARG(bool, result["success"]),
                Q_ARG(str, result.get("user_id") or ""),
                Q_ARG(str, result.get("message", "")),
            )

        thread = threading.Thread(target=_login_thread, daemon=True)
        thread.start()

    @Slot(int, bool, str, str)
    def _on_login_finished(self, account_id: int, success: bool, user_id: str, message: str):
        """登录完成回调（主线程）。"""
        self.add_btn.setEnabled(True)
        self.add_btn.setText("添加账号")

        account = db.get_account(account_id)
        if not account:
            return

        # 刷新或添加卡片
        if account_id in self.cards:
            card = self.cards[account_id]
            card.update_status(account.get("login_status", "logged_out"))
            if user_id:
                card.user_id_label.setText(f"ID: {user_id}")
        else:
            self._add_card(account)

        if success:
            InfoBar.success("成功", f"登录成功！用户ID: {user_id or '未知'}",
                           position=InfoBarPosition.TOP, parent=self)
        else:
            InfoBar.warning("提示", message,
                           position=InfoBarPosition.TOP, parent=self)

    def _on_login(self, account_id: int):
        """登录/重新登录按钮点击。"""
        card = self.cards.get(account_id)
        if not card:
            return

        card.login_btn.setEnabled(False)
        card.login_btn.setText("登录中...")

        InfoBar.info("提示", "正在打开浏览器，请完成登录...",
                     position=InfoBarPosition.TOP, parent=self)

        def _login_thread():
            success = relogin_account(account_id)
            QMetaObject.invokeMethod(
                self, "_update_card_status",
                Qt.ConnectionType.QueuedConnection,
                Q_ARG(int, account_id),
            )

        thread = threading.Thread(target=_login_thread, daemon=True)
        thread.start()

    @Slot(int)
    def _update_card_status(self, account_id: int):
        """更新卡片状态（主线程）。"""
        acc = db.get_account(account_id)
        card = self.cards.get(account_id)
        if card and acc:
            card.update_status(acc.get("login_status", "logged_out"))
            card.login_btn.setEnabled(True)
            status = acc.get("login_status", "logged_out")
            card.login_btn.setText("重新登录" if status == "logged_in" else "登录")

    def _on_edit_name(self, account_id: int):
        """编辑备注名（用户主动点击）。"""
        account = db.get_account(account_id)
        if not account:
            return

        dialog = Dialog("修改备注名", "请输入新的备注名：", self)

        name_input = LineEdit(dialog)
        name_input.setText(account["name"])
        name_input.setPlaceholderText("如：主号、小号1")
        name_input.setFixedWidth(280)
        name_input.selectAll()
        dialog.textLayout.addWidget(name_input)
        dialog.setFixedSize(dialog.width(), dialog.height() + 50)
        name_input.setFocus()

        if dialog.exec():
            name = name_input.text().strip()
            if name and name != account["name"]:
                db.update_account_name(account_id, name)
                card = self.cards.get(account_id)
                if card:
                    card.name_label.setText(name)

    def _on_delete(self, account_id: int):
        """删除账号按钮点击。"""
        account = db.get_account(account_id)
        if not account:
            return

        box = MessageBox(
            "确认删除",
            f"确定要删除账号「{account['name']}」吗？\n关联的 cookies、商品和任务数据将一并删除。",
            self
        )
        if box.exec():
            # 先从 UI 移除卡片
            card = self.cards.pop(account_id, None)
            if card:
                card.setParent(None)
                card.deleteLater()

            # 再从数据库删除
            db.delete_account(account_id)

            InfoBar.success("成功", f"账号已删除",
                           position=InfoBarPosition.TOP, parent=self)

    def refresh_all(self):
        """刷新所有卡片的状态。"""
        accounts = db.get_all_accounts()
        for acc in accounts:
            card = self.cards.get(acc["id"])
            if card:
                card.update_status(acc.get("login_status", "logged_out"))
                card.update_stats(
                    pending_today=acc.get("pending_today", 0),
                    total_published=acc.get("total_published", 0),
                    last_verified=acc.get("last_verified_at", ""),
                )
