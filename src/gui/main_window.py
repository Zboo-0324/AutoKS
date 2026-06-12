"""
主窗口
FluentWindow 主窗口，包含导航和各页面，支持导航栏拖拽拉伸。
"""

import threading

from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from qfluentwidgets import (
    FluentWindow, FluentIcon as FIF, NavigationItemPosition,
    NavigationWidget,
)
from src.gui.pages.home_page import HomePage
from src.gui.pages.account_page import AccountPage
from src.gui.pages.publish_page import PublishPage
from src.gui.pages.product_page import ProductPage
from src.gui.pages.settings_page import SettingsPage

# 导航栏默认宽度
NAV_DEFAULT_WIDTH = 180
NAV_MIN_WIDTH = 48
NAV_MAX_WIDTH = 260


class DragHandle(QWidget):
    """导航栏右侧可拖拽分隔条。"""

    def __init__(self, nav_interface, parent=None):
        super().__init__(parent)
        self.nav = nav_interface
        self.panel = nav_interface.panel
        self.setFixedWidth(5)
        self.setCursor(QCursor(Qt.CursorShape.SplitHCursor))
        self._pressing = False
        self._start_x = 0
        self._start_w = NAV_DEFAULT_WIDTH
        self.setStyleSheet(
            "DragHandle { background: transparent; }"
            "DragHandle:hover { background: palette(highlight); }"
        )

    def _apply_width(self, width: int):
        """直接设置面板宽度，同步 NavigationInterface 和子控件。"""
        self.panel.expandWidth = width
        setattr(NavigationWidget, 'EXPAND_WIDTH', width - 10)
        self.panel.resize(width, self.panel.height())
        # 同步 NavigationInterface 的固定宽度
        self.nav.setFixedWidth(width)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._pressing = True
            self._start_x = e.globalPosition().x()
            self._start_w = self.panel.expandWidth
            e.accept()

    def mouseMoveEvent(self, e):
        if self._pressing:
            dx = e.globalPosition().x() - self._start_x
            new_w = int(max(NAV_MIN_WIDTH, min(NAV_MAX_WIDTH, self._start_w + dx)))
            self._apply_width(new_w)
            e.accept()

    def mouseReleaseEvent(self, e):
        self._pressing = False
        e.accept()


class MainWindow(FluentWindow):
    """AutoKS 主窗口。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoKS - 快手自动发布工具")
        self.resize(1060, 700)
        self.setMinimumSize(800, 500)

        # 固定导航栏展开宽度，不受窗口大小影响
        self.navigationInterface.setExpandWidth(NAV_DEFAULT_WIDTH)
        self.navigationInterface.panel.setExpandWidth(NAV_DEFAULT_WIDTH)
        self.navigationInterface.panel.setMinimumExpandWidth(0)

        # 创建页面
        self.homePage = HomePage()
        self.homePage.setObjectName("homePage")
        self.accountPage = AccountPage()
        self.accountPage.setObjectName("accountPage")
        self.publishPage = PublishPage()
        self.publishPage.setObjectName("publishPage")
        self.productPage = ProductPage()
        self.productPage.setObjectName("productPage")
        self.settingsPage = SettingsPage()
        self.settingsPage.setObjectName("settingsPage")

        self._setup_navigation()
        self._setup_drag_handle()
        self.stackedWidget.setCurrentWidget(self.homePage)

    def _setup_navigation(self):
        self.addSubInterface(self.homePage, FIF.HOME, "首页")
        self.addSubInterface(self.accountPage, FIF.PEOPLE, "账号管理")
        self.addSubInterface(self.publishPage, FIF.VIDEO, "视频发布")
        self.addSubInterface(self.productPage, FIF.SHOPPING_CART, "商品管理")
        self.addSubInterface(
            self.settingsPage, FIF.SETTING, "设置",
            position=NavigationItemPosition.BOTTOM
        )

    def _setup_drag_handle(self):
        """在导航栏和内容区之间插入可拖拽的分隔条。"""
        handle = DragHandle(self.navigationInterface, self)
        self.hBoxLayout.insertWidget(1, handle)

    def closeEvent(self, e):
        from src.core.browser import close_all_active_browsers
        from src.core.scheduler import scheduler
        from src.utils.database import close_connection

        self.publishPage.stop_for_shutdown()
        scheduler.stop()
        threading.Thread(target=close_all_active_browsers, daemon=True).start()
        close_connection()
        super().closeEvent(e)
