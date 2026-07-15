from __future__ import annotations

import sys
from pathlib import Path

import profile_manager


APP_DIR = Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "profiles"


def main() -> None:
    desktop_dir = Path.home() / "Desktop"
    profiles = profile_manager.list_profiles(PROFILES_DIR)

    print("=" * 60)
    print("CloakBrowser 删除窗口/账号环境")
    print("=" * 60)
    print("删除前请先关闭对应浏览器窗口和黑色命令窗口。")
    print()

    if not profiles:
        print("当前没有可删除的环境。")
        input("按回车退出...")
        return

    for idx, profile in enumerate(profiles, start=1):
        print(f"{idx}. {profile.display_name}")
        print(f"   ID: {profile.profile_id}")
        print(f"   资料目录: {profile.profile_dir}")
        print(f"   指纹种子: {profile.seed}")
        print()

    choice = input("输入要删除的编号，直接回车取消: ").strip()
    if not choice:
        print("已取消。")
        input("按回车退出...")
        return
    if not choice.isdigit() or not (1 <= int(choice) <= len(profiles)):
        print("编号无效。")
        input("按回车退出...")
        sys.exit(1)

    profile = profiles[int(choice) - 1]
    print()
    print(f"你将彻底删除：{profile.display_name}")
    print("这会删除 Cookie、登录状态、缓存、localStorage、指纹种子配置和桌面按钮。")
    confirm = input("确认删除请输入 DELETE，其他任意输入取消: ").strip()
    if confirm != "DELETE":
        print("已取消。")
        input("按回车退出...")
        return

    try:
        profile_manager.delete_profile(
            base_dir=PROFILES_DIR,
            profile_id=profile.profile_id,
            desktop_dir=desktop_dir,
            app_dir=APP_DIR,
        )
    except Exception as exc:
        print("删除失败：")
        print(str(exc))
        input("按回车退出...")
        sys.exit(1)

    print("已删除。")
    input("按回车退出...")


if __name__ == "__main__":
    main()
