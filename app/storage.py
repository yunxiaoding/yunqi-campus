"""本地存储：把 AppData 读写为 JSON 文件，支持导出与清空。

数据只保存在本机，不上传任何服务器。
"""

import json
import os
from pathlib import Path

from . import config
from .models import AppData


class Storage:
    """负责数据文件读写的轻量封装。"""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else config.data_file()

    def load(self) -> AppData:
        """读取数据；文件不存在或损坏时返回空数据。"""
        if not self.path.exists():
            return AppData()
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if not isinstance(raw, dict):
                return AppData()
            return AppData.from_dict(raw)
        except (OSError, ValueError, TypeError):
            return AppData()

    def save(self, data: AppData) -> bool:
        """原子写入，避免写一半损坏原文件。"""
        tmp = self.path.with_suffix(".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(data.to_dict(), fh, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
            return True
        except OSError:
            return False

    def export(self, data: AppData, target: Path) -> bool:
        """导出为可读 JSON 文件。"""
        try:
            with open(target, "w", encoding="utf-8") as fh:
                json.dump(data.to_dict(), fh, ensure_ascii=False, indent=2)
            return True
        except OSError:
            return False

    def clear(self) -> None:
        """删除本地数据文件。"""
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError:
            pass
