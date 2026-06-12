# 传说AI v7.8 逆向分析完整记录

## 项目信息

| 项目 | 内容 |
|------|------|
| 目标 | 传说AI v7.8.qp.exe |
| 类型 | 快手电商自动化工具 |
| 比赛类型 | 逆向实验室 - 卡密机制研究 |
| 分析日期 | 2026-06-12 |
| 工具 | Frida 17.12.0, Python 3, xxd |

---

## 一、文件清单

```
e:/KS/Demo/
├── 传说AI v7.8.qp.exe    # 主程序 (34MB, QVM 360加壳)
├── login.exe              # 登录模块 (1.2MB, MFC+CEF)
├── RSCProject.dll         # V8 JavaScript引擎封装 (5.6MB)
├── int.dat                # SoundTouch音频处理库 (277KB)
├── lic.ini                # 卡密配置文件
├── options.ini            # 应用配置（AI参数、编辑器参数）
├── LibPath.ini            # CEF浏览器库路径配置
├── log.txt                # CEF运行日志
├── aria2c.exe             # 下载工具
├── ffmpeg.exe             # 视频处理工具
├── CEFlib/                # Chromium Embedded Framework
│   ├── FBrowserVIP.dll    # 浏览器自动化核心 (4MB, 含libcurl+OpenSSL)
│   ├── FBrowserCEF3lib.dll
│   ├── libcef.dll
│   ├── FBroSubprocess.exe
│   └── ...
├── Platform/<hash>/       # 每个快手账号独立目录
│   ├── ck.ini             # Cookie数据（URL编码）
│   ├── up.ini             # URL配置和Cookie
│   ├── xd.ini             # 快手小店Cookie
│   ├── LocalPrefs.json    # 浏览器本地配置
│   └── UserData/          # 用户数据（Widevine DRM等）
└── bin/                   # FFmpeg全家桶
```

---

## 二、卡密配置文件 (lic.ini)

```ini
[info_2]
rtcs=1
key=<卡密值，要求长度>32位>
```

- `rtcs`: 固定值 `1`
- `key`: 卡密值，空值时程序直接提示"卡密不存在"

---

## 三、协议分析

### 3.1 通信参数

| 参数 | 值 |
|------|-----|
| 服务器IP | `110.42.110.96` |
| 端口 | `8080` |
| 协议 | 自定义TCP二进制协议 |
| 传输层 | 明文TCP（非TLS/SSL） |
| 服务器归属 | 华为云 (ecs-110-42-110-96) |

### 3.2 协议格式

```
发送格式: [4字节长度 Little-Endian] [加密数据]
接收格式: [4字节长度 Little-Endian] [加密数据]
```

### 3.3 通信流程（3次握手）

```
客户端                          服务器 (110.42.110.96:8080)
  │                                │
  │─── CONNECT (TCP) ────────────>│
  │─── 请求1 (116字节) ──────────>│  会话建立/握手
  │<── 响应1 (144字节) ───────────│  会话数据
  │─── CLOSE ────────────────────>│
  │                                │
  │─── CONNECT (TCP) ────────────>│
  │─── 请求2 (117字节) ──────────>│  中间验证
  │<── 响应2 (37字节) ────────────│  状态数据
  │─── CLOSE ────────────────────>│
  │                                │
  │─── CONNECT (TCP) ────────────>│
  │─── 请求3 (325字节) ──────────>│  卡密验证
  │<── 响应3 (16字节) ────────────│  验证结果
  │─── CLOSE ────────────────────>│
  │                                │
  │ [显示验证结果: 通过/卡密不存在]
```

### 3.4 请求结构

```
字节 0-3:  数据长度 (Little-Endian, 不含自身4字节)
字节 4-7:  时间戳/计数器 (Little-Endian, 每次递增)
字节 8+:   AES加密的请求数据
```

**请求时间戳分析**:
```
请求1: bytes 4-7 = 0x163e65b1 = 373188017
请求2: bytes 4-7 = 0x163e65b7 = 373188023 (差值: +6)
请求3: bytes 4-7 = 0x163e6445 = 373187653 (差值: -370)
```

### 3.5 响应结构

```
响应1: 144字节 - 会话数据/密钥交换
响应2: 37字节  - 中间状态数据
响应3: 16字节  - 验证结果 (恰好1个AES块)
```

### 3.6 加密分析

| 分析项 | 结果 |
|--------|------|
| XOR分析 | **排除** — req1 XOR req2 无零字节，非简单XOR |
| 块大小 | 16字节（符合AES块大小） |
| 算法推测 | AES-ECB 或 AES-CBC |
| 密钥来源 | 内嵌于QVM加壳代码中，无法静态提取 |

### 3.7 捕获的协议数据

**请求1** (116字节):
```
70000000b1653e16a3bbe9e438d46ffe5da1e73578107a5f40487572157008
e4d4761df9c82b164902ccffdaa8e9f62d4b54f66c3cc3f119098c83593989
b3b1416d5ac6a2adc1cc733468e18557e6963f9b3f0cadce8b84a21ea39508
973285e40c936f5ea9021733aec4d448daf64b1ae1c5c0
```

**请求2** (117字节):
```
71000000b7653e165d5a3ec19921add7773418123a51a305c0111614a302ed
8990a9876aa98986cb1f1b1798ce4d5a7e40a24cb20e2e2f0f208be6961346
ec91f6fe7e5cc3c205be8553b1d3268a294148c771ebb3987a0040dfb78b16
8f438cdd143d120174df1ae6b62276c69b3ac17127 8dd738
```

**请求3** (325字节):
```
4101000045643e16580de85f24988e1e035813bf954111af658be6d2638d71b
3227dbd1946bf7e526953fedf4aa6c18078b55463c8fef3d8ea8e5c31ab1aa2
d32ad75fbeb475b75382666b3c94d1cc6b5ea7459ae60dc29144177404dae1b
ae48df53b1f2731748e54f35d7fb75a049f0786b1b916109946e9a68accd913
0046fd381ca8db56607a02a33c1ee2e972d8c1a7eb2950fc3525477ae209afba
2238a43a27ec0bc0892985727be39287dad10e4495c52bb5845d7bc9072be9e3
72947294def7a59383ae822a6dd177f0aafd804e131c294 8b6a60d15aea8312
f9362c2dd042dd1b6055d30bc9d68b4c054f3aae87bcb8208d12b1e3dd946be9
1ca05777636331fcd97d8433d05c0e36b14ccd38ac1dcc7afad919cc12445c9d
07585206cba4c05828dd13a2bf18f2310e045e4bfd22e32918924243e7aabe0d
aa1757c8e640007
```

**响应1** (144字节):
```
3394cbbfb3d613637622baec43b2469ac4708cf7b95114d6db1fb405e1a70546
75e1fe5d6adc521ff80ca279a42f3186750346ae876e708a47b7a9423b849b74
f7282ab668d8b1803f709293a81bdc457bd4c592c555a0135e749a215cdb585a
aa02ccbca75aca85187bc2bdee601a1e524474368d42c8ebd1d095ee08c6a35c
f3b6eda732bdf538c548aad43d2c1b49
```

**响应2** (37字节):
```
2ad349e0fb516b0e63440bbda5b431188d8e72a3fb40aa2358607e4d53b8dbc6
ddb140b521
```

**响应3** (16字节, 验证结果):
```
bee8d81e94a6c092617d0e9aaae7ee12
```

---

## 四、验证逻辑

### 4.1 启动流程

```
程序启动
  ↓
读取 lic.ini 的 key= 字段
  ↓
key为空?
  ├── 是 → 提示"卡密不存在"，退出
  └── 否 ↓
key长度 > 32?
  ├── 否 → 提示"卡密长度必须大于32位"
  └── 是 ↓
连接 110.42.110.96:8080
  ↓
发送3次加密请求 (AES)
  ↓
接收3次加密响应
  ↓
解密响应3，检查验证结果
  ├── 无效 → 提示"卡密不存在"，退出
  └── 有效 → 启动主界面
```

### 4.2 关键发现

- **无防重放保护**: 相同数据包可无限重放，服务器每次都接受
- **无时间戳验证**: 服务器不检查请求中的时间戳
- **服务器不响应HTTP**: 端口8080使用自定义协议
- **程序检测到无效卡密后立即退出**: ExitProcess被调用

---

## 五、功能架构分析

### 5.1 核心组件

```
┌─────────────────────────────────────────────────────┐
│                  传说AI v7.8.qp.exe                   │
│                  (主程序, QVM加壳)                     │
├─────────────────────────────────────────────────────┤
│                                                     │
│  ┌──────────────┐    ┌──────────────────────────┐  │
│  │  RSCProject  │    │     FBrowserVIP.dll       │  │
│  │  .dll        │    │  (CEF浏览器自动化核心)     │  │
│  │  (V8 JS引擎) │    │                          │  │
│  │              │    │  ┌────────────────────┐  │  │
│  │  执行JS脚本  │───>│  │  CEF (Chromium)    │  │  │
│  │  控制业务逻辑│    │  │  内嵌浏览器        │  │  │
│  │              │    │  └────────────────────┘  │  │
│  └──────────────┘    │                          │  │
│                      │  ┌────────────────────┐  │  │
│  ┌──────────────┐    │  │  Cookie管理器      │  │  │
│  │  login.exe   │    │  │  指纹伪装引擎      │  │  │
│  │  (登录模块)  │───>│  │  HTTP请求拦截      │  │  │
│  │              │    │  └────────────────────┘  │  │
│  └──────────────┘    └──────────────────────────┘  │
│                                                     │
├─────────────────────────────────────────────────────┤
│                   目标平台                           │
│  ┌──────────────────────────────────────────────┐  │
│  │  快手创作者平台 (cp.kuaishou.com)              │  │
│  │  快手小店 (s.kwaixiaodian.com)                 │  │
│  │  快手直播/视频管理                              │  │
│  └──────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────┘
```

### 5.2 浏览器自动化引擎 (FBrowserVIP.dll)

基于CEF (Chromium Embedded Framework) 的自定义浏览器自动化框架。

#### DOM操作函数
| 函数 | 功能 |
|------|------|
| `FBroBrowserFrameTianBiao_SetClick` | 点击元素 |
| `FBroBrowserFrameTianBiao_SetValue` | 设置输入框值 |
| `FBroBrowserFrameTianBiao_GetValue` | 获取输入框值 |
| `FBroBrowserFrameTianBiao_GetInnerHTML` | 获取元素HTML |
| `FBroBrowserFrameTianBiao_SetAttribute` | 设置元素属性 |
| `FBroBrowserFrameTianBiao_SetFocus` | 聚焦元素 |
| `FBroBrowserFrameTianBiao_SetInnerText` | 设置元素文本 |
| `FBroBrowserFrameTianBiao_DispatchEvent` | 触发DOM事件 |
| `FBroBrowserFrame_ExecuteJavaScript` | 执行JavaScript代码 |
| `FBroBrowserFrame_LoadURL` | 加载URL |
| `FBroBrowser_Reload` | 刷新页面 |
| `FBroBrowserFrame_GetURL` | 获取当前URL |
| `FBroBrowserFrame_GetText` | 获取页面文本 |

### 5.3 指纹伪装引擎 (FBroVIPControl_)

防止快手平台检测到自动化操作，共20+项伪装：

| 函数 | 伪装内容 |
|------|----------|
| `SetVirUserAgent` | User-Agent |
| `SetVirLanguages` | 浏览器语言 |
| `SetVirAppVersion` | 浏览器版本 |
| `SetCanvasFingerPrint_random` | Canvas指纹（随机） |
| `SetWebGLFingerPrint_random` | WebGL指纹（随机） |
| `SetAudioFingerPrint_random` | 音频指纹（随机） |
| `SetVirScreenHeightAndWidth` | 屏幕分辨率 |
| `SetVirDevicePixelRatio` | 设备像素比 |
| `SetVirTimeZone` | 时区 |
| `SetVirLongitudeAndLatitude` | 经纬度 |
| `SetVirWebdriver` | WebDriver检测标志 |
| `SetVirWebglvendor` | WebGL厂商 |
| `SetVirWebglrenderer` | WebGL渲染器 |
| `SetVirWebrtcIP` | WebRTC IP泄漏防护 |
| `SetVirHardwareConcurrency` | CPU核心数 |
| `SetVirDeviceMemory` | 设备内存大小 |
| `SetVirProduct` | navigator.product |
| `SetVirProductSub` | navigator.productSub |
| `SetSSLCipher` | SSL加密套件 |
| `SetVirCookieEnabled` | Cookie启用状态 |
| `SetVirJavaEnabled` | Java启用状态 |
| `SetVirOnLine` | 在线状态 |
| `SetVirOrientation` | 屏幕方向 |
| `SetVirKernel` | 内核信息 |

### 5.4 Cookie管理 (FBroCookieManager_)

| 函数 | 功能 |
|------|------|
| `SetCookie` | 设置Cookie |
| `DeleteCookies` | 删除Cookie |
| `VisitUrlCookies` | 访问指定URL的Cookie |
| `VisitAllCookies` | 访问所有Cookie |
| `FlushStore` | 持久化Cookie到磁盘 |

---

## 六、快手电商API端点

### 6.1 创作者平台

```
GET https://cp.kuaishou.com/rest/cp/creator/pc/home/userInfo
  → 获取创作者用户信息

GET https://cp.kuaishou.com/profile
  → 创作者主页
```

### 6.2 快手小店

```
GET https://s.kwaixiaodian.com/gateway/pc/workbench/service/stable/info
  → 获取工作台信息（店铺状态、订单等）

GET https://s.kwaixiaodian.com/gateway/short/video/b/pc/ownVideo/list?pageNum=1
  → 获取视频列表（分页）

GET https://s.kwaixiaodian.com/zone/les/bp
  → 小店区域/业务面板

GET https://login.kwaixiaodian.com/?biz=zone&redirect_url=https
  → 小店登录页面
```

### 6.3 Cookie认证字段

存储在 `Platform/<hash>/ck.ini` 和 `up.ini` 中：

| Cookie名 | 用途 | 示例值 |
|-----------|------|--------|
| `userId` | 快手用户ID | `3628166280` |
| `bUserId` | 快手B端用户ID | `1000477186326` |
| `did` | 设备ID | `web_3698ad2b06510a9fb...` |
| `kuaishou.web.cp.api_st` | 创作者平台Session Token | `ChZrdWFpc2hvdS53ZWIuY3A...` |
| `kuaishou.web.cp.api_ph` | 创作者平台Session Phone | `c70d690e8240e881...` |
| `kuaishou.shop.b_st` | 小店Session Token | `ChZrdWFpc2hvdS5zaG9wLmI...` |
| `kuaishou.shop.b_ph` | 小店Session Phone | `8b592911c0c2515f...` |
| `merchantSessionKey` | 商家Session Key | `1753339874223_d45370bbb5ac...` |
| `merchantSellerId` | 商家卖家ID | `3628166280` |
| `sid` | Session ID | `kuaishou.shop.b` |

---

## 七、小黄车挂载流程

### 7.1 登录流程

```
1. 读取 Platform/<hash>/ck.ini 中的Cookie数据
2. 通过 FBroCookieManager_SetCookie 注入Cookie到CEF浏览器
3. 加载 https://s.kwaixiaodian.com 自动登录
4. 验证登录状态（检查merchantSessionKey是否有效）
```

### 7.2 商品挂载流程

```
1. 加载商品管理页面
2. 通过 FBroBrowserFrame_ExecuteJavaScript 执行JS脚本
3. 通过 FBroBrowserFrameTianBiao_* 操作DOM:
   - SetClick: 点击"添加商品"按钮
   - SetValue: 输入商品链接/ID
   - SetClick: 点击"确认"按钮
4. 通过 FBroVIPControl_DispatchMouseEvent 模拟鼠标操作
5. 通过 FBroVIPControl_DispatchKeyEvent 模拟键盘操作
```

### 7.3 视频管理流程

```
1. 调用 API: /gateway/short/video/b/pc/ownVideo/list
2. 获取视频列表（分页）
3. 选择目标视频
4. 通过DOM操作关联商品到视频
5. 发布/更新视频
```

---

## 八、FBrowserVIP.dll 导出函数（授权相关）

| 函数名 | RVA | 用途 |
|--------|-----|------|
| `FBroBrowser_SetLicenceKey` | 0x000A2700 | 设置卡密 |
| `FBroBrowser_IsLicenceKey` | 0x000A2710 | 验证卡密是否有效 |
| `FBroBrowser_GetExpirationTime` | 0x000A2720 | 获取过期时间戳 |
| `FBroBrowser_GetRegistrationTime` | 0x000A2730 | 获取注册时间戳 |
| `FBroBrowser_GetMachineCode` | 0x00096580 | 获取硬件指纹 |
| `FBroBrowser_GetVersionStr` | 0x000A2740 | 获取版本字符串 |
| `FBroOnlineLicenseControl_SetKey` | 0x00080B40 | 在线验证卡密 |
| `FBroOnlineLicenseControl_GetError` | 0x00080F70 | 获取错误信息 |
| `FBroOnlineLicenseControl_GetShowLicenseType` | 0x00080C10 | 获取授权类型 |
| `FBroOnlineLicenseControl_GetShowLicenseStartDate` | 0x00080CA0 | 获取授权开始日期 |
| `FBroOnlineLicenseControl_GetShowLicenseEndDate` | 0x00080D30 | 获取授权结束日期 |
| `FBroOnlineLicenseControl_GetShowLicenseFunction` | 0x00080E50 | 获取授权功能列表 |
| `FBroOnlineLicenseControl_GetShowLicenseDevTool` | 0x00080DC0 | 获取DevTool权限 |
| `FBroOnlineLicenseControl_GetShowLicenseSysVersion` | 0x00080EE0 | 获取系统版本信息 |

**RTTI类名**: `FBroLicenseServerControl`

---

## 九、RSCProject.dll 导出函数

| 函数名 | 地址 | 用途 |
|--------|------|------|
| `Api_Init` | 0x5c7d7f10 | 初始化V8引擎 |
| `Api_V8New` | 0x5c7d80b0 | 创建V8实例 |
| `Api_V8Run` | 0x5c7d80d0 | 执行JavaScript代码 |
| `Api_V8Free` | 0x5c7d8060 | 释放V8实例 |
| `Api_V8Import` | 0x5c7d8090 | 导入模块 |
| `Api_V8AddFunction` | 0x5c7d8040 | 添加原生函数 |
| `Api_StorageGet` | 0x5c7d7f90 | 获取持久化存储 |
| `Api_StorageSet` | 0x5c7d7fb0 | 设置持久化存储 |
| `Api_SelfPath` | 0x5c7d7f70 | 获取自身路径 |
| `Api_BindDebugCB` | 0x5c7d7c80 | 绑定调试回调 |
| `Api_ForbitDefEnv` | 0x5c7d7ee0 | 禁止默认环境 |
| `Api_FreeChars` | 0x5c7d7ef0 | 释放字符串 |

---

## 十、options.ini 配置分析

```ini
[编辑器]
编辑器_刷新时间=8              # 自动刷新间隔(秒)
编辑器_间隔时间=999            # 操作间隔时间(ms)
编辑器_每次数量=2              # 每次处理数量
编辑器_线程数量=2              # 并发线程数
编辑器_抖音api_key=            # 抖音API Key
编辑器_小红书_Authkey=         # 小红书Auth Key
编辑器_AI提示词=...            # AI生成内容的提示词
编辑器_AI指令=...              # AI生成指令
编辑器_关键词=...              # 关键词配置
编辑器_获取max=3               # 最大获取数量
编辑器_获取min=2               # 最小获取数量
编辑器_获取间隔min=3           # 获取间隔最小值
编辑器_获取间隔max=5           # 获取间隔最大值
编辑器_网页数量=30             # 网页数量
编辑器_评论数=30               # 评论数

[选项]
删除视频=是                    # 自动删除视频
GPU加速=否                    # GPU加速
选项_删除片段=是               # 删除片段

[颜色选择器]
颜色选择器_颜色_组1=65535      # 颜色配置
颜色选择器_边框色_组1=0
```

---

## 十一、已排除的方案

| 方案 | 排除原因 |
|------|----------|
| Hook FBrowserVIP.dll | 该DLL未在主程序进程中加载，仅login.exe使用 |
| Hook RSCProject.dll Api_函数 | 函数体被加密/混淆，Hook后函数不被调用 |
| 搜索中文"卡密不存在"字符串 | QVM加壳，字符串运行时解密，内存扫描未找到 |
| 标准API Hook (MessageBox等) | 错误信息通过自定义GUI显示，非标准Windows API |
| XOR密钥破解 | 加密非XOR（XOR分析无零字节模式），推测AES |
| 服务器漏洞利用 | 服务器仅开放8080端口，不响应HTTP |
| 修改lic.ini绕过 | 程序仍需在线验证，本地修改无效 |
| Frida spawn模式 | QVM加壳可能有反调试，部分Hook失败 |
| Module.findExportByName | 在spawn模式下对ws2_32.dll返回null |

---

## 十二、绕过方案

### 方案A: 重放攻击（推荐）

**前提**: 需要一个有效卡密的完整通信数据

**原理**: 服务器无防重放保护，相同数据包可无限重放

**步骤**:
1. 使用有效卡密启动程序
2. 用Frida (`frida_targeted.js`) 捕获3次完整通信的hex数据
3. 保存所有请求数据
4. 使用Python重放脚本发送捕获的数据

**重放脚本**:
```python
import socket, time

server = '110.42.110.96'
port = 8080

# 替换为捕获的有效卡密请求数据
req1 = bytes.fromhex('<有效卡密的请求1 hex>')
req2 = bytes.fromhex('<有效卡密的请求2 hex>')
req3 = bytes.fromhex('<有效卡密的请求3 hex>')

for req in [req1, req2, req3]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((server, port))
    sock.send(req)
    # 接收响应
    resp_len = int.from_bytes(sock.recv(4), 'little')
    resp = sock.recv(resp_len)
    print(f"Response: {resp.hex()}")
    sock.close()
    time.sleep(0.5)
```

### 方案B: 直接调用API（无需卡密）

使用存储的Cookie直接调用快手电商API，完全绕过程序：

```python
import requests

cookies = {
    'userId': '3628166280',
    'bUserId': '1000477186326',
    'did': 'web_3698ad2b06510a9fb213ef61f3183b726c4c',
    'kuaishou.web.cp.api_st': '<从ck.ini解码的token>',
    'kuaishou.shop.b_st': '<从ck.ini解码的token>',
    'merchantSellerId': '3628166280',
    'merchantSessionKey': '<从ck.ini解码的key>',
}

# 获取视频列表
resp = requests.get(
    'https://s.kwaixiaodian.com/gateway/short/video/b/pc/ownVideo/list?pageNum=1',
    cookies=cookies
)
print(resp.json())
```

### 方案C: Playwright复现自动化

用标准浏览器自动化工具复现相同功能：

```python
from playwright.sync_api import sync_playwright
import urllib.parse

# 从ck.ini读取并解码Cookie
ck_data = open('e:/KS/Demo/Platform/302ad279c8607a2b17e3d89987513950/ck.ini', 'rb').read()
# 解析URL编码的Cookie...

with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context()
    context.add_cookies([
        {'name': 'userId', 'value': '3628166280', 'domain': '.kuaishou.com'},
        {'name': 'kuaishou.shop.b_st', 'value': '<token>', 'domain': '.kwaixiaodian.com'},
        # ... 其他Cookie
    ])
    page = context.new_page()
    page.goto('https://s.kwaixiaodian.com')
    # 执行自动化操作...
```

---

## 十三、功能代码实现

### 13.1 文件清单

```
e:/KS/tools/
├── FULL_ANALYSIS.md       # 本分析报告 (656行)
├── ks_full_automation.py  # 完整功能实现 (800+行) ⭐
├── ks_automation.py       # 基础功能实现
├── ks_api_demo.py         # 纯API演示
├── ks_playwright.py       # Playwright浏览器自动化
├── frida_targeted.js      # Frida精准Hook网络函数
├── frida_noexit.js        # Frida阻止程序退出
└── frida_auto.js          # Frida自动内存搜索
```

### 13.2 功能模块 (ks_full_automation.py)

| 模块 | 类名 | 功能 |
|------|------|------|
| Cookie管理 | `CookieManager` | 多账号Cookie读取、解析 |
| 创作者API | `KuaishouCreatorAPI` | 用户信息、视频列表、发布、删除 |
| 小店API | `KwaixiaodianAPI` | 工作台、商品列表、商品关联 |
| AI内容生成 | `AIContentGenerator` | 海螺AI、火山AI标题生成 |
| 视频处理 | `VideoProcessor` | 截取、随机片段、水印、变速、拼接 |
| 封面设计 | `CoverDesigner` | 文字叠加、多行标题、颜色配置 |
| 指纹伪装 | `FingerprintSpoofer` | Canvas/WebGL/Audio/UA/屏幕伪装 |
| 浏览器自动化 | `BrowserAutomation` | Playwright DOM操作 |
| 主程序 | `ChuanShuoAI` | 统一入口，整合所有功能 |

### 13.3 完整功能清单

| 功能 | 实现方式 | 说明 |
|------|----------|------|
| 视频批量发布 | API + 浏览器 | 支持配置发布数量、间隔、线程数 |
| AI标题生成 | 海螺API/火山API | 根据商品描述自动生成标题 |
| 视频截取 | FFmpeg | 随机截取指定时长片段 |
| 视频水印 | FFmpeg | 添加文字水印 |
| 视频变速 | FFmpeg | 调整播放速度 |
| 视频拼接 | FFmpeg | 多个视频合并 |
| 封面设计 | FFmpeg | 多行字幕、颜色、位置配置 |
| 小黄车挂载 | API + 浏览器 | 商品关联到视频 |
| 直播商品管理 | 浏览器 | 添加商品到直播间 |
| 多账号管理 | Cookie | 支持多个快手账号 |
| 指纹伪装 | JavaScript | 20+项浏览器指纹随机化 |
| 代理支持 | Playwright | HTTP代理配置 |
| 多线程并发 | ThreadPoolExecutor | 并行处理多个任务 |

### 13.4 使用方法

```bash
cd E:\KS

# 1. 完整功能（推荐）
python tools/ks_full_automation.py

# 2. 纯API演示
python tools/ks_api_demo.py

# 3. 浏览器自动化
pip install playwright && playwright install chromium
python tools/ks_playwright.py
```

### 13.5 核心类结构

```python
class ChuanShuoAI:
    """传说AI - 快手电商自动化工具（完整版）"""

    # 配置
    - PublishConfig       # 发布配置（数量、间隔、线程）
    - AIConfig            # AI配置（API Key、提示词）
    - CoverConfig         # 封面配置（字体、颜色、位置）
    - ProxyConfig         # 代理配置

    # 组件
    - CookieManager       # 多账号Cookie管理
    - KuaishouCreatorAPI  # 快手创作者平台API
    - KwaixiaodianAPI     # 快手小店API
    - AIContentGenerator  # AI内容生成
    - VideoProcessor      # 视频处理
    - CoverDesigner       # 封面设计
    - FingerprintSpoofer  # 指纹伪装
    - BrowserAutomation   # 浏览器自动化

    # 功能
    - select_account()    # 选择账号
    - get_user_info()     # 获取用户信息
    - get_videos()        # 获取视频列表
    - get_products()      # 获取商品列表
    - publish_video()     # 发布视频
    - batch_publish()     # 批量发布
    - bind_product()      # 关联商品
    - start_browser()     # 启动浏览器
    - add_product_by_browser()  # 浏览器添加商品
```

---

## 十四、技术栈总结

| 组件 | 技术 |
|------|------|
| 浏览器引擎 | CEF (Chromium Embedded Framework) |
| JS引擎 | V8 (RSCProject.dll) |
| HTTP库 | libcurl 8.5.0 + OpenSSL |
| 保护方式 | QVM 360加壳 |
| 开发语言 | C++ (MFC框架) |
| 加密算法 | AES (推测) |
| 目标平台 | 快手创作者平台 + 快手小店 |
