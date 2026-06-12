"""
快手创作者平台页面元素选择器
=================================
如果快手页面更新导致自动化失败，优先检查这里。
选择器基于 2026-06 实际页面分析，如有变更请更新。

快手创作者平台使用 Ant Design + 自定义组件，
class 名称中含 hash 后缀（如 _upload-btn_1j3uy_87），
更新后 hash 可能变化，需用部分匹配或更稳定的选择器。
"""

# ============ URL ============

# 创作者平台首页（未登录时会重定向到 /profile）
HOME_URL = "https://cp.kuaishou.com"

# 视频发布页
PUBLISH_VIDEO_URL = "https://cp.kuaishou.com/article/publish/video"

# 快手小店
SHOP_URL = "https://s.kwaixiaodian.com"
SHOP_VIDEO_LIST_API = "/gateway/short/video/b/pc/ownVideo/list"

# ============ 登录检测 ============

# 登录页 URL 特征（登录成功后会跳转离开此路径）
LOGIN_URL_PATTERN = "/profile"

# ============ 视频上传 ============

# 文件上传 input（type=file，accept=video/*）
FILE_INPUT = 'css:input[type="file"][accept*="video"]'

# 上传按钮（"上传视频"按钮）
UPLOAD_BTN = 'css:button[class*="upload-btn"]'

# 上传进度（待确认具体选择器）
UPLOAD_PROGRESS = 'css:[class*="upload-progress"], [class*="progress"]'

# 上传成功标识（待确认）
UPLOAD_SUCCESS = 'css:[class*="upload-success"], [class*="complete"]'

# 上传失败标识
UPLOAD_FAIL = 'css:[class*="upload-error"], [class*="upload-fail"]'

# ============ 视频信息填写 ============

# 标题输入框（待确认 - 可能是 contenteditable 或 input）
TITLE_INPUT = 'css:[class*="title"] input, [class*="title"] [contenteditable="true"]'

# 描述输入框（待确认）
DESC_INPUT = 'css:[class*="desc"] textarea, [class*="desc"] [contenteditable="true"], [class*="content"] [contenteditable="true"]'

# 话题标签输入（待确认）
TOPIC_INPUT = 'css:[class*="topic"] input, [class*="tag"] input'

# 封面选择区域（待确认）
COVER_AREA = 'css:[class*="cover"]'

# ============ 发布 ============

# 发布按钮
PUBLISH_BTN = 'css:.publish-button, button[class*="publish"]'

# 发布成功标识（待确认）
PUBLISH_SUCCESS = 'css:[class*="success"], [class*="toast-success"]'

# 发布失败标识
PUBLISH_FAIL = 'css:[class*="error"], [class*="toast-error"]'

# 弹窗确认按钮
DIALOG_CONFIRM = 'css:.el-button--primary, .confirm__btn'

# 弹窗取消按钮
DIALOG_CANCEL = 'css:.el-button--default, .cancel__btn'

# ============ 通用 ============

# Ant Design 标签页
TAB_BTN = 'css:.ant-tabs-tab-btn'

# Element UI 对话框
EL_DIALOG = 'css:.el-dialog'

# 验证码/人机验证
CAPTCHA = 'css:[class*="captcha"], [class*="verify"]'
