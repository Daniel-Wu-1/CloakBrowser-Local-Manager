<p align="left">
  <a href="#中文说明"><strong>中文</strong></a>
  &nbsp;|&nbsp;
  <a href="#english-guide"><strong>English</strong></a>
</p>

# CloakBrowser Local Manager

Unofficial local desktop-style manager for [CloakBrowser](https://github.com/CloakHQ/CloakBrowser).

> This is a third-party local launcher and profile manager. It is not an official CloakHQ product.

## Screenshots

![Chinese home page](docs/screenshots/home-zh.png)

![English profiles page](docs/screenshots/profiles-en.png)

![Chinese proxy page](docs/screenshots/proxy-zh.png)

![English new profile dialog](docs/screenshots/new-profile-en.png)

## 中文说明

### 这是什么

CloakBrowser Local Manager 是一个本地窗口管理面板，用来更方便地管理 CloakBrowser 浏览器环境。你可以把它理解成一个“环境管理器”：一个账号对应一个环境，每个环境保留自己的 Cookie、登录状态、代理、资料目录和固定 seed。

它适合想用图形界面管理多个社媒、电商或测试账号的人，不需要每次手动敲命令。

### 主要功能

- 创建、打开、编辑、删除浏览器环境。
- 一个环境对应一个独立资料目录和固定 seed。
- 关闭浏览器窗口后，再次打开同一环境会继续使用原来的资料和登录状态。
- 如果某个环境已经打开，再点按钮会尝试切换到已有窗口，不会重复打开同一个环境。
- 支持中英双语界面，会根据本地语言自动选择；也可以在右上角手动切换。
- 支持 `http`、`https`、`socks5`、`socks5h` 代理格式。
- 支持导出/导入单个环境 zip，用于备份或迁移。
- 支持保存 CloakBrowser Pro License Key，并在启动时传给 CloakBrowser。
- 默认只保留一个管理面板桌面入口；单个环境需要时可在软件里手动发送到桌面。

### 第一次安装

1. 下载本项目代码。
   - GitHub 页面点击绿色 `Code` 按钮。
   - 点击 `Download ZIP`。
   - 解压到一个固定位置，例如 `D:\Tools\CloakBrowser-Local-Manager`。

2. 安装 Python。
   - 推荐 Python 3.12 或更新版本。
   - 安装时勾选 `Add Python to PATH`。

3. 在项目文件夹里打开 PowerShell。
   - 进入解压后的文件夹。
   - 在文件夹空白处按住 `Shift` 并右键。
   - 选择“在终端中打开”或“在 PowerShell 中打开”。

4. 运行安装脚本：

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_local.ps1
```

5. 安装完成后，桌面会出现 `CloakBrowser 管理面板`。

以后直接双击桌面图标即可使用。

### 日常使用

1. 新建环境
   - 打开管理面板。
   - 点击右上角 `新建环境`。
   - 填写名称，例如 `Facebook US 账号 A`。
   - 默认网址可以填账号常用平台，例如 `https://facebook.com`。
   - 代理可以不填，也可以填 `socks5://user:pass@host:port`。
   - 点击保存。

2. 打开环境
   - 在环境列表里点击 `打开`。
   - 如果这个环境已经打开，按钮会变成 `切换到窗口`，再次点击会回到原来的窗口。

3. 关闭环境
   - 直接点击浏览器窗口右上角 `X` 即可。
   - 下次再打开同一个环境，会继续使用同一个资料目录、Cookie 和登录状态。

4. 修改环境
   - 点击环境卡片上的 `编辑`。
   - 可以改名称、默认网址、代理、标签、备注和状态。
   - 如果这个环境已经被发送到桌面，修改后桌面快捷方式也会同步更新。

5. 导出和导入
   - 点击 `导出` 可以把单个环境保存成 zip。
   - 点击左侧 `备份迁移` 可以导入环境 zip。
   - zip 可能包含 Cookie 和登录状态，请只保存在可信位置。

6. 发送到桌面
   - 默认不会给每个环境创建桌面图标。
   - 需要某个环境单独放到桌面时，点击 `发送到桌面`。

7. 使用 Pro
   - 如果你有 CloakBrowser Pro License Key，打开 `系统` 页面。
   - 输入 License Key 并保存。
   - 实际是否激活成功，以 CloakBrowser 官方核心校验为准。

### 代理格式说明

- `http://user:pass@host:port`：HTTP 代理。
- `https://user:pass@host:port`：连接代理服务器时使用 TLS。
- `socks5://user:pass@host:port`：通用 SOCKS5 代理。
- `socks5h://user:pass@host:port`：DNS 也交给代理端解析，通常更适合减少本地 DNS 泄漏。

### 发布到 GitHub 前请检查

不要上传这些内容：

- `profiles/`
- `profile/`
- `exports/`
- `.venv/`
- `license_key.txt`
- `binary_path.txt`
- `fingerprint_seed.txt`
- `runner.pid`
- `*.zip`
- `*.log`
- 浏览器导出的环境包、Cookie、账号资料、登录状态文件

本项目已经包含 `.gitignore`，但发布前仍建议自己检查一遍。

### 免责声明

本工具不能保证账号不被风控。平台通常还会综合判断 IP、地理位置、设备历史、浏览器行为、账号行为、支付/物流/社交关系等因素。请遵守目标平台规则和当地法律。

## English Guide

### What Is This

CloakBrowser Local Manager is a local desktop-style control panel for CloakBrowser. You can think of it as a profile manager: one account uses one profile, and each profile keeps its own cookies, login state, proxy, data folder, and fixed seed.

It is designed for people who want a graphical way to manage multiple social media, ecommerce, or testing accounts without typing commands every time.

### Main Features

- Create, open, edit, and delete browser profiles.
- Each profile has an isolated data folder and fixed seed.
- Closing a browser window does not delete its data. Reopening the same profile continues from the same local state.
- If a profile is already open, the button switches to the existing window instead of launching a duplicate.
- Chinese/English UI with automatic local-language detection and a manual language switch in the top-right corner.
- Proxy formats: `http`, `https`, `socks5`, `socks5h`.
- Export/import a single profile zip for backup or migration.
- Save a CloakBrowser Pro License Key and pass it to CloakBrowser on launch.
- Only one desktop shortcut is created by default. Individual profile shortcuts can be sent to the desktop manually.

### First-Time Setup

1. Download this project.
   - Click the green `Code` button on GitHub.
   - Click `Download ZIP`.
   - Extract it to a stable folder, for example `D:\Tools\CloakBrowser-Local-Manager`.

2. Install Python.
   - Python 3.12 or newer is recommended.
   - During installation, enable `Add Python to PATH`.

3. Open PowerShell inside the project folder.
   - Go to the extracted folder.
   - Hold `Shift` and right-click an empty area.
   - Choose “Open in Terminal” or “Open PowerShell here”.

4. Run the installer:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_local.ps1
```

5. After setup, a desktop shortcut named `CloakBrowser 管理面板` will appear.

After that, double-click the desktop shortcut to use the app.

### Daily Use

1. Create a profile
   - Open the manager.
   - Click `New Profile`.
   - Enter a name, for example `Facebook US Account A`.
   - Set a start URL such as `https://facebook.com`.
   - Leave proxy empty, or enter something like `socks5://user:pass@host:port`.
   - Click save.

2. Open a profile
   - Click `Open` on a profile card.
   - If the profile is already open, the button becomes `Switch to window` and returns you to the existing window.

3. Close a profile
   - Click the browser window’s `X` button.
   - Next time you open the same profile, it uses the same data folder, cookies, and login state.

4. Edit a profile
   - Click `Edit`.
   - You can change name, start URL, proxy, tags, notes, and status.
   - If the profile has a desktop shortcut, the shortcut is updated too.

5. Export and import
   - Click `Export` to save a single profile as a zip file.
   - Use the `Backup` page to import a profile zip.
   - Exported zip files may contain cookies and login state, so keep them only in trusted places.

6. Send to desktop
   - Profile shortcuts are not created automatically.
   - Click `Send to desktop` when you want one specific profile shortcut on your desktop.

7. Use Pro
   - If you have a CloakBrowser Pro License Key, open the `System` page.
   - Enter and save the License Key.
   - Actual activation depends on the official CloakBrowser core validation.

### Proxy Formats

- `http://user:pass@host:port`: HTTP proxy.
- `https://user:pass@host:port`: uses TLS when connecting to the proxy server.
- `socks5://user:pass@host:port`: general SOCKS5 proxy.
- `socks5h://user:pass@host:port`: DNS is resolved through the proxy, which can reduce local DNS leakage.

### Before Publishing To GitHub

Do not upload these files or folders:

- `profiles/`
- `profile/`
- `exports/`
- `.venv/`
- `license_key.txt`
- `binary_path.txt`
- `fingerprint_seed.txt`
- `runner.pid`
- `*.zip`
- `*.log`
- exported profile archives, cookies, account data, or login state

This project includes `.gitignore`, but you should still check before pushing.

### Disclaimer

This tool does not guarantee account safety. Platforms may evaluate IP, location, device history, browser behavior, account behavior, payment/logistics/social signals, and more. Follow platform rules and local laws.
