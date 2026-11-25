"""界面样式：统一配置 ttk 滚动条等系统控件的外观。"""

from tkinter import ttk

from .. import config


def setup(root) -> ttk.Style:
    """初始化 ttk 主题，保证滚动条与整体风格一致。"""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(
        "Vertical.TScrollbar",
        gripcount=0,
        background="#DCD8EC",
        darkcolor="#DCD8EC",
        lightcolor="#DCD8EC",
        troughcolor=config.BG,
        bordercolor=config.BG,
        arrowcolor=config.MUTED,
        arrowsize=10,
        width=9,
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", "#C9C3E4")],
        arrowcolor=[("active", config.PRIMARY)],
    )
    return style
