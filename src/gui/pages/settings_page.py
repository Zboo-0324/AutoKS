"""
设置页面
浏览器、发布策略、视频处理、AI 配置。
"""

import threading
from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QWidget
from PySide6.QtCore import Qt, QMetaObject, Q_ARG, Slot
from qfluentwidgets import (
    SubtitleLabel, BodyLabel, StrongBodyLabel,
    SimpleCardWidget, SwitchButton, SpinBox,
    LineEdit, PlainTextEdit, PrimaryPushButton, PushButton,
    FluentIcon as FIF, InfoBar, InfoBarPosition, ScrollArea,
    ComboBox,
)
from src.config import app_config


class SettingGroup(SimpleCardWidget):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)
        header = StrongBodyLabel(title)
        header.setStyleSheet("font-size: 14px;")
        layout.addWidget(header)
        self.content_layout = QVBoxLayout()
        layout.addLayout(self.content_layout)

    def add_row(self, label: str, widget, desc: str = None):
        row = QHBoxLayout()
        lbl = BodyLabel(label)
        lbl.setFixedWidth(180)
        row.addWidget(lbl)
        row.addWidget(widget)
        if desc:
            d = BodyLabel(desc)
            d.setStyleSheet("color: #999; font-size: 11px;")
            row.addWidget(d)
        row.addStretch()
        self.content_layout.addLayout(row)


class SettingsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._init_preset()

    def _setup_ui(self):
        scroll = ScrollArea()
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)
        layout.addWidget(SubtitleLabel("设置"))

        # 浏览器
        bg = SettingGroup("浏览器设置")
        self.headless_switch = SwitchButton()
        self.headless_switch.setChecked(app_config.headless)
        bg.add_row("无头模式", self.headless_switch, "开启后浏览器不可见")
        layout.addWidget(bg)

        # 发布策略
        pg = SettingGroup("发布策略")
        self.interval_min = SpinBox(); self.interval_min.setRange(5, 300)
        self.interval_min.setValue(app_config.publish_interval_min); self.interval_min.setSuffix(" 秒")
        pg.add_row("发布间隔最小", self.interval_min)
        self.interval_max = SpinBox(); self.interval_max.setRange(5, 300)
        self.interval_max.setValue(app_config.publish_interval_max); self.interval_max.setSuffix(" 秒")
        pg.add_row("发布间隔最大", self.interval_max)
        self.round_count = SpinBox(); self.round_count.setRange(1, 100)
        self.round_count.setValue(app_config.round_count); self.round_count.setSuffix(" 个")
        pg.add_row("每轮发布数量", self.round_count)
        self.daily_limit = SpinBox(); self.daily_limit.setRange(1, 100)
        self.daily_limit.setValue(app_config.daily_limit); self.daily_limit.setSuffix(" 个/天")
        pg.add_row("每日发布上限", self.daily_limit)
        layout.addWidget(pg)

        # 视频
        vg = SettingGroup("视频设置")
        self.video_dir = LineEdit(); self.video_dir.setText(app_config.video_dir); self.video_dir.setFixedWidth(300)
        vg.add_row("默认视频目录", self.video_dir)
        self.watermark_text = LineEdit()
        self.watermark_text.setText(app_config.get("video", "watermark_text", fallback=""))
        self.watermark_text.setPlaceholderText("留空则不添加水印")
        self.watermark_text.setFixedWidth(300)
        vg.add_row("水印文字", self.watermark_text)
        layout.addWidget(vg)

        # AI
        ag = SettingGroup("AI 配置")
        self.ai_preset = ComboBox()
        self.ai_preset.addItem("Agnes AI（默认）", userData="agnes")
        self.ai_preset.addItem("OpenAI", userData="openai")
        self.ai_preset.addItem("自定义", userData="custom")
        self.ai_preset.currentIndexChanged.connect(self._on_preset_changed)
        ag.add_row("AI 服务", self.ai_preset, "选择预设或自定义")

        self.ai_url = LineEdit(); self.ai_url.setText(app_config.ai_api_url)
        self.ai_url.setPlaceholderText("https://apihub.agnes-ai.com/v1/chat/completions")
        self.ai_url.setFixedWidth(400)
        ag.add_row("API 地址", self.ai_url)
        self.ai_key = LineEdit(); self.ai_key.setText(app_config.ai_api_key_ref)
        self.ai_key.setPlaceholderText("API Key（将加密存储）")
        self.ai_key.setFixedWidth(300)
        self.ai_key.setEchoMode(LineEdit.EchoMode.Password)

        # API Key + 确认按钮（加载模型列表）
        key_widget = QWidget()
        key_row = QHBoxLayout(key_widget)
        key_row.setContentsMargins(0, 0, 0, 0)
        key_row.addWidget(self.ai_key)
        self.load_models_btn = PushButton(FIF.SYNC, "确认")
        self.load_models_btn.setFixedWidth(90)
        self.load_models_btn.clicked.connect(self._load_models)
        key_row.addWidget(self.load_models_btn)
        key_row.addStretch()
        ag.add_row("API Key", key_widget)

        # 模型选择（下拉框）
        self.ai_model = ComboBox()
        self.ai_model.setFixedWidth(250)
        current_model = app_config.get("ai", "model", fallback="")
        if current_model:
            self.ai_model.addItem(current_model, userData=current_model)
        ag.add_row("模型", self.ai_model)

        self.ai_title_prompt = PlainTextEdit()
        self.ai_title_prompt.setPlainText(app_config.get(
            "ai", "title_prompt",
            fallback=app_config.get("ai", "prompt", fallback=""),
        ))
        self.ai_title_prompt.setPlaceholderText(
            "可使用变量：{product_name}、{product_desc}、{price}、{sales_info}、{praise_rate}"
        )
        self.ai_title_prompt.setFixedHeight(90)
        self.ai_title_prompt.setFixedWidth(500)
        ag.add_row("标题生成提示词", self.ai_title_prompt)

        self.ai_description_prompt = PlainTextEdit()
        self.ai_description_prompt.setPlainText(app_config.get(
            "ai", "description_prompt",
            fallback="生成自然可信的快手带货文案，结尾添加2-4个相关话题，话题最多4个。",
        ))
        self.ai_description_prompt.setPlaceholderText(
            "可使用变量：{product_name}、{product_desc}、{price}、{sales_info}、{praise_rate}"
        )
        self.ai_description_prompt.setFixedHeight(120)
        self.ai_description_prompt.setFixedWidth(500)
        ag.add_row("描述生成提示词", self.ai_description_prompt, "最终输出会自动限制为最多4个话题")

        # 测试按钮
        test_row = QHBoxLayout()
        test_row.addSpacing(180)
        self.test_btn = PushButton(FIF.ROBOT, "测试连接")
        self.test_btn.clicked.connect(self._test_ai)
        test_row.addWidget(self.test_btn)
        test_row.addStretch()
        ag.content_layout.addLayout(test_row)
        layout.addWidget(ag)

        # 保存
        save_btn = PrimaryPushButton(FIF.SAVE, "保存设置")
        save_btn.setFixedWidth(120)
        save_btn.clicked.connect(self._save)
        layout.addWidget(save_btn)
        layout.addStretch()

        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _init_preset(self):
        """初始化 AI 预设选择框。"""
        from src.ai.generator import AIGenerator
        current_url = app_config.ai_api_url
        # 根据当前 URL 判断预设
        for key, preset in AIGenerator.PRESETS.items():
            if preset["url"] == current_url:
                idx = self.ai_preset.findData(key)
                if idx >= 0:
                    self.ai_preset.setCurrentIndex(idx)
                return
        # 无匹配预设，设为自定义
        self.ai_preset.setCurrentIndex(self.ai_preset.findData("custom"))

    def _on_preset_changed(self):
        """AI 预设变更时更新 API 地址。"""
        from src.ai.generator import AIGenerator
        preset_key = self.ai_preset.currentData()
        if preset_key and preset_key != "custom":
            preset = AIGenerator.PRESETS.get(preset_key, {})
            if preset.get("url"):
                self.ai_url.setText(preset["url"])
            if preset.get("model"):
                # 清空并添加预设模型
                self.ai_model.clear()
                self.ai_model.addItem(preset["model"], userData=preset["model"])

    def _load_models(self):
        """从 API 加载可用模型列表。"""
        import requests
        from src.ai.generator import AIGenerator

        api_url = self.ai_url.text().strip()
        api_key = self.ai_key.text().strip()

        if not api_url or not api_key:
            InfoBar.warning("提示", "请先填写 API 地址和 API Key",
                           position=InfoBarPosition.TOP, parent=self)
            return

        models_url = AIGenerator.models_url(api_url)

        def _fetch():
            try:
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                }
                response = requests.get(models_url, headers=headers, timeout=30)
                response.raise_for_status()
                result = response.json()

                models = []
                if "data" in result:
                    for item in result["data"]:
                        model_id = item.get("id", "")
                        if model_id:
                            models.append(model_id)

                QMetaObject.invokeMethod(
                    self, "_on_models_loaded",
                    Qt.ConnectionType.QueuedConnection,
                    Q_ARG(str, ",".join(models)),
                )
            except Exception as e:
                QMetaObject.invokeMethod(
                    self, "_on_models_error",
                    Qt.ConnectionType.QueuedConnection,
                    Q_ARG(str, str(e)),
                )

        self.load_models_btn.setEnabled(False)
        self.load_models_btn.setText("加载中...")
        threading.Thread(target=_fetch, daemon=True).start()

    @Slot(str)
    def _on_models_loaded(self, models_str):
        """模型列表加载完成。"""
        self.load_models_btn.setEnabled(True)
        self.load_models_btn.setText("确认")

        models = [m for m in models_str.split(",") if m]
        if not models:
            InfoBar.warning("提示", "未获取到可用模型",
                           position=InfoBarPosition.TOP, parent=self)
            return

        # 保存当前选中的模型
        current_model = self.ai_model.currentData() or self.ai_model.currentText()

        # 清空并填充模型列表
        self.ai_model.clear()
        for model in models:
            self.ai_model.addItem(model, userData=model)

        # 尝试恢复之前选中的模型
        if current_model:
            idx = self.ai_model.findData(current_model)
            if idx >= 0:
                self.ai_model.setCurrentIndex(idx)

        InfoBar.success("成功", f"已加载 {len(models)} 个模型",
                       position=InfoBarPosition.TOP, parent=self)

    @Slot(str)
    def _on_models_error(self, error_msg):
        """模型列表加载失败。"""
        self.load_models_btn.setEnabled(True)
        self.load_models_btn.setText("确认")
        InfoBar.error("失败", f"加载模型列表失败: {error_msg}",
                     position=InfoBarPosition.TOP, parent=self)

    def _save(self):
        app_config.set("browser", "headless", str(self.headless_switch.isChecked()).lower())
        app_config.set("publish", "interval_min", str(self.interval_min.value()))
        app_config.set("publish", "interval_max", str(self.interval_max.value()))
        app_config.set("publish", "round_count", str(self.round_count.value()))
        app_config.set("publish", "daily_limit_per_account", str(self.daily_limit.value()))
        app_config.set("video", "video_dir", self.video_dir.text())
        app_config.set("video", "watermark_text", self.watermark_text.text())
        app_config.set("ai", "api_url", self.ai_url.text())
        app_config.set("ai", "api_key_ref", self.ai_key.text())
        app_config.set("ai", "model", self.ai_model.currentData() or self.ai_model.currentText())
        app_config.set("ai", "title_prompt", self.ai_title_prompt.toPlainText().strip())
        app_config.set("ai", "description_prompt", self.ai_description_prompt.toPlainText().strip())
        app_config.save()
        InfoBar.success("成功", "设置已保存", position=InfoBarPosition.TOP, parent=self)

    def _test_ai(self):
        """测试 AI 连接。"""
        from src.ai.generator import AIGenerator
        model = self.ai_model.currentData() or self.ai_model.currentText()
        api_key = self.ai_key.text().strip()
        api_url = self.ai_url.text().strip()
        if not api_key or not api_url or not model:
            InfoBar.warning("提示", "请完整填写 API 地址、API Key 和模型",
                           position=InfoBarPosition.TOP, parent=self)
            return
        gen = AIGenerator(api_key, api_url, model)

        def _test():
            result = gen.test_connection()
            level = "success" if result["success"] else "error"
            QMetaObject.invokeMethod(
                self, "_show_test_result",
                Qt.ConnectionType.QueuedConnection,
                Q_ARG(bool, result["success"]),
                Q_ARG(str, result["message"]),
            )

        self.test_btn.setEnabled(False)
        self.test_btn.setText("测试中...")
        threading.Thread(target=_test, daemon=True).start()

    def _show_test_result(self, success, message):
        self.test_btn.setEnabled(True)
        self.test_btn.setText("测试连接")
        if success:
            InfoBar.success("成功", message, position=InfoBarPosition.TOP, parent=self)
        else:
            InfoBar.error("失败", message, position=InfoBarPosition.TOP, parent=self)
