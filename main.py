"""云栖——校园沟通助手：程序入口。

运行方式：
    python main.py

说明：启用高 DPI 感知并把界面缩放固定为 96 DPI 基准，
避免在 125% / 150% 缩放的屏幕上出现模糊或布局错位。
"""

import ctypes
import sys
import tkinter as tk

from app.ui.window import MainWindow


def _setup_dpi():
    """Windows 下声明 DPI 感知，保持界面清晰。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main():
    _setup_dpi()
    root = tk.Tk()
    root.tk.call("tk", "scaling", 96 / 72)
    MainWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
