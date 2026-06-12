# AutoKS 项目指南

> 快手自动发布桌面工具。浏览器自动化模拟人工操作，批量发布视频并挂载商品链接。

## 技术栈

- Python 3.10+ / PySide6 + qfluentwidgets（PyPI: `PySide6-Fluent-Widgets`, 导入: `qfluentwidgets`）
- DrissionPage 浏览器自动化
- ffmpeg 视频处理（外部二进制）
- SQLite 数据存储（WAL 模式，线程本地连接）
- loguru 日志 / cryptography 加密

## 项目结构

```
src/
├── main.py                  # 程序入口
├── config.py                # 配置管理（config.ini）
├── gui/
│   ├── main_window.py       # FluentWindow 主窗口 + 导航栏拖拽
│   ├── pages/
│   │   ├── home_page.py     # 首页仪表盘（统计卡片，showEvent 刷新）
│   │   ├── account_page.py  # 账号管理（添加/删除/登录，showEvent 刷新）
│   │   ├── publish_page.py  # 视频发布（配置+日志+进度条）
│   │   ├── product_page.py  # 商品管理（自有/联盟，筛选+搜索）
│   │   └── settings_page.py # 设置（浏览器/策略/AI/水印）
│   └── components/
│       └── account_card.py  # 账号卡片组件
├── core/
│   ├── auth.py              # 扫码登录 + cookies 管理
│   ├── browser.py           # 浏览器管理（DrissionPage）
│   ├── publisher.py         # 视频发布逻辑
│   ├── product.py           # 商品 CRUD
│   ├── scheduler.py         # 任务调度 + 崩溃恢复
│   └── selectors.py         # 页面元素选择器
├── video/
│   ├── processor.py / watermark.py / subtitle.py / editor.py
├── ai/
│   └── generator.py         # AI 标题/描述生成
└── utils/
    ├── database.py          # SQLite（表：accounts, products, publish_tasks, publish_attempts, publish_logs）
    ├── logger.py            # loguru 日志配置
    └── security.py          # cookies/API Key 加解密
```

## GUI 框架规范

- 使用 PySide6，不要用 PyQt6 或 tkinter
- 包名 `PySide6-Fluent-Widgets`，导入名 `qfluentwidgets`
- 主窗口继承 `FluentWindow`，图标用 `FluentIcon as FIF`
- 按钮：`PrimaryPushButton`（主操作）、`PushButton`（次要）
- 卡片：`SimpleCardWidget`
- 弹窗：`Dialog`、`MessageBox`、`InfoBar`

## 已知坑点（必读）

### ComboBox.addItem 参数顺序

qfluentwidgets 的 `ComboBox.addItem` 签名是 `(text, icon=None, userData=None)`，**第二参数是 icon 不是 data**。传数据必须用关键字参数：

```python
# ❌ 错误 — 整数会被当 icon，导致 AttributeError: 'int' object has no attribute 'icon'
combo.addItem("选项", 123)

# ✅ 正确
combo.addItem("选项", userData=123)
```

### 线程更新 UI

子线程不能直接操作 Qt 控件，必须通过信号槽或 `QMetaObject.invokeMethod`：

```python
QMetaObject.invokeMethod(
    self, "_on_callback",
    Qt.ConnectionType.QueuedConnection,
    Q_ARG(int, value),
)
```

### 页面数据刷新

页面需要在 `showEvent` 中主动刷新数据，否则切换页面后数据不更新：

```python
def showEvent(self, event):
    super().showEvent(event)
    self._refresh_data()
```

## 数据库表

| 表名 | 用途 | 关键字段 |
|------|------|----------|
| `accounts` | 账号 | id, name, user_id, login_status, cookies_encrypted |
| `products` | 商品 | id, account_id, source(own/alliance), product_name, price |
| `publish_tasks` | 发布任务 | id, account_id, video_path, status(pending/success/failed) |
| `publish_attempts` | 发布尝试 | id, task_id, stage, status, error_msg |
| `publish_logs` | 发布日志 | id, account_id, video_path, title, status |

## 当前进度（2026-06-11）

阶段一~三编码已完成，GUI 基本可用。详细进度见 `docs/progress.md`。

**已完成**: 账号登录、视频发布、商品管理、AI 标题生成、设置页面、多轮 UI bug 修复。

**待开发**: 完整发布流程测试、打包为 exe、更多 UI 美化。
