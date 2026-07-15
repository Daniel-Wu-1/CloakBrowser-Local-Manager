from __future__ import annotations

import json
import os
import subprocess
import threading
from pathlib import Path
from tkinter import (
    BOTH,
    END,
    LEFT,
    RIGHT,
    X,
    Button,
    Entry,
    Frame,
    Label,
    Listbox,
    StringVar,
    Text,
    Tk,
    Toplevel,
    filedialog,
    messagebox,
    simpledialog,
)

import profile_manager


APP_DIR = Path(__file__).resolve().parent
PROFILES_DIR = APP_DIR / "profiles"
EXPORTS_DIR = APP_DIR / "exports"
PYTHON = APP_DIR / ".venv" / "Scripts" / "python.exe"

THEME = {
    "canvas": "#090A0C",
    "surface": "#111318",
    "surface_raised": "#171A21",
    "surface_soft": "#1E222B",
    "hairline": "#2A2F39",
    "text": "#F5F7FA",
    "muted": "#9BA3AF",
    "faint": "#6F7785",
    "primary": "#0A84FF",
    "primary_hover": "#2997FF",
    "primary_pressed": "#0066CC",
    "secondary_hover": "#242A34",
    "danger": "#FF453A",
    "danger_hover": "#FF6961",
    "input": "#0F1116",
}

FONTS = {
    "title": ("Microsoft YaHei UI", 20, "bold"),
    "subtitle": ("Microsoft YaHei UI", 10),
    "body": ("Microsoft YaHei UI", 10),
    "body_strong": ("Microsoft YaHei UI", 10, "bold"),
    "caption": ("Microsoft YaHei UI", 9),
    "mono": ("Consolas", 10),
}

UI_COPY = {
    "app_title": "CloakBrowser 管理面板",
    "app_subtitle": "一个账号一个环境，保持固定指纹、固定资料目录和可迁移状态。",
    "sidebar_title": "浏览器环境",
    "empty_list": "还没有环境",
    "detail_title": "环境详情",
    "system_title": "系统工具",
    "open": "打开",
    "new": "新建环境",
    "edit": "编辑",
    "export": "导出",
    "import": "导入",
    "delete": "删除",
    "save_license": "保存 License Key",
    "install_core": "下载/更新核心",
    "import_core": "导入核心",
    "diagnostics": "诊断",
    "shortcuts": "生成桌面按钮",
    "refresh": "刷新",
    "ready": "就绪",
    "select_first": "请先选择一个环境。",
    "loaded": "已加载 {count} 个环境",
    "opening": "正在打开：{name}",
    "created": "已创建：{name}",
    "saved": "已保存修改",
    "exported": "已导出：{name}",
    "imported": "已导入：{name}",
    "deleted": "已删除：{name}",
    "shortcuts_done": "桌面按钮已生成或更新。",
    "license_done": "License Key 已保存。重新打开面板后仍会生效。",
    "core_saved": "已保存核心路径：\n{path}",
    "export_warning_title": "导出提醒",
    "export_warning": "导出的 zip 可能包含 Cookie 和登录状态，请只保存到可信位置。",
    "delete_title": "确认删除",
    "delete_warning": "确定彻底删除 {name}？\n\n这会删除 Cookie、登录状态和缓存。",
    "license_title": "License Key",
    "license_prompt": "输入 CloakBrowser License Key。留空表示清除本地保存的 key。",
    "core_warning_title": "导入核心提醒",
    "core_warning": "只有官方 CloakBrowser patched Chromium 才具备反指纹能力。导入普通 Chrome/Chromium 可能失去指纹保护。",
    "profile_new_title": "新建环境",
    "profile_edit_title": "编辑环境",
    "name": "名称",
    "start_url": "默认网址",
    "proxy": "代理",
    "notes": "备注",
    "save": "保存",
    "cancel": "取消",
    "error": "错误",
    "name_required": "名称不能为空。",
    "export_choose_dir": "选择导出文件夹",
    "import_choose_zip": "选择导入 zip",
    "import_failed": "导入失败",
    "delete_failed": "删除失败",
    "done": "完成",
    "download_core_title": "下载/更新核心",
    "diagnostics_title": "CloakBrowser 诊断",
    "choose_chrome": "选择 chrome.exe",
}


def apply_window_theme(window: Tk | Toplevel) -> None:
    window.configure(bg=THEME["canvas"])
    window.option_add("*Font", FONTS["body"])
    window.option_add("*Dialog.msg.font", FONTS["body"])


def themed_label(
    parent: Frame | Tk | Toplevel,
    text: str = "",
    *,
    textvariable: StringVar | None = None,
    font: tuple[str, int] | tuple[str, int, str] | None = None,
    color: str | None = None,
    bg: str | None = None,
    anchor: str = "w",
) -> Label:
    return Label(
        parent,
        text=text,
        textvariable=textvariable,
        bg=bg or THEME["canvas"],
        fg=color or THEME["text"],
        font=font or FONTS["body"],
        anchor=anchor,
    )


def themed_frame(parent: Frame | Tk | Toplevel, *, bg: str | None = None) -> Frame:
    return Frame(parent, bg=bg or THEME["canvas"], highlightthickness=0, bd=0)


def card(parent: Frame | Tk | Toplevel) -> Frame:
    return Frame(
        parent,
        bg=THEME["surface"],
        highlightbackground=THEME["hairline"],
        highlightcolor=THEME["hairline"],
        highlightthickness=1,
        bd=0,
    )


def make_button(
    parent: Frame | Tk | Toplevel,
    text: str,
    command,
    *,
    kind: str = "secondary",
) -> Button:
    if kind == "primary":
        bg = THEME["primary"]
        hover = THEME["primary_hover"]
        pressed = THEME["primary_pressed"]
        fg = "#FFFFFF"
    elif kind == "danger":
        bg = THEME["danger"]
        hover = THEME["danger_hover"]
        pressed = "#D70015"
        fg = "#FFFFFF"
    else:
        bg = THEME["surface_soft"]
        hover = THEME["secondary_hover"]
        pressed = THEME["surface_raised"]
        fg = THEME["text"]

    button = Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=pressed,
        activeforeground=fg,
        relief="flat",
        borderwidth=0,
        padx=14,
        pady=8,
        cursor="hand2",
        font=FONTS["body_strong"] if kind == "primary" else FONTS["body"],
    )
    button.bind("<Enter>", lambda _event: button.configure(bg=hover))
    button.bind("<Leave>", lambda _event: button.configure(bg=bg))
    return button


def themed_entry(parent: Frame | Toplevel, var: StringVar) -> Entry:
    return Entry(
        parent,
        textvariable=var,
        bg=THEME["input"],
        fg=THEME["text"],
        insertbackground=THEME["text"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=THEME["hairline"],
        highlightcolor=THEME["primary"],
        font=FONTS["body"],
    )


class ManagerPanel:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title(UI_COPY["app_title"])
        self.root.geometry("1080x680")
        self.root.minsize(940, 600)
        apply_window_theme(self.root)
        self.profiles: list[profile_manager.BrowserProfile] = []

        self.build_layout()
        self.refresh()

    def build_layout(self) -> None:
        shell = themed_frame(self.root)
        shell.pack(fill=BOTH, expand=True, padx=18, pady=18)

        header = themed_frame(shell)
        header.pack(fill=X, pady=(0, 16))

        title_block = themed_frame(header)
        title_block.pack(side=LEFT, fill=X, expand=True)
        themed_label(
            title_block,
            UI_COPY["app_title"],
            font=FONTS["title"],
        ).pack(anchor="w")
        themed_label(
            title_block,
            UI_COPY["app_subtitle"],
            font=FONTS["subtitle"],
            color=THEME["muted"],
        ).pack(anchor="w", pady=(4, 0))

        header_actions = themed_frame(header)
        header_actions.pack(side=RIGHT)
        make_button(header_actions, UI_COPY["new"], self.create_profile, kind="primary").pack(side=LEFT, padx=(0, 8))
        make_button(header_actions, UI_COPY["refresh"], self.refresh).pack(side=LEFT)

        content = themed_frame(shell)
        content.pack(fill=BOTH, expand=True)

        left = card(content)
        left.pack(side=LEFT, fill=BOTH, padx=(0, 14))
        left.configure(width=310)
        left.pack_propagate(False)

        themed_label(
            left,
            UI_COPY["sidebar_title"],
            font=FONTS["body_strong"],
            bg=THEME["surface"],
        ).pack(fill=X, padx=16, pady=(14, 10))

        self.listbox = Listbox(
            left,
            width=34,
            bg=THEME["surface"],
            fg=THEME["text"],
            selectbackground=THEME["primary"],
            selectforeground="#FFFFFF",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            activestyle="none",
            font=FONTS["body"],
        )
        self.listbox.pack(fill=BOTH, expand=True, padx=10, pady=(0, 12))
        self.listbox.bind("<<ListboxSelect>>", lambda _event: self.show_selected())

        right = themed_frame(content)
        right.pack(side=RIGHT, fill=BOTH, expand=True)

        detail_card = card(right)
        detail_card.pack(fill=BOTH, expand=True)
        detail_header = themed_frame(detail_card, bg=THEME["surface"])
        detail_header.pack(fill=X, padx=16, pady=(14, 8))
        themed_label(
            detail_header,
            UI_COPY["detail_title"],
            font=FONTS["body_strong"],
            bg=THEME["surface"],
        ).pack(side=LEFT)
        self.profile_count = StringVar(value="")
        themed_label(
            detail_header,
            textvariable=self.profile_count,
            color=THEME["muted"],
            bg=THEME["surface"],
            font=FONTS["caption"],
            anchor="e",
        ).pack(side=RIGHT)

        self.detail = Text(
            detail_card,
            height=18,
            wrap="word",
            bg=THEME["surface"],
            fg=THEME["text"],
            insertbackground=THEME["text"],
            relief="flat",
            borderwidth=0,
            padx=16,
            pady=12,
            font=FONTS["body"],
        )
        self.detail.pack(fill=BOTH, expand=True, padx=1, pady=(0, 8))
        self.detail.configure(state="disabled")

        action_card = card(right)
        action_card.pack(fill=X, pady=(14, 0))
        self.add_action_rows(action_card)

        self.status = StringVar(value=UI_COPY["ready"])
        status_bar = themed_frame(shell, bg=THEME["canvas"])
        status_bar.pack(fill=X, pady=(12, 0))
        themed_label(
            status_bar,
            textvariable=self.status,
            color=THEME["muted"],
            bg=THEME["canvas"],
            font=FONTS["caption"],
        ).pack(fill=X)

    def add_action_rows(self, parent: Frame) -> None:
        first = themed_frame(parent, bg=THEME["surface"])
        first.pack(fill=X, padx=14, pady=(14, 8))
        make_button(first, UI_COPY["open"], self.open_selected, kind="primary").pack(side=LEFT, padx=(0, 8))
        make_button(first, UI_COPY["edit"], self.edit_selected).pack(side=LEFT, padx=(0, 8))
        make_button(first, UI_COPY["export"], self.export_selected).pack(side=LEFT, padx=(0, 8))
        make_button(first, UI_COPY["import"], self.import_profile).pack(side=LEFT, padx=(0, 8))
        make_button(first, UI_COPY["delete"], self.delete_selected, kind="danger").pack(side=LEFT)

        divider = Frame(parent, bg=THEME["hairline"], height=1)
        divider.pack(fill=X, padx=14, pady=(2, 10))

        themed_label(
            parent,
            UI_COPY["system_title"],
            font=FONTS["caption"],
            color=THEME["muted"],
            bg=THEME["surface"],
        ).pack(anchor="w", padx=14)

        second = themed_frame(parent, bg=THEME["surface"])
        second.pack(fill=X, padx=14, pady=(8, 14))
        make_button(second, UI_COPY["save_license"], self.save_license).pack(side=LEFT, padx=(0, 8))
        make_button(second, UI_COPY["install_core"], self.install_core).pack(side=LEFT, padx=(0, 8))
        make_button(second, UI_COPY["import_core"], self.import_core).pack(side=LEFT, padx=(0, 8))
        make_button(second, UI_COPY["diagnostics"], self.diagnostics).pack(side=LEFT, padx=(0, 8))
        make_button(second, UI_COPY["shortcuts"], self.setup_shortcuts).pack(side=LEFT)

    def selected_profile(
        self,
        *,
        show_message: bool = True,
    ) -> profile_manager.BrowserProfile | None:
        selection = self.listbox.curselection()
        if not selection:
            if show_message:
                messagebox.showinfo(UI_COPY["done"], UI_COPY["select_first"])
            return None
        return self.profiles[selection[0]]

    def refresh(self) -> None:
        current_id = None
        current = self.selected_profile(show_message=False) if hasattr(self, "listbox") else None
        if current is not None:
            current_id = current.profile_id

        self.profiles = profile_manager.list_profiles(PROFILES_DIR)
        self.listbox.delete(0, END)
        for profile in self.profiles:
            self.listbox.insert(END, f"  {profile.display_name}")

        if self.profiles:
            index = 0
            if current_id:
                for pos, profile in enumerate(self.profiles):
                    if profile.profile_id == current_id:
                        index = pos
                        break
            self.listbox.selection_set(index)
            self.listbox.activate(index)
            self.show_selected()
        else:
            self.write_detail(UI_COPY["empty_list"])

        self.profile_count.set(UI_COPY["loaded"].format(count=len(self.profiles)))
        self.status.set(UI_COPY["loaded"].format(count=len(self.profiles)))

    def write_detail(self, text: str) -> None:
        self.detail.configure(state="normal")
        self.detail.delete("1.0", END)
        self.detail.insert(END, text)
        self.detail.configure(state="disabled")

    def show_selected(self) -> None:
        profile = self.selected_profile(show_message=False)
        if profile is None:
            return
        proxy = profile.proxy or "未设置"
        notes = profile.notes or "无"
        text = (
            f"名称：{profile.display_name}\n"
            f"ID：{profile.profile_id}\n"
            f"默认网址：{profile.start_url}\n"
            f"代理：{proxy}\n"
            f"指纹 seed：{profile.seed}\n"
            f"资料目录：{profile.profile_dir}\n"
            f"配置文件：{profile.config_path}\n"
            f"备注：{notes}\n\n"
            "使用建议：一个账号建议只使用一个环境；不要让多个账号共用同一个环境。"
        )
        self.write_detail(text)

    def open_selected(self) -> None:
        profile = self.selected_profile()
        if profile is None:
            return
        subprocess.Popen(
            [str(APP_DIR / "open_profile.cmd"), profile.profile_id],
            cwd=str(APP_DIR),
        )
        self.status.set(UI_COPY["opening"].format(name=profile.display_name))

    def create_profile(self) -> None:
        dialog = ProfileDialog(self.root, UI_COPY["profile_new_title"])
        if dialog.result is None:
            return
        display_name, start_url, proxy, notes = dialog.result
        profile = profile_manager.create_profile(PROFILES_DIR, display_name, start_url, proxy)
        profile_manager.update_profile_settings(profile, notes=notes)
        self.setup_shortcuts(silent=True)
        self.refresh()
        self.status.set(UI_COPY["created"].format(name=display_name))

    def edit_selected(self) -> None:
        profile = self.selected_profile()
        if profile is None:
            return
        dialog = ProfileDialog(
            self.root,
            UI_COPY["profile_edit_title"],
            profile.display_name,
            profile.start_url,
            profile.proxy,
            profile.notes,
        )
        if dialog.result is None:
            return
        display_name, start_url, proxy, notes = dialog.result
        profile_manager.update_profile_settings(profile, display_name, start_url, proxy, notes)
        self.setup_shortcuts(silent=True)
        self.refresh()
        self.status.set(UI_COPY["saved"])

    def export_selected(self) -> None:
        profile = self.selected_profile()
        if profile is None:
            return
        messagebox.showwarning(UI_COPY["export_warning_title"], UI_COPY["export_warning"])
        export_dir = filedialog.askdirectory(title=UI_COPY["export_choose_dir"])
        if not export_dir:
            return
        archive = profile_manager.export_profile(profile, Path(export_dir))
        messagebox.showinfo(UI_COPY["done"], f"已导出到：\n{archive}")
        self.status.set(UI_COPY["exported"].format(name=archive.name))

    def import_profile(self) -> None:
        archive = filedialog.askopenfilename(
            title=UI_COPY["import_choose_zip"],
            filetypes=[("Cloak profile zip", "*.zip"), ("All files", "*.*")],
        )
        if not archive:
            return
        try:
            profile = profile_manager.import_profile_archive(Path(archive), PROFILES_DIR)
        except Exception as exc:
            messagebox.showerror(UI_COPY["import_failed"], str(exc))
            return
        self.setup_shortcuts(silent=True)
        self.refresh()
        messagebox.showinfo(UI_COPY["done"], UI_COPY["imported"].format(name=profile.display_name))

    def delete_selected(self) -> None:
        profile = self.selected_profile()
        if profile is None:
            return
        if not messagebox.askyesno(
            UI_COPY["delete_title"],
            UI_COPY["delete_warning"].format(name=profile.display_name),
        ):
            return
        try:
            profile_manager.delete_profile(
                PROFILES_DIR,
                profile.profile_id,
                Path.home() / "Desktop",
                APP_DIR,
            )
        except Exception as exc:
            messagebox.showerror(UI_COPY["delete_failed"], str(exc))
            return
        self.refresh()
        self.status.set(UI_COPY["deleted"].format(name=profile.display_name))

    def save_license(self) -> None:
        current = profile_manager.load_license_key(APP_DIR)
        key = simpledialog.askstring(
            UI_COPY["license_title"],
            UI_COPY["license_prompt"],
            initialvalue=current,
            show=None,
        )
        if key is None:
            return
        profile_manager.save_license_key(APP_DIR, key)
        if key.strip():
            os.environ["CLOAKBROWSER_LICENSE_KEY"] = key.strip()
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"[Environment]::SetEnvironmentVariable('CLOAKBROWSER_LICENSE_KEY','{key.strip()}','User')",
                ],
                check=False,
            )
        messagebox.showinfo(UI_COPY["done"], UI_COPY["license_done"])

    def run_command_window(self, title: str, command: list[str]) -> None:
        output = Toplevel(self.root)
        output.title(title)
        output.geometry("780x440")
        apply_window_theme(output)

        header = themed_frame(output)
        header.pack(fill=X, padx=14, pady=(14, 8))
        themed_label(header, title, font=FONTS["body_strong"]).pack(anchor="w")

        text = Text(
            output,
            wrap="word",
            bg="#050607",
            fg=THEME["text"],
            insertbackground=THEME["text"],
            relief="flat",
            padx=12,
            pady=12,
            font=FONTS["mono"],
        )
        text.pack(fill=BOTH, expand=True, padx=14, pady=(0, 14))

        def worker() -> None:
            proc = subprocess.Popen(
                command,
                cwd=str(APP_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                text.insert(END, line)
                text.see(END)
            proc.wait()
            text.insert(END, f"\nExit code: {proc.returncode}\n")
            text.see(END)

        threading.Thread(target=worker, daemon=True).start()

    def install_core(self) -> None:
        self.run_command_window(
            UI_COPY["download_core_title"],
            [str(PYTHON), "-m", "cloakbrowser", "install"],
        )

    def import_core(self) -> None:
        messagebox.showwarning(UI_COPY["core_warning_title"], UI_COPY["core_warning"])
        path = filedialog.askopenfilename(
            title=UI_COPY["choose_chrome"],
            filetypes=[("Chromium executable", "chrome.exe"), ("All files", "*.*")],
        )
        if not path:
            return
        profile_manager.save_binary_path(APP_DIR, path)
        os.environ["CLOAKBROWSER_BINARY_PATH"] = path
        messagebox.showinfo(UI_COPY["done"], UI_COPY["core_saved"].format(path=path))

    def diagnostics(self) -> None:
        self.run_command_window(
            UI_COPY["diagnostics_title"],
            [str(PYTHON), "-m", "cloakbrowser", "info", "--quick"],
        )

    def setup_shortcuts(self, silent: bool = False) -> None:
        self.write_desktop_shortcuts()
        if not silent:
            messagebox.showinfo(UI_COPY["done"], UI_COPY["shortcuts_done"])

    def write_desktop_shortcuts(self) -> None:
        profiles = profile_manager.list_profiles(PROFILES_DIR)
        data = {
            "base": str(APP_DIR),
            "profiles": [
                {"name": p.display_name, "id": p.profile_id}
                for p in profiles
            ],
        }
        payload = json.dumps(data, ensure_ascii=False)
        script = r"""
$Data = $Input | ConvertFrom-Json
$Base = $Data.base
$Desktop = [Environment]::GetFolderPath('Desktop')
$Shell = New-Object -ComObject WScript.Shell
$Chrome = Join-Path $env:USERPROFILE '.cloakbrowser\chromium-146.0.7680.177.5\chrome.exe'
$Icon = if (Test-Path -LiteralPath $Chrome) { $Chrome + ',0' } else { 'shell32.dll,220' }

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

New-Link 'CloakBrowser 管理面板.lnk' (Join-Path $Base 'manager_panel.cmd') '' 'Open CloakBrowser manager panel'
New-Link 'CloakBrowser - 新建窗口.lnk' (Join-Path $Base 'new_profile.cmd') '' 'Create a new CloakBrowser profile'
New-Link 'CloakBrowser - 删除窗口.lnk' (Join-Path $Base 'delete_profile.cmd') '' 'Delete a CloakBrowser profile'

foreach ($Profile in $Data.profiles) {
    New-Link ('CloakBrowser - ' + $Profile.name + '.lnk') (Join-Path $Base 'open_profile.cmd') $Profile.id ('Open CloakBrowser profile: ' + $Profile.name)
}
"""
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            input=payload,
            text=True,
            encoding="utf-8",
            cwd=str(APP_DIR),
            check=False,
        )


class ProfileDialog:
    def __init__(
        self,
        parent: Tk,
        title: str,
        display_name: str = "",
        start_url: str = "https://example.com",
        proxy: str = "",
        notes: str = "",
    ) -> None:
        self.result: tuple[str, str, str, str] | None = None
        self.window = Toplevel(parent)
        self.window.title(title)
        self.window.geometry("560x330")
        self.window.resizable(False, False)
        apply_window_theme(self.window)
        self.window.grab_set()

        shell = themed_frame(self.window)
        shell.pack(fill=BOTH, expand=True, padx=18, pady=18)
        themed_label(shell, title, font=FONTS["title"]).pack(anchor="w", pady=(0, 14))

        self.name_var = StringVar(value=display_name)
        self.url_var = StringVar(value=start_url)
        self.proxy_var = StringVar(value=proxy)
        self.notes_var = StringVar(value=notes)

        self.add_row(shell, UI_COPY["name"], self.name_var)
        self.add_row(shell, UI_COPY["start_url"], self.url_var)
        self.add_row(shell, UI_COPY["proxy"], self.proxy_var)
        self.add_row(shell, UI_COPY["notes"], self.notes_var)

        row = themed_frame(shell)
        row.pack(fill=X, pady=(18, 0))
        make_button(row, UI_COPY["save"], self.save, kind="primary").pack(side=LEFT, padx=(0, 8))
        make_button(row, UI_COPY["cancel"], self.window.destroy).pack(side=LEFT)

        self.window.wait_window()

    def add_row(self, parent: Frame, label: str, var: StringVar) -> None:
        row = themed_frame(parent)
        row.pack(fill=X, pady=7)
        themed_label(row, label, width=10, color=THEME["muted"]).pack(side=LEFT)
        field = themed_entry(row, var)
        field.pack(side=RIGHT, fill=X, expand=True, ipady=7)

    def save(self) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror(UI_COPY["error"], UI_COPY["name_required"])
            return
        self.result = (
            name,
            self.url_var.get().strip() or "https://example.com",
            self.proxy_var.get().strip(),
            self.notes_var.get().strip(),
        )
        self.window.destroy()


def main() -> None:
    root = Tk()
    ManagerPanel(root)
    root.mainloop()


if __name__ == "__main__":
    main()
