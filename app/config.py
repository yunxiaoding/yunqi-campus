"""全局配置：应用信息、界面配色、字体与本地数据目录。

所有界面模块统一从这里取色和取字号，避免颜色散落各处。
"""

from pathlib import Path
import os

APP_NAME = "云栖"
APP_FULL_NAME = "云栖——校园沟通助手"
VERSION = "1.0.0"
BUILD_DATE = "2026-11-25"
DATA_FILE_NAME = "campus_data.json"

# ---------- 配色 ----------
BG = "#F4F3FA"           # 页面底色
SIDEBAR_BG = "#FFFFFF"   # 侧边栏底色
CARD_BG = "#FFFFFF"      # 卡片底色
PRIMARY = "#6C5CE7"      # 主色
PRIMARY_DARK = "#5646C9"
PRIMARY_SOFT = "#EFECFF" # 主色淡底
TEXT = "#2B2A33"         # 主文字
TEXT_SUB = "#6B6879"     # 次级文字
MUTED = "#9A96A8"        # 弱化文字
LINE = "#E7E4F2"         # 分割线
SUCCESS = "#12B886"
WARNING = "#F08C00"
DANGER = "#E03131"
USER_BUBBLE = "#6C5CE7"  # 用户气泡
USER_BUBBLE_TEXT = "#FFFFFF"
AI_BUBBLE = "#FFFFFF"    # 助手气泡
AI_BUBBLE_TEXT = "#2B2A33"
SCRIPT_BG = "#F6F4FF"    # 话术引用块

# ---------- 字体 ----------
FONT_FAMILY = "Microsoft YaHei UI"

# ---------- 尺寸 ----------
WINDOW_WIDTH = 1180
WINDOW_HEIGHT = 760
SIDEBAR_WIDTH = 208
PAGE_PAD = 26


def font(size: int = 11, bold: bool = False) -> tuple:
    """生成统一字体元组。"""
    return (FONT_FAMILY, size, "bold") if bold else (FONT_FAMILY, size)


def data_dir() -> Path:
    """返回本地数据目录，优先使用 Windows 的 APPDATA。"""
    base = os.environ.get("APPDATA")
    root = Path(base) if base else Path.home() / ".config"
    folder = root / "YunQiCampus"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def data_file() -> Path:
    """返回本地数据文件的完整路径。"""
    return data_dir() / DATA_FILE_NAME
