from __future__ import annotations

import sys
import os
import time
from pathlib import Path

from cloakbrowser import launch_persistent_context

import profile_manager


APP_DIR = Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "profiles"
LOG_PATH = APP_DIR / "launch_profile.log"


def page_needs_start_url(url: str) -> bool:
    return not url or url == "about:blank" or url.startswith("chrome://new-tab-page")


def log(message: str) -> None:
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(message + "\n")


def wait_until_browser_closed(context) -> None:
    while True:
        try:
            pages = [page for page in context.pages if not page.is_closed()]
        except Exception:
            break
        if not pages:
            break
        time.sleep(1)


def main() -> None:
    no_console = "--no-console" in sys.argv
    profile_args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    if not profile_args:
        if "--no-console" in sys.argv:
            log("Missing profile id.")
        else:
            print("缺少 profile id。请通过桌面按钮打开。")
            input("按回车退出...")
        sys.exit(1)

    profile_id = profile_args[0]
    profile = profile_manager.load_profile(PROFILES_DIR, profile_id)
    profile_manager.set_profile_runner_pid(profile, os.getpid())
    profile_manager.configure_cookie_policy(profile.profile_dir)
    license_key = profile_manager.load_license_key(APP_DIR)
    if license_key:
        os.environ["CLOAKBROWSER_LICENSE_KEY"] = license_key
    binary_path = profile_manager.load_binary_path(APP_DIR)
    if binary_path:
        os.environ["CLOAKBROWSER_BINARY_PATH"] = binary_path

    if not no_console:
        print("=" * 60)
        print(f"CloakBrowser 环境：{profile.display_name}")
        print("=" * 60)
        print(f"指纹种子：{profile.seed}")
        print(f"资料目录：{profile.profile_dir}")
        print(f"默认网址：{profile.start_url}")
        if profile.proxy:
            print("代理：已设置")
        print()
        print("正在打开，请稍等...")

    context = None
    try:
        context = launch_persistent_context(
            str(profile.profile_dir),
            headless=False,
            humanize=True,
            args=profile_manager.build_browser_args(profile),
            proxy=profile.proxy or None,
            geoip=bool(profile.proxy),
        )

        page = context.pages[0] if context.pages else context.new_page()
        if page_needs_start_url(page.url):
            page.goto(profile.start_url, wait_until="domcontentloaded", timeout=60000)

        if no_console:
            wait_until_browser_closed(context)
        else:
            print("窗口已打开。关闭浏览器窗口后，请回到这个窗口按回车。")
            input()

        pages = [p for p in context.pages if not page_needs_start_url(p.url)]
        if pages:
            profile_manager.update_start_url(profile, pages[0].url)
    except Exception as exc:
        if no_console:
            log(f"打开失败：{exc}")
        else:
            print()
            print("打开失败：")
            print(str(exc))
            input("按回车退出...")
    finally:
        profile_manager.clear_profile_runner_pid(profile, os.getpid())
        if context is not None:
            try:
                context.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
