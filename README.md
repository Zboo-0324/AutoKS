# AutoKS - 快手自动发布工具

一款桌面工具，实现快手视频的自动批量发布，并将快手小店商品链接挂载到视频上。

## 功能特性

### 核心功能
- 🔐 **账号管理** - 多账号隔离，独立浏览器 Profile，DPAPI 加密存储
- 📹 **视频发布** - 自动上传、填写标题/描述、挂载商品、一键发布
- 📦 **商品管理** - 自有商品（快手小店）+ 联盟商品（好物联盟）双模式
- 🤖 **AI 生成** - 自动生成视频标题和描述（支持多种 AI API）
- 🎬 **视频处理** - 水印、字幕、封面文字、随机微调

### 批量 & 调度
- 📋 **批量发布** - 支持文件夹批量选择，队列自动执行
- ⏱️ **发布策略** - 可配置发布间隔、每轮数量、每日上限
- ⏰ **定时发布** - 支持定时和每日重复发布
- 🔄 **崩溃恢复** - 任务持久化，重启自动恢复中断任务
- 🛡️ **安全控制** - 预览确认、暂停/继续/停止、结果未知保护

### GUI
- 🎨 **Fluent UI** - PySide6 + PyQt-Fluent-Widgets，Windows 11 风格
- 📊 **仪表盘** - 账号统计、任务统计、发布成功率

## 快速开始

### 环境要求
- Windows 10/11
- Python 3.10+
- Chrome 浏览器（DrissionPage 自动管理）

### 安装

```bash
# 克隆项目
git clone <repo-url>
cd AutoKS

# 创建虚拟环境
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

### 运行

```bash
python src/main.py
```

### 打包

```bash
# 方式一：运行打包脚本
build.bat

# 方式二：手动打包
pip install PyInstaller
python -m PyInstaller build.spec --clean --noconfirm
```

## 使用流程

1. **添加账号** - 点击「添加账号」→ 扫码登录 → 自动保存
2. **添加商品** - 手动添加或从 JSON 导入商品
3. **发布视频** - 选择账号和视频 → 填写标题/描述（可 AI 生成）→ 关联商品 → 开始发布
4. **查看结果** - 在仪表盘查看发布统计和日志

## 项目结构

```
AutoKS/
├── src/
│   ├── main.py              # 入口
│   ├── config.py            # 配置管理
│   ├── core/                # 核心逻辑
│   │   ├── auth.py          # 登录认证
│   │   ├── browser.py       # 浏览器管理
│   │   ├── publisher.py     # 视频发布
│   │   ├── scheduler.py     # 任务调度
│   │   ├── product.py       # 商品管理
│   │   └── selectors.py     # 页面选择器
│   ├── gui/                 # GUI 界面
│   │   ├── main_window.py   # 主窗口
│   │   ├── components/      # 组件
│   │   └── pages/           # 页面
│   ├── video/               # 视频处理
│   │   ├── processor.py     # ffmpeg 封装
│   │   ├── watermark.py     # 水印
│   │   ├── subtitle.py      # 字幕
│   │   └── editor.py        # 编辑
│   ├── ai/                  # AI 生成
│   │   └── generator.py     # 内容生成
│   └── utils/               # 工具
│       ├── database.py      # 数据库
│       ├── logger.py        # 日志
│       └── security.py      # 安全
├── data/                    # 数据目录
├── config.ini               # 配置文件
├── requirements.txt         # 依赖
├── build.spec               # 打包配置
└── build.bat                # 打包脚本
```

## 配置说明

配置文件 `config.ini`：

```ini
[browser]
headless = false          # 无头模式

[publish]
interval_min = 20         # 发布间隔最小（秒）
interval_max = 30         # 发布间隔最大（秒）
round_count = 2           # 每轮发布数量
daily_limit_per_account = 20  # 每日发布上限

[video]
video_dir = ./data/videos/
watermark_text =          # 水印文字

[ai]
api_url =                 # AI API 地址
api_key_ref =             # API Key（加密存储）
model = default           # 模型名称
```

## 注意事项

- ⚠️ 批量发布需遵守快手平台规则，避免触发风控
- 🔒 cookies 和 API Key 使用 Windows DPAPI 加密存储
- 📝 日志自动脱敏，不输出敏感信息
- 🔄 页面选择器可能随快手更新失效，需定期维护 `selectors.py`

## 技术栈

| 组件 | 技术 |
|------|------|
| GUI | PySide6 + PySide6-Fluent-Widgets |
| 浏览器自动化 | DrissionPage |
| 视频处理 | ffmpeg + Pillow |
| 数据库 | SQLite |
| 日志 | loguru |
| 加密 | Windows DPAPI (cryptography) |
