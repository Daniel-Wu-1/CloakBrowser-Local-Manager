from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import profile_manager


APP_DIR = Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "profiles"


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    return input(f"{prompt}{suffix}: ").strip() or default


def run_powershell(script: str) -> None:
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        check=True,
    )


def create_desktop_shortcut(profile: profile_manager.BrowserProfile) -> Path:
    shortcut_name = profile_manager.primary_shortcut_name(profile)

    target = APP_DIR / "打开已有窗口.cmd"
    script = f"""
$Desktop=[Environment]::GetFolderPath('Desktop')
$ShortcutPath=Join-Path $Desktop '{shortcut_name}'
$Shell=New-Object -ComObject WScript.Shell
$Shortcut=$Shell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath='{target}'
$Shortcut.Arguments='{profile.profile_id}'
$Shortcut.WorkingDirectory='{APP_DIR}'
$Shortcut.Description='打开 CloakBrowser 环境：{profile.display_name}'
$Shortcut.IconLocation='C:\\Users\\Administrator\\.cloakbrowser\\chromium-146.0.7680.177.5\\chrome.exe,0'
$Shortcut.Save()
Write-Output $ShortcutPath
"""
    run_powershell(script)
    return Path.home() / "Desktop" / shortcut_name


def main() -> None:
    print("=" * 60)
    print("CloakBrowser 新建独立账号环境")
    print("=" * 60)
    print("每个环境都会有独立资料目录、Cookie、缓存、指纹种子和桌面按钮。")
    print()

    display_name = ask("给这个窗口/账号起个名字，例如 TikTok账号1")
    if not display_name:
        print("名字不能为空。")
        input("按回车退出...")
        sys.exit(1)

    start_url = ask("默认打开的网址", "https://example.com")
    proxy = ask("代理地址，没有就直接回车", "")

    profile = profile_manager.create_profile(
        base_dir=PROFILES_DIR,
        display_name=display_name,
        start_url=start_url,
        proxy=proxy,
    )
    shortcut_path = create_desktop_shortcut(profile)

    print()
    print("已创建独立环境：")
    print(f"名称：{profile.display_name}")
    print(f"指纹种子：{profile.seed}")
    print(f"资料目录：{profile.profile_dir}")
    print(f"桌面按钮：{shortcut_path}")
    print()
    open_now = ask("现在打开这个窗口吗？输入 y 打开，直接回车不打开", "")
    if open_now.lower() == "y":
        subprocess.Popen(
            [str(APP_DIR / "打开已有窗口.cmd"), profile.profile_id],
            cwd=str(APP_DIR),
        )

    input("按回车退出...")


if __name__ == "__main__":
    main()
