"""
商品管理页面
管理自有商品和联盟商品。
"""

from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QWidget, QFileDialog
from PySide6.QtCore import Signal, Qt, QMetaObject, Q_ARG, Slot
from qfluentwidgets import (
    SubtitleLabel, BodyLabel, StrongBodyLabel, CaptionLabel,
    PrimaryPushButton, PushButton, FluentIcon as FIF,
    ComboBox, LineEdit, PlainTextEdit, SimpleCardWidget, ScrollArea,
    InfoBar, InfoBarPosition, MessageBox, TableWidget,
)
from src.core import product as product_mgr
from src.core.command_parser import parse_multiple_commands
import json


class ProductCard(SimpleCardWidget):
    """商品信息卡片。"""

    edit_clicked = Signal(int)
    delete_clicked = Signal(int)

    def __init__(self, product: dict, parent=None):
        super().__init__(parent)
        self.product_id = product["id"]
        self._setup_ui(product)

    def _setup_ui(self, p):
        self.setFixedHeight(90)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(4)

        top = QHBoxLayout()
        source_tag = "🏪 自有" if p.get("source") == "own" else "🔗 联盟"
        name_label = StrongBodyLabel(f"{source_tag} {p.get('product_name', '未知商品')}")
        top.addWidget(name_label)
        top.addStretch()

        if p.get("price"):
            price_label = BodyLabel(f"¥{p['price']}")
            price_label.setStyleSheet("color: #c42b1c; font-weight: bold;")
            top.addWidget(price_label)

        edit_btn = PushButton(FIF.EDIT, "编辑")
        edit_btn.setFixedWidth(70)
        edit_btn.clicked.connect(lambda: self.edit_clicked.emit(self.product_id))
        top.addWidget(edit_btn)

        delete_btn = PushButton(FIF.DELETE, "")
        delete_btn.setFixedSize(28, 28)
        delete_btn.clicked.connect(lambda: self.delete_clicked.emit(self.product_id))
        top.addWidget(delete_btn)
        layout.addLayout(top)

        info = QHBoxLayout()
        if p.get("product_id"):
            info.addWidget(CaptionLabel(f"ID: {p['product_id']}"))
        if p.get("commission"):
            info.addWidget(CaptionLabel(f"佣金: {p['commission']}"))
        if p.get("sales_info"):
            info.addWidget(CaptionLabel(p["sales_info"]))
        if p.get("praise_rate"):
            info.addWidget(CaptionLabel(p["praise_rate"]))
        if (p.get("product_link") or "").startswith(("http://", "https://")):
            link_label = CaptionLabel(f"链接: {p['product_link'][:40]}...")
            info.addWidget(link_label)
        elif not p.get("product_id"):
            missing_label = CaptionLabel("发布时仅按名称搜索")
            missing_label.setStyleSheet("color: #c47f00;")
            info.addWidget(missing_label)
        info.addStretch()
        layout.addLayout(info)


class ProductPage(QWidget):
    """商品管理页面。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._load_products()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # 标题栏
        header = QHBoxLayout()
        header.addWidget(SubtitleLabel("商品管理"))
        header.addStretch()

        self.search_edit = LineEdit()
        self.search_edit.setPlaceholderText("搜索商品...")
        self.search_edit.setFixedWidth(200)
        self.search_edit.returnPressed.connect(self._on_search)
        header.addWidget(self.search_edit)

        self.search_btn = PushButton(FIF.SEARCH, "搜索")
        self.search_btn.clicked.connect(self._on_search)
        header.addWidget(self.search_btn)

        self.add_btn = PrimaryPushButton(FIF.ADD, "添加商品")
        self.add_btn.setFixedWidth(120)
        self.add_btn.clicked.connect(self._on_add)
        header.addWidget(self.add_btn)

        self.import_btn = PushButton(FIF.FOLDER, "导入JSON")
        self.import_btn.setFixedWidth(120)
        self.import_btn.clicked.connect(self._on_import)
        header.addWidget(self.import_btn)

        self.cmd_import_btn = PushButton(FIF.LINK, "从口令导入")
        self.cmd_import_btn.setFixedWidth(120)
        self.cmd_import_btn.clicked.connect(self._on_import_command)
        header.addWidget(self.cmd_import_btn)

        layout.addLayout(header)

        # 筛选行
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(BodyLabel("筛选:"))
        self.filter_combo = ComboBox()
        self.filter_combo.addItem("全部", userData="all")
        self.filter_combo.addItem("自有商品", userData="own")
        self.filter_combo.addItem("联盟商品", userData="alliance")
        self.filter_combo.currentIndexChanged.connect(self._on_filter)
        filter_layout.addWidget(self.filter_combo)
        filter_layout.addStretch()
        self.count_label = BodyLabel("共 0 件商品")
        self.count_label.setStyleSheet("color: #666;")
        filter_layout.addWidget(self.count_label)
        layout.addLayout(filter_layout)

        # 商品列表
        self.scroll_area = ScrollArea()
        self.scroll_widget = QWidget()
        self.card_layout = QVBoxLayout(self.scroll_widget)
        self.card_layout.setContentsMargins(0, 0, 0, 0)
        self.card_layout.setSpacing(6)
        self.card_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_widget)
        self.scroll_area.setWidgetResizable(True)
        layout.addWidget(self.scroll_area)

        self._current_filter = "all"
        self._current_keyword = ""

    def _load_products(self):
        """加载商品列表。"""
        # 清空现有卡片
        while self.card_layout.count() > 1:
            item = self.card_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        source = self._current_filter if self._current_filter != "all" else None
        if self._current_keyword:
            products = product_mgr.search_products(self._current_keyword)
        else:
            products = product_mgr.get_products(source=source)

        for p in products:
            card = ProductCard(p)
            card.edit_clicked.connect(self._on_edit)
            card.delete_clicked.connect(self._on_delete)
            self.card_layout.insertWidget(self.card_layout.count() - 1, card)

        self.count_label.setText(f"共 {len(products)} 件商品")

    def _on_filter(self):
        """筛选变更。"""
        self._current_filter = self.filter_combo.currentData()
        self._current_keyword = ""
        self.search_edit.clear()
        self._load_products()

    def _on_search(self):
        """搜索。"""
        self._current_keyword = self.search_edit.text().strip()
        self._load_products()

    def _on_add(self):
        """添加商品。"""
        from qfluentwidgets import Dialog
        dialog = Dialog("添加商品", "请输入商品信息：", self)

        from PySide6.QtWidgets import QFormLayout
        form = QFormLayout()

        source_combo = ComboBox()
        source_combo.addItem("自有商品（快手小店）", userData="own")
        source_combo.addItem("联盟商品（好物联盟）", userData="alliance")
        form.addRow("商品来源:", source_combo)

        name_edit = LineEdit()
        name_edit.setPlaceholderText("商品名称")
        form.addRow("商品名称:", name_edit)

        pid_edit = LineEdit()
        pid_edit.setPlaceholderText("商品ID（可选）")
        form.addRow("商品ID:", pid_edit)

        link_edit = LineEdit()
        link_edit.setPlaceholderText("商品链接（可选）")
        form.addRow("商品链接:", link_edit)

        price_edit = LineEdit()
        price_edit.setPlaceholderText("价格（可选）")
        form.addRow("价格:", price_edit)

        commission_edit = LineEdit()
        commission_edit.setPlaceholderText("佣金比例（联盟商品）")
        form.addRow("佣金:", commission_edit)

        dialog.textLayout.addLayout(form)
        dialog.setFixedSize(dialog.width() + 100, dialog.height() + 200)

        if dialog.exec():
            name = name_edit.text().strip()
            if not name:
                InfoBar.warning("提示", "请输入商品名称",
                               position=InfoBarPosition.TOP, parent=self)
                return

            product_mgr.add_product(
                source=source_combo.currentData(),
                product_id=pid_edit.text().strip() or None,
                product_name=name,
                product_link=link_edit.text().strip() or None,
                price=price_edit.text().strip() or None,
                commission=commission_edit.text().strip() or None,
            )
            self._load_products()
            InfoBar.success("成功", f"商品 {name} 已添加",
                           position=InfoBarPosition.TOP, parent=self)

    def _on_delete(self, product_id: int):
        """删除商品。"""
        p = product_mgr.get_product(product_id)
        if not p:
            return

        box = MessageBox("确认删除", f"确定要删除商品「{p.get('product_name', '')}」吗？", self)
        if box.exec():
            product_mgr.delete_product(product_id)
            self._load_products()
            InfoBar.success("成功", "商品已删除",
                           position=InfoBarPosition.TOP, parent=self)

    def _on_edit(self, product_id: int):
        """编辑用于发布页搜索和挂载的商品信息。"""
        from qfluentwidgets import Dialog
        from PySide6.QtWidgets import QFormLayout

        product = product_mgr.get_product(product_id)
        if not product:
            return

        dialog = Dialog("编辑商品", "补充真实商品ID或链接可提高挂载准确率：", self)
        form = QFormLayout()

        name_edit = LineEdit()
        name_edit.setText(product.get("product_name") or "")
        form.addRow("商品名称:", name_edit)

        pid_edit = LineEdit()
        pid_edit.setText(product.get("product_id") or "")
        pid_edit.setPlaceholderText("快手商品ID（推荐）")
        form.addRow("商品ID:", pid_edit)

        link_edit = LineEdit()
        existing_link = product.get("product_link") or ""
        if existing_link.startswith(("http://", "https://")):
            link_edit.setText(existing_link)
        link_edit.setPlaceholderText("以 http:// 或 https:// 开头的商品链接")
        form.addRow("商品链接:", link_edit)

        dialog.textLayout.addLayout(form)
        dialog.setFixedSize(dialog.width() + 150, dialog.height() + 160)

        if not dialog.exec():
            return
        name = name_edit.text().strip()
        link = link_edit.text().strip()
        if not name:
            InfoBar.warning("提示", "商品名称不能为空",
                            position=InfoBarPosition.TOP, parent=self)
            return
        if link and not link.startswith(("http://", "https://")):
            InfoBar.warning("提示", "商品链接必须以 http:// 或 https:// 开头",
                            position=InfoBarPosition.TOP, parent=self)
            return

        product_mgr.update_product(
            product_id,
            product_name=name,
            product_id=pid_edit.text().strip() or None,
            product_link=link or None,
        )
        self._load_products()
        InfoBar.success("成功", "商品信息已更新",
                        position=InfoBarPosition.TOP, parent=self)

    def _on_import(self):
        """从 JSON 文件导入商品。"""
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 JSON 文件", "",
            "JSON 文件 (*.json);;所有文件 (*)"
        )
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            if not isinstance(data, list):
                InfoBar.error("错误", "JSON 文件格式错误，需要是数组",
                             position=InfoBarPosition.TOP, parent=self)
                return

            count = product_mgr.import_products_from_list(
                source="own",
                items=data,
            )
            self._load_products()
            InfoBar.success("成功", f"已导入 {count} 件商品",
                           position=InfoBarPosition.TOP, parent=self)

        except Exception as e:
            InfoBar.error("错误", f"导入失败: {e}",
                         position=InfoBarPosition.TOP, parent=self)

    def _on_import_command(self):
        """从快手口令导入商品。"""
        from qfluentwidgets import Dialog

        dialog = Dialog("从口令导入", "粘贴快手商品分享口令：", self)

        from PySide6.QtWidgets import QFormLayout
        form = QFormLayout()

        # 商品来源
        source_combo = ComboBox()
        source_combo.addItem("联盟商品（好物联盟）", userData="alliance")
        source_combo.addItem("自有商品（快手小店）", userData="own")
        form.addRow("商品来源:", source_combo)

        # 口令输入
        cmd_edit = PlainTextEdit()
        cmd_edit.setPlaceholderText(
            "粘贴快手商品分享口令，支持批量粘贴多条（每行一条）\n\n"
            "示例：\n"
            "【顺丰】狼蛛F87键机械键盘三模便携电脑游戏办公游戏机械键盘 ￥88 好物推荐，已售1700+，98%好评，手慢无。长按复制此条消息，打开【快手】查看商品详情 😈蜃气晨昏平稳感动鼻头"
        )
        cmd_edit.setFixedHeight(150)
        cmd_edit.setFixedWidth(450)
        form.addRow("口令内容:", cmd_edit)

        # 解析结果预览
        result_label = BodyLabel("")
        result_label.setWordWrap(True)
        result_label.setFixedWidth(450)
        result_label.setStyleSheet("color: #666; background: #f5f5f5; padding: 8px; border-radius: 4px;")
        form.addRow("解析结果:", result_label)

        dialog.textLayout.addLayout(form)
        dialog.setFixedSize(dialog.width() + 200, dialog.height() + 350)

        # 解析按钮（在对话框内实时解析）
        def _parse_preview():
            text = cmd_edit.toPlainText().strip()
            if not text:
                result_label.setText("")
                return
            commands = parse_multiple_commands(text)
            if not commands:
                result_label.setText("❌ 未能解析到有效商品信息")
                result_label.setStyleSheet("color: #c42b1c; background: #f5f5f5; padding: 8px; border-radius: 4px;")
                return
            lines = []
            for cmd in commands:
                parts = [cmd.product_name]
                if cmd.price:
                    parts.append(f"￥{cmd.price}")
                if cmd.sales_info:
                    parts.append(cmd.sales_info)
                if cmd.praise_rate:
                    parts.append(cmd.praise_rate)
                lines.append(" | ".join(parts))
            result_label.setText(f"✅ 解析到 {len(commands)} 件商品:\n" + "\n".join(lines))
            result_label.setStyleSheet("color: #0a7e07; background: #f5f5f5; padding: 8px; border-radius: 4px;")

        cmd_edit.textChanged.connect(_parse_preview)

        if dialog.exec():
            text = cmd_edit.toPlainText().strip()
            if not text:
                InfoBar.warning("提示", "请粘贴口令内容",
                               position=InfoBarPosition.TOP, parent=self)
                return

            commands = parse_multiple_commands(text)
            if not commands:
                InfoBar.error("错误", "未能解析到有效商品信息",
                             position=InfoBarPosition.TOP, parent=self)
                return

            source = source_combo.currentData()
            success_count = 0

            for cmd in commands:
                try:
                    product_mgr.add_product(
                        source=source,
                        product_name=cmd.product_name,
                        price=cmd.price or None,
                        sales_info=cmd.sales_info or None,
                        praise_rate=cmd.praise_rate or None,
                        command_text=cmd.raw_text,
                    )
                    success_count += 1
                except Exception as e:
                    from loguru import logger
                    logger.warning(f"口令导入商品失败: {e}")

            self._load_products()
            if success_count > 0:
                InfoBar.success("成功", f"已导入 {success_count} 件商品，发布时将按商品名称搜索",
                               position=InfoBarPosition.TOP, parent=self)
            if success_count < len(commands):
                InfoBar.warning("提示", f"{len(commands) - success_count} 件商品导入失败",
                               position=InfoBarPosition.TOP, parent=self)
