"""
视频发布页面
集成视频选择、AI 生成、视频处理、批量发布。
"""

import os
import threading
from pathlib import Path
from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QWidget, QFileDialog, QProgressBar,
)
from PySide6.QtCore import Signal, Qt, QMetaObject, Q_ARG, Slot, QSignalBlocker
from qfluentwidgets import (
    SubtitleLabel, BodyLabel, StrongBodyLabel,
    PrimaryPushButton, PushButton, FluentIcon as FIF,
    ComboBox, LineEdit, PlainTextEdit, SwitchButton,
    SimpleCardWidget, ScrollArea, InfoBar, InfoBarPosition,
)
from src.utils import database as db
from src.core import product as product_mgr
from src.core.browser import BrowserManager
from src.core.publisher import VideoPublisher
from src.config import app_config


class PublishConfigCard(SimpleCardWidget):
    """发布配置卡片。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # 账号选择
        row = QHBoxLayout()
        row.addWidget(BodyLabel("发布账号:"))
        self.account_combo = ComboBox()
        self.account_combo.setFixedWidth(250)
        self.account_combo.currentIndexChanged.connect(self._on_account_changed)
        row.addWidget(self.account_combo)

        # 快手商品推广（发布后展示可点击购买的小黄车）
        row.addWidget(BodyLabel("挂小黄车:"))
        self.product_combo = ComboBox()
        self.product_combo.addItem("不挂小黄车", userData=None)
        self.product_combo.setFixedWidth(260)
        self.product_combo.setToolTip(
            "选择后将在快手发布页的“作者服务 → 商品推广”中挂载，"
            "发布后视频左下角会出现可点击购买的小黄车"
        )
        row.addWidget(self.product_combo)
        row.addStretch()
        layout.addLayout(row)

        # 视频文件
        row = QHBoxLayout()
        row.addWidget(BodyLabel("视频文件:"))
        self.video_list_label = BodyLabel("未选择文件")
        self.video_list_label.setStyleSheet("color: #666;")
        row.addWidget(self.video_list_label)
        self.select_files_btn = PushButton(FIF.VIDEO, "选择文件")
        self.select_files_btn.clicked.connect(self._select_files)
        row.addWidget(self.select_files_btn)
        self.select_folder_btn = PushButton(FIF.FOLDER, "选择文件夹")
        self.select_folder_btn.clicked.connect(self._select_folder)
        row.addWidget(self.select_folder_btn)
        row.addStretch()
        layout.addLayout(row)

        # 标题 + AI 生成
        row = QHBoxLayout()
        row.addWidget(BodyLabel("视频标题:"))
        self.title_edit = LineEdit()
        self.title_edit.setPlaceholderText("留空则使用视频默认标题")
        self.title_edit.setFixedWidth(350)
        row.addWidget(self.title_edit)
        self.ai_title_btn = PushButton(FIF.ROBOT, "AI生成")
        self.ai_title_btn.setToolTip("根据小黄车商品自动生成标题")
        self.ai_title_btn.clicked.connect(self._on_ai_title)
        row.addWidget(self.ai_title_btn)
        row.addStretch()
        layout.addLayout(row)

        # 描述 + AI 生成
        row = QHBoxLayout()
        row.addWidget(BodyLabel("视频描述:"))
        self.desc_edit = PlainTextEdit()
        self.desc_edit.setPlaceholderText("可选，支持 #话题标签")
        self.desc_edit.setFixedHeight(60)
        self.desc_edit.setFixedWidth(350)
        row.addWidget(self.desc_edit)
        desc_btn_col = QVBoxLayout()
        self.ai_desc_btn = PushButton(FIF.ROBOT, "AI生成")
        self.ai_desc_btn.clicked.connect(self._on_ai_desc)
        desc_btn_col.addWidget(self.ai_desc_btn)
        desc_btn_col.addStretch()
        row.addLayout(desc_btn_col)
        row.addStretch()
        layout.addLayout(row)

        # 视频处理选项
        row = QHBoxLayout()
        row.addWidget(BodyLabel("视频处理:"))
        self.watermark_switch = SwitchButton()
        self.watermark_switch.setText("水印")
        row.addWidget(self.watermark_switch)
        self.edit_switch = SwitchButton()
        self.edit_switch.setText("随机微调")
        row.addWidget(self.edit_switch)
        row.addStretch()
        layout.addLayout(row)

        self._video_paths: list[str] = []

    def _on_account_changed(self):
        """账号变更时保留当前选择的全局商品。"""
        product_id = self.product_combo.currentData()
        self.load_products()
        if product_id:
            index = self.product_combo.findData(product_id)
            if index >= 0:
                self.product_combo.setCurrentIndex(index)

    def _select_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择视频文件", "",
            "视频文件 (*.mp4 *.mov *.flv *.webm *.mkv *.avi *.wmv *.ts);;所有文件 (*)"
        )
        if paths:
            self._video_paths = paths
            if len(paths) == 1:
                self.video_list_label.setText(os.path.basename(paths[0]))
            else:
                self.video_list_label.setText(f"已选择 {len(paths)} 个视频")
            self.video_list_label.setStyleSheet("color: #333;")

    def _select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择视频文件夹")
        if not folder:
            return
        video_exts = {".mp4", ".mov", ".flv", ".webm", ".mkv", ".avi", ".wmv", ".ts"}
        videos = [os.path.join(folder, f) for f in sorted(os.listdir(folder))
                  if Path(f).suffix.lower() in video_exts]
        if videos:
            self._video_paths = videos
            self.video_list_label.setText(f"文件夹: {os.path.basename(folder)} ({len(videos)} 个)")
            self.video_list_label.setStyleSheet("color: #333;")

    def _get_selected_product(self) -> dict | None:
        """获取当前选中的商品详情。"""
        product_id = self.product_combo.currentData()
        if not product_id:
            return None
        return getattr(self, '_products_map', {}).get(product_id)

    def _on_ai_title(self):
        """AI 生成标题（自动利用口令商品的销量/好评信息）。"""
        from src.ai.generator import create_generator_from_config
        gen = create_generator_from_config()
        if not gen:
            InfoBar.warning("提示", "请先在设置页完整配置并保存 AI API",
                           position=InfoBarPosition.TOP, parent=self)
            return

        product = self._get_selected_product()
        product_name = product.get("product_name", "") if product else ""
        prompt_template = app_config.get(
            "ai", "title_prompt",
            fallback=app_config.get("ai", "prompt", fallback=""),
        ).strip() or None

        InfoBar.info("提示", "正在生成标题...", position=InfoBarPosition.TOP, parent=self)
        self.ai_title_btn.setEnabled(False)
        self.ai_title_btn.setText("生成中...")

        def _gen():
            try:
                # 如果商品有口令信息，使用口令专用生成方法
                if product and (product.get("sales_info") or product.get("praise_rate")):
                    result = gen.generate_title_from_command(
                        product_name=product_name or "通用商品",
                        price=product.get("price", ""),
                        sales_info=product.get("sales_info", ""),
                        praise_rate=product.get("praise_rate", ""),
                        prompt_template=prompt_template,
                    )
                else:
                    result = gen.generate_title(
                        product_name or "通用商品", "",
                        prompt_template=prompt_template,
                    )
            except Exception as e:
                result = {"success": False, "content": "", "message": f"生成异常: {e}"}
            QMetaObject.invokeMethod(
                    self, "_on_ai_generated",
                    Qt.ConnectionType.QueuedConnection,
                    Q_ARG(str, "title"),
                    Q_ARG(bool, result["success"]),
                    Q_ARG(str, result.get("content", "")),
                    Q_ARG(str, result.get("message", "")),
                )

        threading.Thread(target=_gen, daemon=True).start()

    def _on_ai_desc(self):
        """AI 生成描述（自动利用口令商品的销量/好评信息）。"""
        from src.ai.generator import create_generator_from_config
        gen = create_generator_from_config()
        if not gen:
            InfoBar.warning("提示", "请先在设置页完整配置并保存 AI API",
                           position=InfoBarPosition.TOP, parent=self)
            return

        product = self._get_selected_product()
        product_name = product.get("product_name", "") if product else ""
        prompt_template = app_config.get("ai", "description_prompt", fallback="").strip() or None
        InfoBar.info("提示", "正在生成描述...", position=InfoBarPosition.TOP, parent=self)
        self.ai_desc_btn.setEnabled(False)
        self.ai_desc_btn.setText("生成中...")

        def _gen():
            try:
                # 如果商品有口令信息，使用口令专用生成方法
                if product and (product.get("sales_info") or product.get("praise_rate")):
                    result = gen.generate_description_from_command(
                        product_name=product_name or "通用商品",
                        price=product.get("price", ""),
                        sales_info=product.get("sales_info", ""),
                        praise_rate=product.get("praise_rate", ""),
                        prompt_template=prompt_template,
                    )
                else:
                    result = gen.generate_description(
                        product_name or "通用商品", "",
                        prompt_template=prompt_template,
                    )
            except Exception as e:
                result = {"success": False, "content": "", "message": f"生成异常: {e}"}
            QMetaObject.invokeMethod(
                    self, "_on_ai_generated",
                    Qt.ConnectionType.QueuedConnection,
                    Q_ARG(str, "description"),
                    Q_ARG(bool, result["success"]),
                    Q_ARG(str, result.get("content", "")),
                    Q_ARG(str, result.get("message", "")),
                )

        threading.Thread(target=_gen, daemon=True).start()

    @Slot(str, bool, str, str)
    def _on_ai_generated(self, content_type, success, content, message):
        """在主线程更新 AI 生成结果和按钮状态。"""
        button = self.ai_title_btn if content_type == "title" else self.ai_desc_btn
        button.setEnabled(True)
        button.setText("AI生成")

        if success:
            if content_type == "title":
                self.title_edit.setText(content)
            else:
                self.desc_edit.setPlainText(content)
            InfoBar.success("成功", "AI 内容已生成",
                            position=InfoBarPosition.TOP, parent=self)
        else:
            InfoBar.error("AI 生成失败", message or "未知错误",
                          position=InfoBarPosition.TOP, parent=self, duration=8000)

    def get_config(self) -> dict:
        from src.ai.generator import AIGenerator
        return {
            "account_id": self.account_combo.currentData(),
            "product_id": self.product_combo.currentData(),
            "video_paths": self._video_paths,
            "title": self.title_edit.text().strip(),
            "description": AIGenerator.sanitize_description(self.desc_edit.toPlainText().strip()),
            "apply_watermark": self.watermark_switch.isChecked(),
            "apply_edit": self.edit_switch.isChecked(),
        }

    def clear_video_selection(self):
        self._video_paths = []
        self.video_list_label.setText("未选择文件")
        self.video_list_label.setStyleSheet("color: #666;")

    def load_products(self):
        """加载可用于挂小黄车的全局商品列表。"""
        self.product_combo.clear()
        self.product_combo.addItem("不挂小黄车", userData=None)
        self._products_map = {}  # 存储商品详情用于 AI 生成
        products = product_mgr.get_products()
        for p in products:
            identity = (p.get("product_id") or "").strip()
            link = (p.get("product_link") or "").strip()
            suffix = "" if identity or link.startswith(("http://", "https://")) else "（仅按名称搜索）"
            self.product_combo.addItem(
                f"{p.get('product_name', '')}{suffix}", userData=p["id"]
            )
            self._products_map[p["id"]] = p


class LogItem(QWidget):
    def __init__(self, message: str, level: str = "info", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 2, 8, 2)
        colors = {"info": "#333", "success": "#0a7e07", "warning": "#c4a000", "error": "#c42b1c"}
        label = BodyLabel(message)
        label.setStyleSheet(f"color: {colors.get(level, '#333')};")
        label.setWordWrap(True)
        layout.addWidget(label)
        layout.addStretch()


class PublishPage(QWidget):
    """视频发布页面。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._publishing = False
        self._stop_event = threading.Event()
        self._retained_browsers: list[BrowserManager] = []
        self._setup_ui()
        self._load_accounts()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        layout.addWidget(SubtitleLabel("视频发布"))

        self.config_card = PublishConfigCard()
        layout.addWidget(self.config_card)

        # 操作按钮
        btn_layout = QHBoxLayout()
        self.publish_btn = PrimaryPushButton(FIF.PLAY, "开始发布")
        self.publish_btn.setFixedWidth(120)
        self.publish_btn.clicked.connect(self._on_publish)
        btn_layout.addWidget(self.publish_btn)

        self.pause_btn = PushButton(FIF.PAUSE, "暂停")
        self.pause_btn.setFixedWidth(80)
        self.pause_btn.setEnabled(False)
        btn_layout.addWidget(self.pause_btn)

        self.stop_btn = PushButton(FIF.CANCEL, "停止")
        self.stop_btn.setFixedWidth(80)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._on_stop)
        btn_layout.addWidget(self.stop_btn)

        btn_layout.addStretch()
        self.progress_label = BodyLabel("")
        self.progress_label.setStyleSheet("color: #666;")
        btn_layout.addWidget(self.progress_label)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(200)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        btn_layout.addWidget(self.progress_bar)
        layout.addLayout(btn_layout)

        # 日志
        layout.addWidget(StrongBodyLabel("发布日志"))
        self.log_area = ScrollArea()
        self.log_widget = QWidget()
        self.log_layout = QVBoxLayout(self.log_widget)
        self.log_layout.setContentsMargins(0, 0, 0, 0)
        self.log_layout.setSpacing(2)
        self.log_layout.addStretch()
        self.log_area.setWidget(self.log_widget)
        self.log_area.setWidgetResizable(True)
        layout.addWidget(self.log_area)

    def _load_accounts(self):
        current_account_id = self.config_card.account_combo.currentData()
        accounts = db.get_all_accounts()
        combo = self.config_card.account_combo
        blocker = QSignalBlocker(combo)
        try:
            combo.clear()
            for acc in accounts:
                if acc.get("login_status") == "logged_in":
                    combo.addItem(db.get_account_display_name(acc), userData=acc["id"])

            if current_account_id:
                current_index = combo.findData(current_account_id)
                if current_index >= 0:
                    combo.setCurrentIndex(current_index)
        finally:
            del blocker

        self.config_card.load_products()

    def showEvent(self, event):
        """页面显示时刷新已登录账号和商品。"""
        super().showEvent(event)
        if not self._publishing:
            self._load_accounts()

    def _add_log(self, message: str, level: str = "info"):
        item = LogItem(message, level)
        self.log_layout.insertWidget(self.log_layout.count() - 1, item)
        self.log_area.verticalScrollBar().setValue(self.log_area.verticalScrollBar().maximum())

    def _on_publish(self):
        # 开始新一轮发布前，关闭上一次为人工检查而保留的浏览器。
        self._close_retained_browsers()
        from src.ai.generator import AIGenerator
        original_description = self.config_card.desc_edit.toPlainText().strip()
        cleaned_description = AIGenerator.sanitize_description(original_description)
        if cleaned_description != original_description:
            self.config_card.desc_edit.setPlainText(cleaned_description)
            InfoBar.info(
                "描述已整理", "已去重并限制为最多4个话题标签",
                position=InfoBarPosition.TOP, parent=self, duration=5000,
            )
        config = self.config_card.get_config()
        if not config["account_id"]:
            InfoBar.warning("提示", "请选择发布账号", position=InfoBarPosition.TOP, parent=self)
            return
        if not config["video_paths"]:
            InfoBar.warning("提示", "请选择视频文件", position=InfoBarPosition.TOP, parent=self)
            return

        self._publishing = True
        self._stop_event.clear()
        self._set_ui_state(True)
        self._add_log(f"开始发布 {len(config['video_paths'])} 个视频")

        def _publish_thread():
            total = len(config["video_paths"])
            success_count = 0

            for i, video_path in enumerate(config["video_paths"]):
                if not self._publishing:
                    break

                filename = os.path.basename(video_path)
                QMetaObject.invokeMethod(
                    self, "_on_task_progress",
                    Qt.ConnectionType.QueuedConnection,
                    Q_ARG(int, i), Q_ARG(int, total),
                    Q_ARG(str, f"正在发布: {filename}"),
                )

                # 视频预处理
                actual_path = video_path
                if config["apply_watermark"] or config["apply_edit"]:
                    try:
                        from src.config import app_config
                        watermark_text = app_config.get("video", "watermark_text", fallback="")
                        if config["apply_watermark"] and watermark_text:
                            from src.video.watermark import add_text_watermark
                            out = str(Path(video_path).parent / f"{Path(video_path).stem}_wm.mp4")
                            add_text_watermark(video_path, out, watermark_text)
                            actual_path = out
                        if config["apply_edit"]:
                            from src.video.editor import apply_random_edit
                            actual_path = apply_random_edit(actual_path)
                    except Exception as e:
                        QMetaObject.invokeMethod(
                            self, "_add_log_safe",
                            Qt.ConnectionType.QueuedConnection,
                            Q_ARG(str, f"⚠️ 视频处理失败: {e}，使用原文件"),
                            Q_ARG(str, "warning"),
                        )

                browser = None
                result = None
                try:
                    browser = BrowserManager(config["account_id"])
                    browser.start()
                    publisher = VideoPublisher(browser, config["account_id"])

                    def _progress(stage, prog, msg):
                        overall = (i + prog) / total
                        QMetaObject.invokeMethod(
                            self, "_update_progress",
                            Qt.ConnectionType.QueuedConnection,
                            Q_ARG(float, overall),
                            Q_ARG(str, f"[{i+1}/{total}] {stage}: {msg}"),
                        )

                    result = publisher.publish(
                        video_path=actual_path,
                        title=config["title"] or None,
                        description=config["description"] or None,
                        product_id=config["product_id"],
                        on_progress=_progress,
                    )
                    if result["success"]:
                        success_count += 1

                    QMetaObject.invokeMethod(
                        self, "_on_single_done",
                        Qt.ConnectionType.QueuedConnection,
                        Q_ARG(str, filename),
                        Q_ARG(bool, result["success"]),
                        Q_ARG(str, result["message"]),
                    )
                except Exception as e:
                    QMetaObject.invokeMethod(
                        self, "_on_single_done",
                        Qt.ConnectionType.QueuedConnection,
                        Q_ARG(str, filename),
                        Q_ARG(bool, False),
                        Q_ARG(str, str(e)),
                    )
                finally:
                    if browser and result and result.get("keep_browser"):
                        self._retained_browsers.append(browser)
                        QMetaObject.invokeMethod(
                            self, "_add_log_safe",
                            Qt.ConnectionType.QueuedConnection,
                            Q_ARG(str, "浏览器已保留，请根据页面提示检查或手动完成发布"),
                            Q_ARG(str, "warning"),
                        )
                    elif browser:
                        browser.close()

                if self._publishing and i < total - 1:
                    import random
                    self._stop_event.wait(random.uniform(
                        app_config.publish_interval_min,
                        app_config.publish_interval_max
                    ))

            QMetaObject.invokeMethod(
                self, "_on_all_done",
                Qt.ConnectionType.QueuedConnection,
                Q_ARG(int, total), Q_ARG(int, success_count),
            )

        threading.Thread(target=_publish_thread, daemon=True).start()

    def _on_stop(self):
        self._publishing = False
        self._stop_event.set()
        self._close_retained_browsers()
        self._add_log("正在停止...")
        self._set_ui_state(False)

    def _close_retained_browsers(self):
        for browser in self._retained_browsers:
            browser.close()
        self._retained_browsers.clear()

    def stop_for_shutdown(self):
        """窗口退出时停止发布循环。"""
        self._publishing = False
        self._stop_event.set()
        self._close_retained_browsers()

    def _set_ui_state(self, publishing: bool):
        self.publish_btn.setEnabled(not publishing)
        self.pause_btn.setEnabled(publishing)
        self.stop_btn.setEnabled(publishing)
        self.progress_bar.setVisible(publishing)
        self.config_card.select_files_btn.setEnabled(not publishing)
        self.config_card.select_folder_btn.setEnabled(not publishing)

    @Slot(int, int, str)
    def _on_task_progress(self, current, total, message):
        self.progress_label.setText(f"{current+1}/{total}")
        self._add_log(message)

    @Slot(float, str)
    def _update_progress(self, progress, message):
        self.progress_bar.setValue(int(progress * 100))

    @Slot(str, str)
    def _add_log_safe(self, message, level):
        self._add_log(message, level)

    @Slot(str, bool, str)
    def _on_single_done(self, filename, success, message):
        if success:
            self._add_log(f"✅ {filename}: {message}", "success")
        else:
            self._add_log(f"❌ {filename}: {message}", "error")

    @Slot(int, int)
    def _on_all_done(self, total, success_count):
        self._publishing = False
        self._set_ui_state(False)
        self.progress_label.setText("")
        level = "success" if success_count == total else "warning"
        self._add_log(f"发布完成: {success_count}/{total} 成功", level)
        if success_count == total:
            InfoBar.success("完成", f"发布完成: {success_count}/{total} 成功",
                            position=InfoBarPosition.TOP, parent=self)
        else:
            InfoBar.warning("发布未完成", f"仅 {success_count}/{total} 个视频发布成功，请查看日志",
                            position=InfoBarPosition.TOP, parent=self, duration=8000)
        self.config_card.clear_video_selection()
