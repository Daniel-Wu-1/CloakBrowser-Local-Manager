from __future__ import annotations

import os
import json
import random
from pathlib import Path

from cloakbrowser import launch_persistent_context


APP_DIR = Path(__file__).resolve().parent
PROFILE_DIR = APP_DIR / "profile"
SEED_FILE = APP_DIR / "fingerprint_seed.txt"
DEFAULT_URL = "https://example.com"


def configure_cookie_policy() -> None:
    """Prefer normal account-operation behavior: allow first- and third-party cookies."""
    default_dir = PROFILE_DIR / "Default"
    pref_path = default_dir / "Preferences"
    default_dir.mkdir(parents=True, exist_ok=True)

    prefs = {}
    if pref_path.exists():
        try:
            prefs = json.loads(pref_path.read_text(encoding="utf-8"))
        except Exception:
            backup_path = pref_path.with_suffix(".backup")
            pref_path.replace(backup_path)
            prefs = {}

    profile = prefs.setdefault("profile", {})
    profile["block_third_party_cookies"] = False
    profile["cookie_controls_mode"] = 0
    profile["cookie_controls_enabled"] = False

    content_defaults = profile.setdefault("default_content_setting_values", {})
    content_defaults["cookies"] = 1

    pref_path.write_text(
        json.dumps(prefs, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )


def get_fingerprint_seed() -> str:
    """Create once, then reuse so the same profile looks like the same device."""
    if SEED_FILE.exists():
        seed = SEED_FILE.read_text(encoding="utf-8").strip()
        if seed.isdigit():
            return seed

    seed = str(random.randint(10000, 99999))
    SEED_FILE.write_text(seed, encoding="utf-8")
    return seed


def normalize_url(value: str) -> str:
    value = value.strip()
    if not value:
        return DEFAULT_URL
    if "://" not in value:
        return "https://" + value
    return value


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    return input(f"{prompt}{suffix}: ").strip() or default


def main() -> None:
    print("=" * 58)
    print("CloakBrowser 双击启动器")
    print("=" * 58)
    print("说明：这是给自动化使用的特殊 Chromium，不是普通 Chrome。")
    print("关闭方式：回到这个黑色窗口，按回车，它会关闭浏览器。")
    print()

    license_key = os.environ.get("CLOAKBROWSER_LICENSE_KEY", "").strip()
    if license_key:
        print("当前模式：Pro / 收费版（检测到 CLOAKBROWSER_LICENSE_KEY）")
    else:
        print("当前模式：免费版（未检测到 license key，会使用免费旧版浏览器内核）")

    print()
    url = normalize_url(ask("请输入要打开的网址，直接回车打开默认页", DEFAULT_URL))
    proxy = ask("如果你有代理，填代理地址；没有就直接回车", "")

    print()
    print("正在启动浏览器，请稍等...")
    print(f"网址：{url}")
    print(f"资料目录：{PROFILE_DIR}")
    if proxy:
        print("代理：已设置")
    print()

    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    configure_cookie_policy()
    fingerprint_seed = get_fingerprint_seed()

    context = None
    try:
        context = launch_persistent_context(
            str(PROFILE_DIR),
            headless=False,
            humanize=True,
            args=[
                f"--fingerprint={fingerprint_seed}",
                "--restore-last-session",
            ],
            proxy=proxy or None,
            geoip=bool(proxy),
        )

        page = context.pages[0] if context.pages else context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60000)

        print("浏览器已打开。你可以在窗口里正常操作。")
        print("想结束时，回到这个黑色窗口按回车。")
        input()
    except Exception as exc:
        print()
        print("启动失败，错误信息如下：")
        print(str(exc))
        print()
        print("常见原因：网络下载失败、代理不可用、网站打开超时，或安全软件拦截。")
        input("按回车退出...")
    finally:
        if context is not None:
            try:
                context.close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
