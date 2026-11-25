"""通用界面组件：卡片、按钮、滚动容器、导航项与轻提示。"""

import tkinter as tk
from tkinter import ttk

from .. import config


class Card(tk.Frame):
    """白底描边卡片，内部留白由 pad 控制。"""

    def __init__(self, master, pad: int = 18, bg: str = config.CARD_BG, **kwargs):
        super().__init__(
            master,
            bg=bg,
            bd=0,
            highlightthickness=1,
            highlightbackground=config.LINE,
            highlightcolor=config.LINE,
            **kwargs,
        )
        self.body = tk.Frame(self, bg=bg)
        self.body.pack(fill="both", expand=True, padx=pad, pady=pad)


class FlatButton(tk.Label):
    """扁平按钮：用 Label 实现，带悬停色与手型光标。"""

    def __init__(
        self,
        master,
        text: str,
        command=None,
        bg: str = config.PRIMARY,
        fg: str = "#FFFFFF",
        hover: str | None = None,
        font_=None,
        padx: int = 14,
        pady: int = 8,
        **kwargs,
    ):
        super().__init__(
            master,
            text=text,
            bg=bg,
            fg=fg,
            font=font_ or config.font(10, True),
            padx=padx,
            pady=pady,
            bd=0,
            cursor="hand2",
            **kwargs,
        )
        self._bg = bg
        self._hover = hover or bg
        self._command = command
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _event):
        self.configure(bg=self._hover)

    def _on_leave(self, _event):
        self.configure(bg=self._bg)

    def _on_click(self, _event):
        if callable(self._command):
            self._command()


class NavItem(tk.Frame):
    """侧边栏导航项，左侧有高亮竖条。"""

    def __init__(self, master, text: str, command):
        super().__init__(master, bg=config.SIDEBAR_BG, cursor="hand2")
        self._command = command
        self._active = False

        self.accent = tk.Frame(self, bg=config.SIDEBAR_BG, width=3)
        self.accent.pack(side="left", fill="y")

        self.label = tk.Label(
            self,
            text=text,
            bg=config.SIDEBAR_BG,
            fg=config.TEXT_SUB,
            font=config.font(11),
            anchor="w",
            padx=18,
            pady=11,
        )
        self.label.pack(side="left", fill="both", expand=True)

        for widget in (self, self.label):
            widget.bind("<Button-1>", self._on_click)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

    def _on_click(self, _event):
        if callable(self._command):
            self._command()

    def _on_enter(self, _event):
        if not self._active:
            self._paint(config.PRIMARY_SOFT, config.TEXT_SUB)

    def _on_leave(self, _event):
        if not self._active:
            self._paint(config.SIDEBAR_BG, config.TEXT_SUB)

    def _paint(self, bg: str, fg: str) -> None:
        self.configure(bg=bg)
        self.label.configure(bg=bg, fg=fg)

    def set_active(self, active: bool) -> None:
        self._active = active
        if active:
            self._paint(config.PRIMARY_SOFT, config.PRIMARY)
            self.accent.configure(bg=config.PRIMARY)
        else:
            self._paint(config.SIDEBAR_BG, config.TEXT_SUB)
            self.accent.configure(bg=config.SIDEBAR_BG)


class ChoiceChips(tk.Frame):
    """单选标签组：选中项用主色实底，未选中用浅底，状态一目了然。"""

    def __init__(self, master, options: list, variable, bg: str = config.CARD_BG,
                 columns: int = 0, on_change=None):
        super().__init__(master, bg=bg)
        self.options = list(options)
        self.variable = variable
        self.bg = bg
        self.columns = columns
        self.on_change = on_change
        self._labels = {}

        self._trace = variable.trace_add("write", lambda *_: self._paint())
        self.bind("<Destroy>", self._on_destroy)
        self._build()

    def _on_destroy(self, event):
        if event.widget is self:
            try:
                self.variable.trace_remove("write", self._trace)
            except Exception:
                pass

    def _build(self):
        for index, option in enumerate(self.options):
            label = tk.Label(
                self, text=option, font=config.font(9), padx=12, pady=5,
                bd=0, cursor="hand2",
            )
            if self.columns:
                label.grid(row=index // self.columns, column=index % self.columns,
                           sticky="w", padx=(0, 6), pady=3)
            else:
                label.pack(side="left", padx=(0, 8))
            label.bind("<Button-1>", lambda _event, value=option: self._choose(value))
            self._labels[option] = label
        self._paint()

    def _choose(self, value: str):
        self.variable.set(value)
        if callable(self.on_change):
            self.on_change(value)

    def _paint(self):
        selected = self.variable.get()
        for option, label in self._labels.items():
            try:
                if option == selected:
                    label.configure(bg=config.PRIMARY, fg="#FFFFFF")
                else:
                    label.configure(bg="#F7F6FC", fg=config.TEXT_SUB)
            except tk.TclError:
                pass


class ScrollFrame(tk.Frame):
    """带竖向滚动条的容器，内容放在 self.body 中。"""

    def __init__(self, master, bg: str = config.BG):
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, bd=0, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.body = tk.Frame(self.canvas, bg=bg)
        self._window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")

        self.body.bind("<Configure>", self._sync_scroll_region)
        self.canvas.bind("<Configure>", self._sync_width)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _sync_scroll_region(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _sync_width(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def _bind_wheel(self, _event=None):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _event=None):
        self.canvas.unbind_all("<MouseWheel>")

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def to_bottom(self):
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def clear(self):
        for child in self.body.winfo_children():
            child.destroy()
