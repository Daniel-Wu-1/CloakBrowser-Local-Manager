import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import manager_panel
import profile_manager


class ProfileManagerTests(unittest.TestCase):
    def test_create_profile_persists_isolated_profile_config(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)

            profile = profile_manager.create_profile(
                base_dir=base,
                display_name="TikTok 账号1",
                start_url="tiktok.com",
                proxy="socks5://127.0.0.1:10808",
            )

            self.assertEqual(profile.display_name, "TikTok 账号1")
            self.assertEqual(profile.start_url, "https://tiktok.com")
            self.assertEqual(profile.proxy, "socks5://127.0.0.1:10808")
            self.assertTrue(profile.profile_dir.exists())
            self.assertTrue(profile.seed.isdigit())
            self.assertEqual(len(profile.seed), 5)

            config = json.loads(profile.config_path.read_text(encoding="utf-8"))
            self.assertEqual(config["display_name"], "TikTok 账号1")
            self.assertEqual(config["seed"], profile.seed)
            self.assertEqual(config["start_url"], "https://tiktok.com")
            self.assertEqual(config["proxy"], "socks5://127.0.0.1:10808")

    def test_cookie_preferences_are_set_to_allow_third_party_cookies(self):
        with TemporaryDirectory() as tmp:
            profile_dir = Path(tmp) / "profile"

            profile_manager.configure_cookie_policy(profile_dir)

            pref_path = profile_dir / "Default" / "Preferences"
            prefs = json.loads(pref_path.read_text(encoding="utf-8"))
            profile = prefs["profile"]
            self.assertFalse(profile["block_third_party_cookies"])
            self.assertEqual(profile["cookie_controls_mode"], 0)
            self.assertFalse(profile["cookie_controls_enabled"])
            self.assertEqual(profile["default_content_setting_values"]["cookies"], 1)

    def test_launch_arguments_use_persistent_seed_and_restore_session(self):
        with TemporaryDirectory() as tmp:
            profile = profile_manager.create_profile(
                base_dir=Path(tmp),
                display_name="Amazon 店铺A",
                start_url="https://sellercentral.amazon.com",
                proxy="",
            )

            args = profile_manager.build_browser_args(profile)

            self.assertIn(f"--fingerprint={profile.seed}", args)
            self.assertIn("--restore-last-session", args)

    def test_list_profiles_returns_saved_profiles(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            first = profile_manager.create_profile(base, "A账号", "a.com")
            second = profile_manager.create_profile(base, "B账号", "b.com")

            profiles = profile_manager.list_profiles(base)

            self.assertEqual(
                [p.profile_id for p in profiles],
                sorted([first.profile_id, second.profile_id]),
            )

    def test_delete_profile_removes_config_profile_and_shortcuts(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "profiles"
            desktop = Path(tmp) / "Desktop"
            desktop.mkdir()
            profile = profile_manager.create_profile(base, "TikTok账号1", "tiktok.com")
            shortcut = desktop / "CloakBrowser - TikTok账号1.lnk"
            shortcut.write_text("shortcut", encoding="utf-8")

            deleted = profile_manager.delete_profile(
                base_dir=base,
                profile_id=profile.profile_id,
                desktop_dir=desktop,
                app_dir=Path(tmp),
            )

            self.assertTrue(deleted)
            self.assertFalse(profile.profile_root.exists())
            self.assertFalse(shortcut.exists())

    def test_delete_profile_rejects_profile_dir_outside_app_dir(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "profiles"
            outside = Path(tmp) / "outside"
            profile_root = base / "bad"
            profile_root.mkdir(parents=True)
            config = {
                "profile_id": "bad",
                "display_name": "Bad",
                "profile_dir": str(outside),
                "seed": "12345",
                "start_url": "https://example.com",
                "proxy": "",
            }
            (profile_root / "config.json").write_text(
                json.dumps(config), encoding="utf-8"
            )
            outside.mkdir()

            with self.assertRaises(ValueError):
                profile_manager.delete_profile(
                    base_dir=base,
                    profile_id="bad",
                    desktop_dir=Path(tmp) / "Desktop",
                    app_dir=base,
                )

            self.assertTrue(outside.exists())

    def test_primary_shortcut_name_preserves_readable_display_name(self):
        profile = profile_manager.BrowserProfile(
            profile_id="TikTok账号1",
            display_name="TikTok 账号1",
            profile_root=Path("profiles") / "TikTok账号1",
            profile_dir=Path("profiles") / "TikTok账号1" / "profile",
            config_path=Path("profiles") / "TikTok账号1" / "config.json",
            seed="12345",
            start_url="https://tiktok.com",
            proxy="",
        )

        self.assertEqual(
            profile_manager.primary_shortcut_name(profile),
            "CloakBrowser - TikTok 账号1.lnk",
        )

    def test_update_profile_settings_preserves_seed_and_profile_dir(self):
        with TemporaryDirectory() as tmp:
            profile = profile_manager.create_profile(
                Path(tmp), "Old Name", "old.example", "http://old:8080"
            )

            updated = profile_manager.update_profile_settings(
                profile,
                display_name="New Name",
                start_url="new.example",
                proxy="socks5://127.0.0.1:10808",
                notes="main account",
            )

            self.assertEqual(updated.display_name, "New Name")
            self.assertEqual(updated.start_url, "https://new.example")
            self.assertEqual(updated.proxy, "socks5://127.0.0.1:10808")
            self.assertEqual(updated.seed, profile.seed)
            self.assertEqual(updated.profile_dir, profile.profile_dir)
            data = json.loads(updated.config_path.read_text(encoding="utf-8"))
            self.assertEqual(data["notes"], "main account")

    def test_update_profile_settings_persists_status_and_tags(self):
        with TemporaryDirectory() as tmp:
            profile = profile_manager.create_profile(
                Path(tmp), "Facebook A", "facebook.com", ""
            )

            updated = profile_manager.update_profile_settings(
                profile,
                status="运营中",
                tags=["Facebook", "客户A"],
            )
            loaded = profile_manager.load_profile(Path(tmp), updated.profile_id)

            self.assertEqual(loaded.status, "运营中")
            self.assertEqual(loaded.tags, ["Facebook", "客户A"])

    def test_profiles_do_not_create_desktop_shortcuts_by_default(self):
        with TemporaryDirectory() as tmp:
            profile = profile_manager.create_profile(Path(tmp), "No Desktop", "example.com")

            self.assertFalse(profile.desktop_shortcut)

            updated = profile_manager.update_profile_settings(profile, desktop_shortcut=True)
            self.assertTrue(updated.desktop_shortcut)
            self.assertTrue(profile_manager.load_profile(Path(tmp), updated.profile_id).desktop_shortcut)

    def test_export_profile_writes_portable_archive(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "profiles"
            export_dir = Path(tmp) / "exports"
            profile = profile_manager.create_profile(base, "Export Me", "example.com")
            marker = profile.profile_dir / "Default" / "marker.txt"
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text("cookie-ish data", encoding="utf-8")

            archive = profile_manager.export_profile(profile, export_dir)

            self.assertTrue(archive.exists())
            with zipfile.ZipFile(archive) as zf:
                names = set(zf.namelist())
            self.assertIn("manifest.json", names)
            self.assertIn("config.json", names)
            self.assertIn("profile/Default/marker.txt", names)

    def test_import_profile_creates_copy_without_overwriting(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "profiles"
            export_dir = Path(tmp) / "exports"
            source = profile_manager.create_profile(base, "Move Me", "example.com")
            archive = profile_manager.export_profile(source, export_dir)

            imported = profile_manager.import_profile_archive(
                archive,
                base_dir=Path(tmp) / "imported",
            )

            self.assertEqual(imported.display_name, "Move Me")
            self.assertEqual(imported.seed, source.seed)
            self.assertEqual(imported.start_url, source.start_url)
            self.assertNotEqual(imported.profile_root, source.profile_root)
            self.assertTrue(imported.profile_dir.exists())

    def test_license_key_file_roundtrip(self):
        with TemporaryDirectory() as tmp:
            app_dir = Path(tmp)

            profile_manager.save_license_key(app_dir, " cb_test_key ")

            self.assertEqual(profile_manager.load_license_key(app_dir), "cb_test_key")

    def test_binary_path_file_roundtrip(self):
        with TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            binary = app_dir / "chrome.exe"
            binary.write_text("fake", encoding="utf-8")

            profile_manager.save_binary_path(app_dir, str(binary))

            self.assertEqual(profile_manager.load_binary_path(app_dir), str(binary))

    def test_manager_panel_copy_is_readable_chinese(self):
        copy_text = "\n".join(str(value) for value in manager_panel.UI_COPY.values())

        self.assertIn("管理面板", copy_text)
        self.assertIn("新建环境", copy_text)
        self.assertIn("打开", copy_text)
        self.assertNotIn("绠＄悊", copy_text)
        self.assertNotIn("鎵撳紑", copy_text)

    def test_manager_panel_shortcut_script_avoids_powershell_args_variable(self):
        source = Path(manager_panel.__file__).read_text(encoding="utf-8")

        self.assertIn(
            "function New-Link($Name, $Target, $ShortcutArgs, $Desc)",
            source,
        )
        self.assertIn("$Shortcut.Arguments = $ShortcutArgs", source)
        self.assertNotIn("$Shortcut.Arguments = $Args", source)

    def test_web_panel_state_contains_dashboard_sections(self):
        import web_panel

        with TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            profiles_dir = app_dir / "profiles"
            profile_manager.create_profile(profiles_dir, "Amazon 店铺A", "amazon.com")

            state = web_panel.build_state(app_dir, profiles_dir)

            self.assertEqual(state["edition"]["label"], "免费版")
            self.assertEqual(len(state["profiles"]), 1)
            self.assertIn("core", state)
            self.assertIn("features", state)
            self.assertIn("deploy", state)
            self.assertEqual(state["deploy"]["edition"], "free")

    def test_web_panel_has_no_automation_entry_and_cancel_does_not_submit(self):
        index = Path("web/index.html").read_text(encoding="utf-8")
        script = Path("web/app.js").read_text(encoding="utf-8")

        self.assertNotIn('data-view="automation"', index)
        self.assertNotIn("renderAutomation", script)
        self.assertIn('type="button" data-dialog-close', index)
        self.assertIn('type="submit"', index)

    def test_web_panel_uses_local_window_not_browser_tabs(self):
        source = Path("web_panel.py").read_text(encoding="utf-8")

        self.assertIn("import webview", source)
        self.assertIn("webview.create_window", source)
        self.assertNotIn("webbrowser.open", source)

    def test_homepage_uses_edition_status_and_note_rotation(self):
        index = Path("web/index.html").read_text(encoding="utf-8")
        script = Path("web/app.js").read_text(encoding="utf-8")

        self.assertIn('id="sidebar-status"', index)
        self.assertIn("当前版本识别", script)
        self.assertIn("deploy-environment", script)
        self.assertIn("NOTE", script)
        self.assertNotIn("RISK NOTE", script)
        self.assertNotIn("数据只保存在本机", index)
        self.assertIn("function renderNoteOnly()", script)
        self.assertNotIn('if (state.view === "home" && state.data) render();', script)

    def test_web_ui_detects_local_language(self):
        script = Path("web/app.js").read_text(encoding="utf-8")

        self.assertIn("navigator.language", script)
        self.assertIn('startsWith("zh")', script)
        self.assertIn('return "en";', script)

    def test_web_form_uses_localized_validation_not_native_browser_bubble(self):
        index = Path("web/index.html").read_text(encoding="utf-8")
        script = Path("web/app.js").read_text(encoding="utf-8")

        self.assertIn('id="profile-form" novalidate', index)
        self.assertNotIn(" required ", index)
        self.assertIn("validateProfileForm", script)
        self.assertIn("nameRequired", script)

    def test_open_profile_reports_running_state_and_switches_existing_window(self):
        script = Path("web/app.js").read_text(encoding="utf-8")
        source = Path("web_panel.py").read_text(encoding="utf-8")

        self.assertIn('"running"', source)
        self.assertIn("switch_profile_window", source)
        self.assertIn("set_profile_runner_pid", source)
        self.assertIn("switchProfile", script)

    def test_shortcuts_use_pythonw_for_windowless_launch(self):
        import web_panel

        script = web_panel.shortcut_script_payload()

        self.assertIn(".venv\\Scripts\\pythonw.exe", script)
        self.assertIn("web_panel.py", script)
        self.assertNotIn("new_profile.cmd", script)
        self.assertNotIn("delete_profile.cmd", script)

        profile_script = web_panel.profile_shortcut_script_payload()
        self.assertIn("launch_profile.py", profile_script)
        self.assertIn("--no-console", profile_script)


if __name__ == "__main__":
    unittest.main()
