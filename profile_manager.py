from __future__ import annotations

import json
import os
import random
import re
import shutil
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "profiles"
EXPORTS_DIR = APP_DIR / "exports"
LICENSE_FILE = APP_DIR / "license_key.txt"
BINARY_PATH_FILE = APP_DIR / "binary_path.txt"
RUNNER_PID_FILE = "runner.pid"


@dataclass(frozen=True)
class BrowserProfile:
    profile_id: str
    display_name: str
    profile_root: Path
    profile_dir: Path
    config_path: Path
    seed: str
    start_url: str
    proxy: str
    notes: str = ""
    status: str = "正常"
    tags: list[str] | None = None
    desktop_shortcut: bool = False


def normalize_url(value: str) -> str:
    value = value.strip()
    if not value:
        return "https://example.com"
    if "://" not in value:
        return f"https://{value}"
    return value


def slugify(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", value).strip()
    cleaned = re.sub(r"\s+", "-", cleaned)
    return cleaned or "profile"


def safe_windows_filename(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", value).strip()
    return cleaned or "profile"


def unique_profile_id(base_dir: Path, display_name: str) -> str:
    base_slug = slugify(display_name)
    candidate = base_slug
    counter = 2
    while (base_dir / candidate).exists():
        candidate = f"{base_slug}-{counter}"
        counter += 1
    return candidate


def new_seed() -> str:
    return str(random.randint(10000, 99999))


def config_path_for(base_dir: Path, profile_id: str) -> Path:
    return base_dir / profile_id / "config.json"


def load_profile(base_dir: Path, profile_id: str) -> BrowserProfile:
    config_path = config_path_for(base_dir, profile_id)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    profile_root = config_path.parent
    configured_profile_dir = config.get("profile_dir")
    profile_dir = (
        Path(configured_profile_dir)
        if configured_profile_dir
        else profile_root / "profile"
    )
    return BrowserProfile(
        profile_id=profile_id,
        display_name=config["display_name"],
        profile_root=profile_root,
        profile_dir=profile_dir,
        config_path=config_path,
        seed=str(config["seed"]),
        start_url=config.get("start_url", "https://example.com"),
        proxy=config.get("proxy", ""),
        notes=config.get("notes", ""),
        status=config.get("status", "正常"),
        tags=list(config.get("tags", [])),
        desktop_shortcut=bool(config.get("desktop_shortcut", False)),
    )


def list_profiles(base_dir: Path) -> list[BrowserProfile]:
    if not base_dir.exists():
        return []
    profiles: list[BrowserProfile] = []
    for config_path in sorted(base_dir.glob("*/config.json")):
        try:
            profiles.append(load_profile(base_dir, config_path.parent.name))
        except Exception:
            continue
    return profiles


def save_profile(profile: BrowserProfile) -> None:
    profile.profile_root.mkdir(parents=True, exist_ok=True)
    data = {
        "profile_id": profile.profile_id,
        "display_name": profile.display_name,
        "profile_dir": str(profile.profile_dir),
        "seed": profile.seed,
        "start_url": normalize_url(profile.start_url),
        "proxy": profile.proxy,
        "notes": profile.notes,
        "status": profile.status,
        "tags": profile.tags or [],
        "desktop_shortcut": profile.desktop_shortcut,
    }
    profile.config_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def runner_pid_path(profile: BrowserProfile) -> Path:
    return profile.profile_root / RUNNER_PID_FILE


def is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def read_profile_runner_pid(profile: BrowserProfile) -> int | None:
    path = runner_pid_path(profile)
    if not path.exists():
        return None
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        path.unlink(missing_ok=True)
        return None
    if not is_pid_running(pid):
        path.unlink(missing_ok=True)
        return None
    return pid


def set_profile_runner_pid(profile: BrowserProfile, pid: int) -> Path:
    profile.profile_root.mkdir(parents=True, exist_ok=True)
    path = runner_pid_path(profile)
    path.write_text(str(pid), encoding="utf-8")
    return path


def clear_profile_runner_pid(profile: BrowserProfile, pid: int | None = None) -> None:
    path = runner_pid_path(profile)
    if not path.exists():
        return
    if pid is not None:
        try:
            current = int(path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            current = None
        if current not in {None, pid}:
            return
    path.unlink(missing_ok=True)


def is_profile_running(profile: BrowserProfile) -> bool:
    return read_profile_runner_pid(profile) is not None


def create_profile(
    base_dir: Path,
    display_name: str,
    start_url: str,
    proxy: str = "",
) -> BrowserProfile:
    profile_id = unique_profile_id(base_dir, display_name)
    profile_root = base_dir / profile_id
    profile = BrowserProfile(
        profile_id=profile_id,
        display_name=display_name.strip() or profile_id,
        profile_root=profile_root,
        profile_dir=profile_root / "profile",
        config_path=profile_root / "config.json",
        seed=new_seed(),
        start_url=normalize_url(start_url),
        proxy=proxy.strip(),
        notes="",
        status="正常",
        tags=[],
        desktop_shortcut=False,
    )
    profile.profile_dir.mkdir(parents=True, exist_ok=True)
    save_profile(profile)
    configure_cookie_policy(profile.profile_dir)
    return profile


def configure_cookie_policy(profile_dir: Path) -> None:
    default_dir = profile_dir / "Default"
    pref_path = default_dir / "Preferences"
    default_dir.mkdir(parents=True, exist_ok=True)

    prefs = {}
    if pref_path.exists():
        try:
            prefs = json.loads(pref_path.read_text(encoding="utf-8"))
        except Exception:
            pref_path.replace(pref_path.with_suffix(".backup"))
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


def build_browser_args(profile: BrowserProfile) -> list[str]:
    return [
        f"--fingerprint={profile.seed}",
        "--restore-last-session",
    ]


def update_start_url(profile: BrowserProfile, url: str) -> BrowserProfile:
    updated = BrowserProfile(
        profile_id=profile.profile_id,
        display_name=profile.display_name,
        profile_root=profile.profile_root,
        profile_dir=profile.profile_dir,
        config_path=profile.config_path,
        seed=profile.seed,
        start_url=normalize_url(url),
        proxy=profile.proxy,
        notes=profile.notes,
        status=profile.status,
        tags=profile.tags or [],
        desktop_shortcut=profile.desktop_shortcut,
    )
    save_profile(updated)
    return updated


def update_profile_settings(
    profile: BrowserProfile,
    display_name: str | None = None,
    start_url: str | None = None,
    proxy: str | None = None,
    notes: str | None = None,
    status: str | None = None,
    tags: list[str] | None = None,
    desktop_shortcut: bool | None = None,
) -> BrowserProfile:
    updated = BrowserProfile(
        profile_id=profile.profile_id,
        display_name=(display_name if display_name is not None else profile.display_name).strip()
        or profile.display_name,
        profile_root=profile.profile_root,
        profile_dir=profile.profile_dir,
        config_path=profile.config_path,
        seed=profile.seed,
        start_url=normalize_url(start_url) if start_url is not None else profile.start_url,
        proxy=proxy.strip() if proxy is not None else profile.proxy,
        notes=notes if notes is not None else profile.notes,
        status=(status if status is not None else profile.status).strip() or "正常",
        tags=tags if tags is not None else (profile.tags or []),
        desktop_shortcut=desktop_shortcut if desktop_shortcut is not None else profile.desktop_shortcut,
    )
    save_profile(updated)
    configure_cookie_policy(updated.profile_dir)
    return updated


def is_relative_to(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def shortcut_names_for(profile: BrowserProfile) -> set[str]:
    names = {
        primary_shortcut_name(profile),
        f"CloakBrowser - {profile.profile_id}.lnk",
    }
    slugged = set()
    for name in names:
        slug_name = slugify(name)
        if not slug_name.lower().endswith(".lnk"):
            slug_name += ".lnk"
        slugged.add(slug_name)
    return names | slugged


def primary_shortcut_name(profile: BrowserProfile) -> str:
    return safe_windows_filename(f"CloakBrowser - {profile.display_name}.lnk")


def delete_profile(
    base_dir: Path,
    profile_id: str,
    desktop_dir: Path,
    app_dir: Path = APP_DIR,
) -> bool:
    profile = load_profile(base_dir, profile_id)

    if profile.profile_dir.exists() and not is_relative_to(profile.profile_dir, app_dir):
        raise ValueError(f"Refusing to delete profile outside app dir: {profile.profile_dir}")

    if profile.profile_root.exists() and not is_relative_to(profile.profile_root, base_dir):
        raise ValueError(f"Refusing to delete config outside profiles dir: {profile.profile_root}")

    if profile.profile_dir.exists():
        shutil.rmtree(profile.profile_dir)

    if profile.profile_root.exists():
        shutil.rmtree(profile.profile_root)

    if desktop_dir.exists():
        for shortcut_name in shortcut_names_for(profile):
            shortcut = desktop_dir / shortcut_name
            if shortcut.exists() and is_relative_to(shortcut, desktop_dir):
                shortcut.unlink()

    return True


def export_profile(profile: BrowserProfile, export_dir: Path = EXPORTS_DIR) -> Path:
    export_dir.mkdir(parents=True, exist_ok=True)
    safe_name = safe_windows_filename(profile.display_name).replace(" ", "_")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    archive_path = export_dir / f"CloakProfile-{safe_name}-{stamp}.zip"

    manifest = {
        "format": "cloakbrowser-launcher-profile",
        "format_version": 1,
        "exported_at": stamp,
        "profile_id": profile.profile_id,
        "display_name": profile.display_name,
        "seed": profile.seed,
        "start_url": profile.start_url,
        "proxy": profile.proxy,
        "notes": profile.notes,
        "status": profile.status,
        "tags": profile.tags or [],
        "desktop_shortcut": profile.desktop_shortcut,
        "warning": "This archive may contain cookies and logged-in sessions.",
    }

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        zf.write(profile.config_path, "config.json")
        if profile.profile_dir.exists():
            for path in profile.profile_dir.rglob("*"):
                if path.is_file():
                    zf.write(path, Path("profile") / path.relative_to(profile.profile_dir))
    return archive_path


def safe_zip_member(member: str) -> bool:
    path = Path(member)
    return not path.is_absolute() and ".." not in path.parts


def import_profile_archive(archive_path: Path, base_dir: Path = PROFILES_DIR) -> BrowserProfile:
    with zipfile.ZipFile(archive_path) as zf:
        for member in zf.namelist():
            if not safe_zip_member(member):
                raise ValueError(f"Unsafe archive member: {member}")
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        config = json.loads(zf.read("config.json").decode("utf-8"))

        display_name = str(manifest.get("display_name") or config.get("display_name") or "Imported")
        profile_id = unique_profile_id(base_dir, display_name)
        profile_root = base_dir / profile_id
        profile_dir = profile_root / "profile"
        profile = BrowserProfile(
            profile_id=profile_id,
            display_name=display_name,
            profile_root=profile_root,
            profile_dir=profile_dir,
            config_path=profile_root / "config.json",
            seed=str(manifest.get("seed") or config.get("seed") or new_seed()),
            start_url=normalize_url(str(manifest.get("start_url") or config.get("start_url") or "")),
            proxy=str(manifest.get("proxy") or config.get("proxy") or ""),
            notes=str(manifest.get("notes") or config.get("notes") or ""),
            status=str(manifest.get("status") or config.get("status") or "正常"),
            tags=list(manifest.get("tags") or config.get("tags") or []),
            desktop_shortcut=bool(manifest.get("desktop_shortcut") or config.get("desktop_shortcut") or False),
        )
        profile.profile_dir.mkdir(parents=True, exist_ok=True)
        save_profile(profile)
        for member in zf.namelist():
            if member.startswith("profile/") and not member.endswith("/"):
                target = profile.profile_dir / Path(member).relative_to("profile")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(member))
        configure_cookie_policy(profile.profile_dir)
        return profile


def save_license_key(app_dir: Path, license_key: str) -> Path:
    path = app_dir / "license_key.txt"
    path.write_text(license_key.strip(), encoding="utf-8")
    return path


def load_license_key(app_dir: Path) -> str:
    path = app_dir / "license_key.txt"
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def save_binary_path(app_dir: Path, binary_path: str) -> Path:
    path = app_dir / "binary_path.txt"
    path.write_text(binary_path.strip(), encoding="utf-8")
    return path


def load_binary_path(app_dir: Path) -> str:
    path = app_dir / "binary_path.txt"
    if not path.exists():
        return ""
    value = path.read_text(encoding="utf-8").strip()
    if value and Path(value).exists():
        return value
    return ""
