"""主窗口：左侧导航 + 右侧页面容器，并维护全局状态。"""

import tkinter as tk

from .. import config
from ..models import AppData
from ..service import ReplyService
from ..storage import Storage
from .pages.archive import ArchivePage
from .pages.chat import ChatPage
from .pages.home import HomePage
from .pages.settings import SettingsPage
from .theme import setup
from .widgets import NavItem


class MainWindow:
    """应用主窗口。"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.storage = Storage()
        self.data = self.storage.load()
        self.service = ReplyService()
        self.last_scene = "fresh"

        self._toast_label = None

        self.root.title(config.APP_FULL_NAME)
        self.root.configure(bg=config.BG)
        self.root.minsize(920, 560)
        self._center_window()

        setup(self.root)
        self._build_layout()
        self.show_page("home")

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- 布局 ----------
    def _center_window(self):
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(config.WINDOW_WIDTH, screen_w - 40)
        height = min(config.WINDOW_HEIGHT, screen_h - 80)
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2 - 20)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _build_layout(self):
        sidebar = tk.Frame(self.root, bg=config.SIDEBAR_BG, width=config.SIDEBAR_WIDTH)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=config.SIDEBAR_BG)
        brand.pack(fill="x", padx=20, pady=(22, 24))

        logo = tk.Canvas(brand, width=40, height=40, bg=config.SIDEBAR_BG, highlightthickness=0)
        logo.pack(side="left")
        logo.create_oval(2, 2, 38, 38, fill=config.PRIMARY, outline="")
        logo.create_text(20, 20, text="栖", fill="#FFFFFF", font=config.font(14, True))

        brand_text = tk.Frame(brand, bg=config.SIDEBAR_BG)
        brand_text.pack(side="left", padx=(10, 0))
        tk.Label(brand_text, text=config.APP_NAME, bg=config.SIDEBAR_BG, fg=config.TEXT,
                 font=config.font(14, True)).pack(anchor="w")
        tk.Label(brand_text, text="校园沟通助手", bg=config.SIDEBAR_BG, fg=config.MUTED,
                 font=config.font(8)).pack(anchor="w")

        self.nav_items = {}
        nav_defs = [
            ("home", "首页"),
            ("chat", "对话"),
            ("archive", "校园档案"),
            ("settings", "设置"),
        ]
        for key, text in nav_defs:
            item = NavItem(sidebar, text, command=lambda k=key: self._on_nav(k))
            item.pack(fill="x", pady=1)
            self.nav_items[key] = item

        footer = tk.Frame(sidebar, bg=config.SIDEBAR_BG)
        footer.pack(side="bottom", fill="x", padx=20, pady=18)
        tk.Frame(footer, bg=config.LINE, height=1).pack(fill="x", pady=(0, 12))
        tk.Label(footer, text="数据只保存在本机", bg=config.SIDEBAR_BG, fg=config.MUTED,
                 font=config.font(8)).pack(anchor="w")
        tk.Label(footer, text="提供沟通建议，\n不替代专业心理咨询。", bg=config.SIDEBAR_BG,
                 fg=config.MUTED, font=config.font(8), justify="left").pack(anchor="w", pady=(4, 0))

        content = tk.Frame(self.root, bg=config.BG)
        content.pack(side="left", fill="both", expand=True)
        content.grid_rowconfigure(0, weight=1)
        content.grid_columnconfigure(0, weight=1)

        self.pages = {
            "home": HomePage(content, self),
            "chat": ChatPage(content, self),
            "archive": ArchivePage(content, self),
            "settings": SettingsPage(content, self),
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

    # ---------- 页面切换 ----------
    def _on_nav(self, key: str):
        if key == "chat":
            self.open_chat(self.last_scene)
        else:
            self.show_page(key)

    def show_page(self, key: str):
        page = self.pages[key]
        page.tkraise()
        if hasattr(page, "refresh"):
            page.refresh()
        self._set_nav(key)

    def open_chat(self, scene_id: str):
        self.pages["chat"].show_scene(scene_id)
        self.pages["chat"].tkraise()
        self._set_nav("chat")

    def _set_nav(self, active_key: str):
        for key, item in self.nav_items.items():
            item.set_active(key == active_key)

    # ---------- 数据访问 ----------
    def get_messages(self, scene_id: str) -> list:
        return self.data.sessions.setdefault(scene_id, [])

    def all_messages(self) -> list:
        messages = []
        for items in self.data.sessions.values():
            messages.extend(items)
        return messages

    def save(self):
        self.storage.save(self.data)

    def reset_data(self):
        self.data = AppData()
        self.storage.clear()
        self.storage.save(self.data)
        self.show_page("settings")

    def copy_text(self, text: str):
        if not text:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.toast("已复制到剪贴板")

    def toast(self, text: str):
        if self._toast_label is not None:
            try:
                self._toast_label.destroy()
            except tk.TclError:
                pass
        label = tk.Label(self.root, text=text, bg="#2B2A33", fg="#FFFFFF",
                         font=config.font(9), padx=16, pady=9)
        label.place(relx=0.5, rely=0.955, anchor="s")
        self._toast_label = label
        self.root.after(2200, lambda: self._hide_toast(label))

    def _hide_toast(self, label):
        try:
            label.destroy()
        except tk.TclError:
            pass
        if self._toast_label is label:
            self._toast_label = None

    def _on_close(self):
        self.save()
        self.root.destroy()
