from __future__ import annotations

import json
import mimetypes
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import profile_manager


APP_DIR = Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "profiles"
EXPORTS_DIR = APP_DIR / "exports"
WEB_DIR = APP_DIR / "web"
PYTHON = APP_DIR / ".venv" / "Scripts" / "python.exe"
PYTHONW = APP_DIR / ".venv" / "Scripts" / "pythonw.exe"
HOST = "127.0.0.1"
DEFAULT_PORT = 8765
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

FEATURES = [
    {
        "group": "环境管理",
        "items": ["新建环境", "打开已有环境", "编辑环境", "删除环境", "搜索筛选", "标签和状态"],
    },
    {
        "group": "账号状态保持",
        "items": ["固定指纹 seed", "独立资料目录", "恢复上次会话", "默认允许第三方 Cookie"],
    },
    {
        "group": "代理和迁移",
        "items": ["每环境代理", "代理格式检查", "单环境导入导出", "迁移风险提醒"],
    },
    {
        "group": "系统和 Pro",
        "items": ["首页 Pro 激活", "智能部署最新环境", "License Key 保存/清除", "核心下载", "核心导入", "一键诊断"],
    },
]


def find_default_core() -> Path | None:
    root = Path.home() / ".cloakbrowser"
    candidates = sorted(root.glob("chromium-*/chrome.exe"), reverse=True)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def core_version_from_path(path: Path | None) -> str:
    if path is None:
        return ""
    for part in path.parts:
        match = re.match(r"chromium-(.+)", part)
        if match:
            return match.group(1)
    return ""


def get_core_state(app_dir: Path = APP_DIR) -> dict[str, Any]:
    custom = profile_manager.load_binary_path(app_dir)
    default = find_default_core()
    active = Path(custom) if custom else default
    return {
        "exists": bool(active and active.exists()),
        "path": str(active) if active else "",
        "source": "自定义核心" if custom else "默认核心",
        "version": core_version_from_path(active),
    }


def build_deploy_state(app_dir: Path = APP_DIR) -> dict[str, Any]:
    license_key = profile_manager.load_license_key(app_dir)
    core = get_core_state(app_dir)
    edition = "pro" if license_key else "free"
    if core["exists"]:
        title = "检查并更新 Pro 环境" if license_key else "检查并更新免费环境"
        summary = "会基于已保存 License Key 更新 CloakBrowser 包和 Pro 可用核心。" if license_key else "会更新 CloakBrowser 包并下载免费版可用的最新核心。"
    else:
        title = "一键部署 Pro 环境" if license_key else "一键部署免费环境"
        summary = "会准备 Pro 授权环境、依赖组件和浏览器核心。" if license_key else "会自动准备所需依赖组件和免费版浏览器核心。"
    return {
        "edition": edition,
        "button": title,
        "summary": summary,
        "coreReady": bool(core["exists"]),
        "coreVersion": core["version"],
    }


def profile_to_dict(profile: profile_manager.BrowserProfile) -> dict[str, Any]:
    runner_pid = profile_manager.read_profile_runner_pid(profile)
    return {
        "id": profile.profile_id,
        "name": profile.display_name,
        "startUrl": profile.start_url,
        "proxy": profile.proxy,
        "notes": profile.notes,
        "status": profile.status,
        "tags": profile.tags or [],
        "desktopShortcut": profile.desktop_shortcut,
        "seed": profile.seed,
        "profileDir": str(profile.profile_dir),
        "configPath": str(profile.config_path),
        "running": runner_pid is not None,
        "runnerPid": runner_pid or 0,
    }


def build_state(
    app_dir: Path = APP_DIR,
    profiles_dir: Path = PROFILES_DIR,
) -> dict[str, Any]:
    profiles = profile_manager.list_profiles(profiles_dir)
    license_key = profile_manager.load_license_key(app_dir)
    return {
        "edition": {
            "label": "已保存 Pro License" if license_key else "免费版",
            "hasLicense": bool(license_key),
            "summary": "已保存授权信息，启动浏览器时会传给 CloakBrowser。" if license_key else "未填写 License Key，当前按免费版方式使用。",
        },
        "core": get_core_state(app_dir),
        "deploy": build_deploy_state(app_dir),
        "profiles": [profile_to_dict(profile) for profile in profiles],
        "features": FEATURES,
        "paths": {
            "appDir": str(app_dir),
            "profilesDir": str(profiles_dir),
            "exportsDir": str(EXPORTS_DIR),
        },
    }


def normalize_tags(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def validate_proxy(proxy: str) -> dict[str, Any]:
    proxy = proxy.strip()
    if not proxy:
        return {"ok": True, "message": "未设置代理。"}
    parsed = urlparse(proxy)
    supported = {"http", "https", "socks5", "socks5h"}
    if parsed.scheme not in supported or not parsed.hostname or not parsed.port:
        return {
            "ok": False,
            "message": "代理格式不完整。示例：http://user:pass@host:port 或 socks5://user:pass@host:port",
        }
    if parsed.scheme in {"socks5", "socks5h"}:
        return {
            "ok": True,
            "message": "SOCKS 格式正确。Python 标准库不能直接检测 SOCKS 连通性，浏览器启动时会实际使用它。",
        }

    try:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
        with opener.open("https://api.ipify.org?format=json", timeout=8) as response:
            body = response.read().decode("utf-8", errors="replace")
        return {"ok": True, "message": f"HTTP/HTTPS 代理连通。返回：{body[:120]}"}
    except Exception as exc:
        return {"ok": False, "message": f"代理格式正确，但连通检测失败：{exc}"}


def hidden_start(command: list[str], env: dict[str, str] | None = None) -> subprocess.Popen:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.Popen(
        command,
        cwd=str(APP_DIR),
        env=merged_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
    )


def hidden_run(command: list[str], timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=str(APP_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
        creationflags=NO_WINDOW,
    )


def switch_profile_window(profile: profile_manager.BrowserProfile) -> bool:
    runner_pid = profile_manager.read_profile_runner_pid(profile)
    if not runner_pid:
        return False
    script = r"""
$RunnerPid = [int]$Input
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class Win32WindowTools {
  [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr hWnd, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
}
'@

function Get-ChildProcessIds([int]$ParentId) {
  $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$ParentId" -ErrorAction SilentlyContinue
  foreach ($child in $children) {
    [int]$child.ProcessId
    Get-ChildProcessIds ([int]$child.ProcessId)
  }
}

$ids = @($RunnerPid) + @(Get-ChildProcessIds $RunnerPid)
foreach ($id in $ids) {
  $process = Get-Process -Id $id -ErrorAction SilentlyContinue
  if ($process -and $process.MainWindowHandle -ne 0) {
    [Win32WindowTools]::ShowWindowAsync($process.MainWindowHandle, 9) | Out-Null
    [Win32WindowTools]::SetForegroundWindow($process.MainWindowHandle) | Out-Null
    exit 0
  }
}
exit 1
"""
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        input=str(runner_pid),
        text=True,
        cwd=str(APP_DIR),
        capture_output=True,
        creationflags=NO_WINDOW,
        check=False,
    )
    return proc.returncode == 0


def start_environment_deploy() -> dict[str, Any]:
    license_key = profile_manager.load_license_key(APP_DIR)
    env = {"CLOAKBROWSER_LICENSE_KEY": license_key} if license_key else None
    command = [
        str(PYTHONW if PYTHONW.exists() else PYTHON),
        str(APP_DIR / "deploy_environment.py"),
    ]
    hidden_start(command, env=env)
    return {
        "edition": "Pro" if license_key else "免费版",
        "message": "已在后台开始智能部署/更新。完成后点击刷新或诊断查看当前核心状态。",
    }


def shortcut_script_payload() -> str:
    return r"""
$Data = $Input | ConvertFrom-Json
$Base = $Data.base
$Desktop = [Environment]::GetFolderPath('Desktop')
$Shell = New-Object -ComObject WScript.Shell
$Chrome = Join-Path $env:USERPROFILE '.cloakbrowser\chromium-146.0.7680.177.5\chrome.exe'
$Icon = if (Test-Path -LiteralPath $Chrome) { $Chrome + ',0' } else { 'shell32.dll,220' }
$Pythonw = Join-Path $Base '.venv\Scripts\pythonw.exe'

function New-Link($Name, $Target, $ShortcutArgs, $Desc) {
    $Path = Join-Path $Desktop $Name
    $Shortcut = $Shell.CreateShortcut($Path)
    $Shortcut.TargetPath = $Target
    $Shortcut.Arguments = $ShortcutArgs
    $Shortcut.WorkingDirectory = $Base
    $Shortcut.Description = $Desc
    $Shortcut.IconLocation = $Icon
    $Shortcut.Save()
}

New-Link 'CloakBrowser 管理面板.lnk' $Pythonw ('"' + (Join-Path $Base 'web_panel.py') + '"') 'Open CloakBrowser manager panel'
New-Link $Data.managerName $Pythonw ('"' + (Join-Path $Base 'web_panel.py') + '"') 'Open CloakBrowser manager panel'

"""


def profile_shortcut_script_payload() -> str:
    return r"""
$Data = $Input | ConvertFrom-Json
$Base = $Data.base
$Desktop = [Environment]::GetFolderPath('Desktop')
$Shell = New-Object -ComObject WScript.Shell
$Chrome = Join-Path $env:USERPROFILE '.cloakbrowser\chromium-146.0.7680.177.5\chrome.exe'
$Icon = if (Test-Path -LiteralPath $Chrome) { $Chrome + ',0' } else { 'shell32.dll,220' }
$Pythonw = Join-Path $Base '.venv\Scripts\pythonw.exe'

foreach ($OldName in $Data.oldNames) {
    $OldPath = Join-Path $Desktop $OldName
    if (Test-Path -LiteralPath $OldPath) { Remove-Item -LiteralPath $OldPath -Force }
}

$ShortcutPath = Join-Path $Desktop $Data.name
$Shortcut = $Shell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $Pythonw
$Shortcut.Arguments = '"' + (Join-Path $Base 'launch_profile.py') + '" ' + $Data.id + ' --no-console'
$Shortcut.WorkingDirectory = $Base
$Shortcut.Description = 'Open CloakBrowser profile: ' + $Data.displayName
$Shortcut.IconLocation = $Icon
$Shortcut.Save()
"""


def cleanup_desktop_shortcuts(keep_profile_ids: set[str] | None = None) -> None:
    keep_profile_ids = keep_profile_ids or set()
    desktop = Path.home() / "Desktop"
    if not desktop.exists():
        return
    keep_names = {"CloakBrowser 管理面板.lnk"}
    for profile in profile_manager.list_profiles(PROFILES_DIR):
        if profile.desktop_shortcut or profile.profile_id in keep_profile_ids:
            keep_names.add(profile_manager.primary_shortcut_name(profile))
    for shortcut in desktop.glob("CloakBrowser*.lnk"):
        if shortcut.name not in keep_names and profile_manager.is_relative_to(shortcut, desktop):
            shortcut.unlink(missing_ok=True)


def write_manager_shortcut() -> None:
    profiles = profile_manager.list_profiles(PROFILES_DIR)
    payload = json.dumps(
        {
            "base": str(APP_DIR),
            "managerName": "CloakBrowser 管理面板.lnk",
            "profiles": [],
        },
        ensure_ascii=False,
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", shortcut_script_payload()],
        input=payload,
        text=True,
        encoding="utf-8",
        cwd=str(APP_DIR),
        creationflags=NO_WINDOW,
        check=False,
    )
    cleanup_desktop_shortcuts()


def write_profile_shortcut(profile: profile_manager.BrowserProfile, old_names: list[str] | None = None) -> None:
    payload = json.dumps(
        {
            "base": str(APP_DIR),
            "id": profile.profile_id,
            "name": profile_manager.primary_shortcut_name(profile),
            "displayName": profile.display_name,
            "oldNames": old_names or [],
        },
        ensure_ascii=False,
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", profile_shortcut_script_payload()],
        input=payload,
        text=True,
        encoding="utf-8",
        cwd=str(APP_DIR),
        creationflags=NO_WINDOW,
        check=False,
    )


def mark_profile_shortcut(profile_id: str) -> profile_manager.BrowserProfile:
    profile = profile_manager.load_profile(PROFILES_DIR, profile_id)
    updated = profile_manager.update_profile_settings(profile, desktop_shortcut=True)
    write_profile_shortcut(updated)
    cleanup_desktop_shortcuts({updated.profile_id})
    return updated


def sync_profile_shortcut(old_profile: profile_manager.BrowserProfile, new_profile: profile_manager.BrowserProfile) -> None:
    if not old_profile.desktop_shortcut and not new_profile.desktop_shortcut:
        cleanup_desktop_shortcuts()
        return
    old_names = list(profile_manager.shortcut_names_for(old_profile))
    write_profile_shortcut(new_profile, old_names=old_names)
    cleanup_desktop_shortcuts({new_profile.profile_id})


class WebPanelHandler(BaseHTTPRequestHandler):
    server_version = "CloakBrowserWebPanel/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            self.send_json({"ok": True, "data": build_state()})
            return
        if parsed.path.startswith("/api/"):
            self.send_json({"ok": False, "error": "接口不存在。"}, 404)
            return
        self.serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/api/profiles":
                self.create_profile()
            elif parsed.path.startswith("/api/profiles/"):
                self.profile_action(parsed.path)
            elif parsed.path == "/api/license":
                self.save_license()
            elif parsed.path == "/api/core/import":
                self.import_core()
            elif parsed.path == "/api/core/install":
                self.install_core()
            elif parsed.path == "/api/environment/deploy":
                self.deploy_environment()
            elif parsed.path == "/api/diagnostics":
                self.diagnostics()
            elif parsed.path == "/api/shortcuts":
                write_manager_shortcut()
                self.send_json({"ok": True, "message": "桌面入口已整理，只保留管理面板和手动发送的环境。"})
            elif parsed.path == "/api/proxy/check":
                data = self.read_json()
                self.send_json({"ok": True, "data": validate_proxy(str(data.get("proxy", "")))})
            elif parsed.path == "/api/import":
                self.import_archive()
            else:
                self.send_json({"ok": False, "error": "接口不存在。"}, 404)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, 500)

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path.startswith("/api/profiles/"):
                profile_id = unquote(parsed.path.split("/", 3)[3])
                data = self.read_json()
                profile = profile_manager.load_profile(PROFILES_DIR, profile_id)
                updated = profile_manager.update_profile_settings(
                    profile,
                    display_name=data.get("name"),
                    start_url=data.get("startUrl"),
                    proxy=data.get("proxy"),
                    notes=data.get("notes"),
                    status=data.get("status"),
                    tags=normalize_tags(data.get("tags")),
                )
                sync_profile_shortcut(profile, updated)
                self.send_json({"ok": True, "data": profile_to_dict(updated)})
                return
            self.send_json({"ok": False, "error": "接口不存在。"}, 404)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, 500)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path.startswith("/api/profiles/"):
                profile_id = unquote(parsed.path.split("/", 3)[3])
                profile_manager.delete_profile(
                    PROFILES_DIR,
                    profile_id,
                    Path.home() / "Desktop",
                    APP_DIR,
                )
                cleanup_desktop_shortcuts()
                self.send_json({"ok": True, "message": "环境已删除。"})
                return
            self.send_json({"ok": False, "error": "接口不存在。"}, 404)
        except Exception as exc:
            self.send_json({"ok": False, "error": str(exc)}, 500)

    def serve_static(self, request_path: str) -> None:
        if request_path in {"", "/"}:
            request_path = "/index.html"
        relative = Path(unquote(request_path.lstrip("/")))
        target = (WEB_DIR / relative).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.exists() or not target.is_file():
            self.send_error(404)
            return
        body = target.read_bytes()
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if target.suffix in {".html", ".css", ".js"}:
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def create_profile(self) -> None:
        data = self.read_json()
        profile = profile_manager.create_profile(
            PROFILES_DIR,
            str(data.get("name") or "新环境"),
            str(data.get("startUrl") or "https://example.com"),
            str(data.get("proxy") or ""),
        )
        updated = profile_manager.update_profile_settings(
            profile,
            notes=str(data.get("notes") or ""),
            status=str(data.get("status") or "正常"),
            tags=normalize_tags(data.get("tags")),
        )
        self.send_json({"ok": True, "data": profile_to_dict(updated)})

    def profile_action(self, path: str) -> None:
        parts = path.split("/")
        if len(parts) < 5:
            self.send_json({"ok": False, "error": "缺少操作。"}, 400)
            return
        profile_id = unquote(parts[3])
        action = parts[4]
        profile = profile_manager.load_profile(PROFILES_DIR, profile_id)
        if action == "open":
            if profile_manager.is_profile_running(profile):
                switched = switch_profile_window(profile)
                self.send_json(
                    {
                        "ok": True,
                        "mode": "switch",
                        "switched": switched,
                        "message": f"已切换到窗口：{profile.display_name}" if switched else f"环境已在运行：{profile.display_name}",
                        "data": profile_to_dict(profile),
                    }
                )
                return
            proc = hidden_start(
                [
                    str(PYTHONW if PYTHONW.exists() else PYTHON),
                    str(APP_DIR / "launch_profile.py"),
                    profile.profile_id,
                    "--no-console",
                ]
            )
            profile_manager.set_profile_runner_pid(profile, proc.pid)
            self.send_json({"ok": True, "mode": "open", "message": f"正在打开：{profile.display_name}", "data": profile_to_dict(profile)})
        elif action == "desktop":
            updated = mark_profile_shortcut(profile.profile_id)
            self.send_json({"ok": True, "message": f"已发送到桌面：{updated.display_name}", "data": profile_to_dict(updated)})
        elif action == "export":
            archive = profile_manager.export_profile(profile, EXPORTS_DIR)
            self.send_json({"ok": True, "message": "环境已导出。", "path": str(archive)})
        else:
            self.send_json({"ok": False, "error": "未知操作。"}, 404)

    def save_license(self) -> None:
        data = self.read_json()
        key = str(data.get("licenseKey") or "")
        profile_manager.save_license_key(APP_DIR, key)
        if key.strip():
            os.environ["CLOAKBROWSER_LICENSE_KEY"] = key.strip()
            message = "License Key 已保存。"
        else:
            os.environ.pop("CLOAKBROWSER_LICENSE_KEY", None)
            message = "License Key 已清除。"
        self.send_json({"ok": True, "message": message, "data": build_state()})

    def import_core(self) -> None:
        data = self.read_json()
        path = str(data.get("path") or "").strip()
        if not path or not Path(path).exists():
            self.send_json({"ok": False, "error": "核心路径不存在。"}, 400)
            return
        profile_manager.save_binary_path(APP_DIR, path)
        os.environ["CLOAKBROWSER_BINARY_PATH"] = path
        self.send_json({"ok": True, "message": "核心路径已保存。", "data": get_core_state()})

    def install_core(self) -> None:
        hidden_start([str(PYTHONW if PYTHONW.exists() else PYTHON), "-m", "cloakbrowser", "install"])
        self.send_json({"ok": True, "message": "已开始下载/更新核心，请稍后点击诊断查看结果。"})

    def deploy_environment(self) -> None:
        result = start_environment_deploy()
        self.send_json({"ok": True, **result})

    def diagnostics(self) -> None:
        proc = hidden_run(
            [str(PYTHON), "-m", "cloakbrowser", "info", "--quick"],
            timeout=60,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        self.send_json({"ok": proc.returncode == 0, "output": output, "returnCode": proc.returncode})

    def import_archive(self) -> None:
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            self.send_json({"ok": False, "error": "请上传 zip 文件。"}, 400)
            return
        boundary_match = re.search(r'boundary="?([^";]+)"?', content_type)
        if not boundary_match:
            self.send_json({"ok": False, "error": "上传请求缺少 boundary。"}, 400)
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        archive_bytes = extract_multipart_file(body, boundary_match.group(1), "archive")
        if archive_bytes is None:
            self.send_json({"ok": False, "error": "没有收到文件。"}, 400)
            return
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp:
            tmp.write(archive_bytes)
            tmp_path = Path(tmp.name)
        try:
            profile = profile_manager.import_profile_archive(tmp_path, PROFILES_DIR)
        finally:
            tmp_path.unlink(missing_ok=True)
        cleanup_desktop_shortcuts()
        self.send_json({"ok": True, "message": f"已导入：{profile.display_name}", "data": profile_to_dict(profile)})


def extract_multipart_file(body: bytes, boundary: str, field_name: str) -> bytes | None:
    marker = ("--" + boundary).encode("utf-8")
    for part in body.split(marker):
        part = part.strip(b"\r\n")
        if not part or part == b"--" or b"\r\n\r\n" not in part:
            continue
        header_bytes, file_bytes = part.split(b"\r\n\r\n", 1)
        headers = header_bytes.decode("utf-8", errors="replace")
        if f'name="{field_name}"' not in headers or "filename=" not in headers:
            continue
        if file_bytes.endswith(b"\r\n"):
            file_bytes = file_bytes[:-2]
        if file_bytes.endswith(b"--"):
            file_bytes = file_bytes[:-2]
        return file_bytes
    return None


def choose_port(start: int = DEFAULT_PORT) -> int:
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((HOST, port))
            except OSError:
                continue
            return port
    raise RuntimeError("找不到可用端口。")


def open_browser_later(url: str) -> None:
    raise RuntimeError("浏览器标签页启动方式已停用，请使用本地窗口。")


def startup_path() -> str:
    args = set(sys.argv[1:])
    if "--new" in args:
        return "/?new=1"
    for arg in sys.argv[1:]:
        if arg.startswith("--view="):
            return "/?view=" + arg.split("=", 1)[1]
    return "/"


def main() -> None:
    WEB_DIR.mkdir(exist_ok=True)
    PROFILES_DIR.mkdir(exist_ok=True)
    port = choose_port()
    server = ThreadingHTTPServer((HOST, port), WebPanelHandler)
    url = f"http://{HOST}:{port}{startup_path()}"
    print("=" * 64)
    print("CloakBrowser 本地窗口管理面板")
    print("=" * 64)
    print(f"本地服务：{url}")
    print("正在打开本地窗口；关闭窗口会停止管理面板，已打开的浏览器环境不受影响。")

    if "--server-only" in sys.argv:
        server.serve_forever()
        return

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        import webview

        webview.create_window(
            "CloakBrowser 管理面板",
            url,
            width=1280,
            height=820,
            min_size=(1000, 680),
            background_color="#08090b",
        )
        webview.start()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
