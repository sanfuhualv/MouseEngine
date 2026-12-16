# MouseEngine

**语言 / Language**: 简体中文 | [English](./docs/README_EN.md) | [日本語](./docs/README_JA.md)

MouseEngine 是一个 **基于 Wallpaper Engine 的 Windows 鼠标指针自动切换工具**。  
它会根据当前显示器正在使用的 Wallpaper Engine 壁纸，自动切换到对应的鼠标指针主题。

![Logo](./docs/images/logo.jpg "MouseEngine Logo")

---

## ✨ 功能特性

- **壁纸驱动光标切换**：读取 Wallpaper Engine 当前壁纸 ID，并自动应用绑定的鼠标组。
- **鼠标组管理**：可创建、导入、编辑鼠标指针主题，支持 `.cur` / `.ani` 光标文件。
- **壁纸绑定界面**：以可视化方式为 Wallpaper Engine 壁纸绑定鼠标组。
- **程序白名单**：为指定应用单独绑定鼠标组，白名单优先于壁纸规则。
- **默认回退机制**：壁纸未绑定或主题异常时，可回退到默认鼠标组。
- **光标恢复兜底**：内存即时应用光标并同步更新系统光标注册表，避免外部隐藏光标软件触发系统重载后光标丢失或不可见。
- **系统托盘常驻与智能启动**：支持单实例互斥；手动启动或首次初始化完成后自动打开主界面，开机自启（`--autostart`）静默驻留托盘。
- **多显示器适配**：光标可按照鼠标所在显示器切换。
- **多语言界面**：现支持简体中文、英语、日语。

---

## 🧩 工作原理

1. 从 `config.toml` 读取 Wallpaper Engine 的安装 / 配置路径。
2. 通过 `playliststate_reader.dll` 读取 Wallpaper Engine 运行时的 `playliststate.bin`。
3. 根据鼠标所在显示器，解析该显示器当前正在播放的壁纸项目 ID。
4. 如当前前台程序命中白名单，则优先使用白名单绑定的鼠标组。
5. 否则在 `config.toml` 中查找壁纸 ID 对应的鼠标组。
6. 调用 `setMouse.dll` 优先通过 `SetSystemCursor` 立即生效，并同步写入系统光标注册表作为外部恢复时的兜底。
7. 若无匹配项，则根据设置决定是否使用默认鼠标组。

---

## 🚀 快速使用

### 1. 下载与安装

从 GitHub Releases 下载正式版：

- **Windows 安装程序（推荐）**：[MouseEngine-Setup.exe](https://github.com/quanmouren/MouseEngine/releases/download/V1.2/MouseEngine-Setup.exe)  
  支持免管理员用户级安装、原地覆盖升级（自动保留配置与鼠标组）、开机自启以及卸载时自动恢复系统默认光标。
- **绿色便携压缩包**：[MouseEngine-V1.2-windows-x64.zip](https://github.com/quanmouren/MouseEngine/releases/download/V1.2/MouseEngine-V1.2-windows-x64.zip)  
  下载后解压到普通用户目录或独立工具目录（避免放到需要管理员权限写入的系统目录），双击 `MouseEngine.exe` 即可运行。

### 2. 首次启动

运行安装程序后勾选“运行 MouseEngine”，或双击便携版目录中的 `MouseEngine.exe`。

![欢迎向导UI](./docs/images/UI1.png)

首次启动时，程序会尝试自动查找 Wallpaper Engine 的安装路径。确认路径无误后，点击“确认并继续”，初始化完成后会自动打开主控制界面并在系统托盘中常驻。  
之后用户主动双击快捷方式会直接打开或激活主界面，开机自启则会静默驻留托盘。

右键托盘中的 `MouseEngine` 图标，也可以打开主要功能菜单：

![menu](./docs/images/menu.png)

### 3. 配置鼠标组

点击主界面左侧的 `鼠标组` 选项卡。

![UI](./docs/images/UI2.png)

在这里可以创建、导入、编辑鼠标组。每个鼠标组对应一套 Windows 鼠标指针配置。

### 4. 绑定壁纸与鼠标组

点击主界面左侧的 `壁纸绑定` 选项卡。

![UI](./docs/images/UI3.png)

左侧会显示 Wallpaper Engine 中已安装的壁纸。选择壁纸后，在右侧为其绑定需要使用的鼠标组即可。

### 5. 程序设置

点击主界面左侧或托盘菜单中的 `设置`。

![UI](./docs/images/UI4.png)

设置页可配置 Wallpaper Engine 路径、开机自启、默认光标组、全屏暂停、严格窗口判定、语言、完整备份导入导出和程序白名单。

---

## 🛠 从源码运行

> 面向开发者或希望直接从源码运行的用户。

### 1. 克隆仓库

```bash
git clone https://github.com/quanmouren/MouseEngine.git
cd MouseEngine
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 启动程序

```bash
cd src
python main.py
```

---

## 🔧 详细说明

### 构建 Windows 发布包与安装程序

在仓库目录运行：

- 仅构建纯净发布目录与便携 ZIP：`py -3.12 src/build_release.py`
- 同时构建 Inno Setup 安装程序（`-Setup.exe`）：`py -3.12 src/build_release.py --installer`

构建会使用独立环境，通过同一份 `MouseEngine.spec` 生成五个 exe，并自动检查资源布局、依赖与冻结自检。

### 📁 项目目录结构（参考）

```text
MouseEngine/
│
├─ README.md                         # 简体中文项目说明与使用文档（默认）
├─ LICENSE.txt                       # 开源许可证
├─ FINAL_THIRD_PARTY_NOTICES.txt     # 第三方依赖许可证汇总
├─ requirements.txt                  # Python 依赖列表
├─ docs/
│  ├─ README_EN.md                   # English documentation
│  ├─ README_JA.md                   # 日本語ドキュメント
│  └─ images/                        # 中 / 英 / 日文档截图与 Logo
│
└─ src/                              # ⭐ 程序运行目录，命令行启动请先进入此目录
   ├─ main.py                        # 主入口：单实例互斥、监听器、托盘菜单、暂停/退出
   ├─ Initialize.py                  # 首次启动初始化与配置修复
   ├─ WelcomeUI.py                   # 首次启动向导
   ├─ NewUI.py                       # 统一控制中心入口
   ├─ mainUIWeb.py                   # 壁纸与鼠标组绑定界面 API
   ├─ mouseUI.py                     # 鼠标组编辑器 API
   ├─ settingsUIWeb.py               # 设置界面 API
   ├─ getActiveWallpaper.py          # 基于 playliststate 的当前壁纸 / 显示器读取
   ├─ getWallpaperConfig.py          # 解析 Wallpaper Engine 配置
   ├─ setMouse.py                    # Windows 鼠标指针应用与注册表兜底同步
   ├─ mouses.py                      # 鼠标组保存、读取、备份与显示器映射
   ├─ i18n_utils.py                  # Python 侧语言读取、写入与托盘翻译
   ├─ path_utils.py                  # 统一路径解析，兼容源码与打包环境
   ├─ Tlog.py                        # 日志模块
   ├─ ani_to_gif.py                  # ani 光标预览转换
   ├─ cur_to_png.py                  # cur 光标预览转换
   ├─ mouse_probe.dll                # 窗口 / 鼠标所在显示器探测原生库
   ├─ playliststate_reader.dll       # Wallpaper Engine playliststate 读取原生库
   ├─ setMouse.dll                   # Windows 光标应用与注册表同步原生库
   ├─ config.toml                    # 主配置文件
   ├─ temp_storage.toml              # 运行时临时状态
   ├─ version.toml                   # 程序版本信息
   ├─ MouseEngine.spec               # 五个 exe 共用的一份 PyInstaller 配置
   ├─ build_release.py               # 带自动验证的发布与安装程序构建入口
   ├─ release_tools/                 # 资源清单、依赖锁、冻结自检与 Inno Setup 脚本
   │
   ├─ mouses/                        # 鼠标组目录，每个子目录是一套光标主题
   │
   ├─ html/
   │  ├─ NewUI.html                  # 统一控制中心页面
   │  ├─ mainUIWeb.html              # 壁纸绑定页面
   │  ├─ mouseUI.html                # 鼠标组编辑页面
   │  ├─ settingsUI.html             # 设置页面
   │  ├─ welcomeUIWeb.html           # 欢迎 / 初始化页面
   │  ├─ upgradeConfirm.html         # 升级确认页面
   │  ├─ js/                         # 页面脚本、前端 i18n 与 pywebview 桥接
   │  ├─ css/                        # 页面样式
   │  ├─ components/                 # 复用组件
   │  ├─ image/                      # 前端图片资源
   │  └─ cache/                      # 预览图缓存
   │
   ├─ lib/                           # 辅助库
   │  ├─ INFParser.py                # 解析 .inf 光标主题文件
   │  ├─ imgObj_to_cur.py            # 2D 编辑器导出 cur
   │  └─ get_monitor_by_cursor.py    # 根据光标位置识别显示器
   │
   └─ native/                        # 原生 DLL 源码
      ├─ mouse_probe.c               # 窗口 / 鼠标所在显示器探测
      ├─ playliststate_reader.c      # playliststate.bin 解析
      └─ setMouse.c                  # 系统光标应用与注册表兜底同步
```

---

## ⚙ 配置说明（config.toml）

### 1) Wallpaper Engine 配置文件路径

`config.toml` 中的 `[path]` 用于记录 Wallpaper Engine 的 `config.json` 路径：

```toml
[path]
wallpaper_engine_config = "D:/Steam/steamapps/common/wallpaper_engine/config.json"
```

首次启动向导或「设置」页面中的“自动查找 / 浏览文件夹”会自动写入该路径。

---

### 2) 壁纸 ID → 鼠标主题映射

```toml
[wallpaper]
3406760593 = "深色主题"
3409595232 = "浅色主题"
```

说明：
- 左边是 Wallpaper Engine 的项目 ID
- 右边是 `mouses/<主题名>/` 的文件夹名

---

### 3) 基础设置

```toml
[config]
enable_default_icon_group = true  #未匹配到鼠标组时是否启用默认鼠标组。
pause_on_fullscreen = false       #检测到全屏程序时是否暂停切换。
strict_window_judgment = false    #是否使用更严格的鼠标所在窗口判定。
show_more_menu = false            #是否显示更多托盘菜单项。
language = "zh-CN"
specified_mouse_group = ""        #临时指定使用的鼠标组，留空表示不强制指定。
use_new_menu = true               #是否使用新版统一托盘菜单入口。
```

---

### 4) 程序白名单

```toml
[program_whitelist]
"Code.exe" = "默认"
"Photoshop.exe" = "设计用光标"
```

说明：
- 左边是进程名。
- 右边是鼠标组名称。
- 当前前台程序命中白名单时，将优先使用白名单绑定的鼠标组。

---

## 🖱 鼠标主题结构说明

每个鼠标主题是一个文件夹，例如：

```text
mouses/深色主题/
└─ config.toml
```

示例：

```toml
[mouses]
Arrow = "arrow.cur"
Hand = "hand.cur"
Wait = "wait.ani"
```

（实际可按你的主题配置扩展更多项，此值支持绝对路径和相对路径）

---

## 🧪 常见问题（FAQ）

### Q1：系统托盘没有显示？

- 确认程序运行在 Windows 桌面会话中。
- 从源码运行时，确认已安装 `pystray` 和 `Pillow`。
- 检查是否有安全软件拦截托盘程序。
- 如果是绿色便携版，确认解压目录中文件完整，没有只单独复制 `MouseEngine.exe`。

### Q2：提示 `portalocker not installed`？

- 这是可选警告：表示未安装文件锁库
- 单实例使用通常可以忽略
- 安装即可消除：

```bash
pip install portalocker
```

### Q3：为什么壁纸切换后光标没有变化？/ 光标显示错误？

- 确认 Wallpaper Engine 路径正确。
- 确认目标壁纸已经绑定鼠标组。
- 确认鼠标组中的 `.cur` / `.ani` 文件路径有效。
- 如果当前前台程序命中白名单，白名单规则会优先于壁纸规则。
- 如果你在使用多显示器，可以参考以下方案排除故障：
    - 如果你调整过 Windows 的显示器设置，请重启计算机。
    - 如果你重新连接过显示器，请重启计算机。
    - 如果你的显示器支持双模，且在本次开机至当前时间切换过双模状态，请重启计算机。
    - 如果你的显示器在本次开机至当前时间曾发生过重连，请重启计算机。
    - 如果你切换过显示模式，请重启计算机。

### Q4：如何切换界面语言？

打开「设置」页面，在“语言”选项中选择 `简体中文`、`English` 或 `日本語`。

### Q5：如何更新到新版本？

当前版本不提供后台自动联网下载。从 GitHub Releases 下载新版安装包（`Setup.exe`）直接运行即可自动关闭旧进程并原地覆盖升级（完整保留 `config.toml` 与自定义 `mouses/` 鼠标组）；便携 ZIP 版可直接替换程序文件。

---

## 📜 许可证与第三方声明

本项目采用**组合授权模型 (Combined Licensing Model)**，不同功能模块遵循不同的授权协议。

### 1. 授权划分
为了平衡原创保护与社区集成，本项目代码划分为以下部分：

| 模块类型 | 涵盖内容 | 采用协议 | 限制说明 |
| :--- | :--- | :--- | :--- |
| **核心逻辑** | 独创算法、核心业务流、项目特有功能 | **MouseEngine Non-Commercial License** | 免费项目、个人项目、学习研究、开源非商业项目可自由使用；商业使用需获得作者许可 |
| **联动接口** | 与 Wallpaper Engine 交互、Wallpaper Engine 相关UI、进程监控、系统句柄操作 | **[BSD 3-Clause](https://opensource.org/licenses/BSD-3-Clause)** | 宽松授权 |
| **通用工具** | 独立的小型辅助工具函数 | **[MIT](https://opensource.org/licenses/MIT)** | 极度宽松 |

> **注**：具体每个文件的授权情况，请参阅各文件头部的 `SPDX-License-Identifier` 标注。若某个文件没有单独标注 MIT、BSD 3-Clause 或其他许可证，则默认适用 MouseEngine Non-Commercial License。

---

### 2. 版本变更说明
本项目自 **Alpha 2.0** 版本起进行了协议调整，并自 **V1.0** 版本起弃用 CC BY-NC-SA 4.0：
* **V1.0 及后续版本**：采用上述组合授权模型，其中核心逻辑使用 MouseEngine Non-Commercial License。
* **Alpha 2.0 至 V1.0 之前的版本**：核心逻辑曾采用 **[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh)**。已发布版本的 CC 授权不会撤回，原有权利继续有效。
* **Alpha 1.2 及更早版本**：仍遵循原有的 **[BSD 3-Clause](https://opensource.org/licenses/BSD-3-Clause)** 协议。如果您使用的是旧版本代码，原有权利继续有效且不可撤销。

---

### 3. 免责声明与第三方权利
* **壁纸内容**：本软件联动功能仅用于识别和获取壁纸元数据。所有壁纸资产（图片、视频、ID 等）的版权归其在 Steam 创意工坊上的原作者所有。
* **官方关联**：本项目为个人开发，与 Wallpaper Engine 或 Steam 官方无任何隶属或背书关系。
* **软件使用**：本软件按“原样”提供，不附带任何形式的保证。作者不对因使用本软件导致的任何系统损害或法律纠纷负责。

更多详情，请阅读完整的 **[LICENSE.txt](./LICENSE.txt)** 文件。

- 本项目许可证：`LICENSE.txt`
- 第三方依赖声明：`FINAL_THIRD_PARTY_NOTICES.txt`

---

### 5. 对本许可证的解释与开发者权益说明
#### 许可协议的不可撤销性说明：
本项目已经发布过的版本，其当时适用的授权不会被撤回：
- 已按 CC BY-NC-SA 4.0 发布的代码，公众已经获得的“非商业使用、修改、分享”权利继续有效；
- 已按 BSD 3-Clause 或 MIT 发布的文件，仍遵循其对应许可证；
- 本人可在后续版本调整授权方式，但不会撤回已发布版本中已经授予的权利。

#### 对开发者：
* **自由开发**：免费项目、个人项目、学习研究、开源非商业项目均可自由使用核心逻辑；商业使用需获得作者许可。

* **功能保障**：关于与 Wallpaper Engine 联动相关内容均使用 BSD 3-Clause 许可证，包括主 main、UI 及所需的必要组件，对于此内容您可以随意更改。

* **一言以蔽之**：只要不盈利你随便改

---

## 🤝 贡献与反馈

欢迎提交 Issue / Pull Request。  
如果你遇到问题，建议附上运行日志与 `config.toml`（注意隐藏隐私路径）。

---

## ⭐ Star 历史趋势

<div align="center">
  <img src="https://api.star-history.com/svg?repos=quanmouren/MouseEngine&type=Date" width="100%">
</div>
