"""设置页：话术风格、可选 AI 接入、数据导出与清空、关于说明。"""

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from ... import config
from ...ai_client import AIClient
from ...models import Settings
from ..widgets import Card, ChoiceChips, FlatButton, ScrollFrame

STYLE_OPTIONS = ["温和", "干练", "幽默", "简洁"]


class SettingsPage(tk.Frame):
    """设置与关于。"""

    def __init__(self, master, app):
        super().__init__(master, bg=config.BG)
        self.app = app

        self.style_var = tk.StringVar()
        self.url_var = tk.StringVar()
        self.key_var = tk.StringVar()
        self.model_var = tk.StringVar()

        self.status_text = "尚未测试连接"
        self.status_color = config.MUTED
        self.key_visible = False

        self.scroll = ScrollFrame(self, bg=config.BG)
        self.scroll.pack(fill="both", expand=True)

    def refresh(self):
        settings = self.app.data.settings
        self.style_var.set(settings.style or "温和")
        self.url_var.set(settings.ai_base_url)
        self.key_var.set(settings.ai_key)
        self.model_var.set(settings.ai_model)

        body = self.scroll.body
        for child in body.winfo_children():
            child.destroy()
        self.scroll.canvas.yview_moveto(0)

        wrapper = tk.Frame(body, bg=config.BG)
        wrapper.pack(fill="both", expand=True, padx=config.PAGE_PAD, pady=config.PAGE_PAD)

        tk.Label(wrapper, text="设置", bg=config.BG, fg=config.TEXT,
                 font=config.font(20, True)).pack(anchor="w")
        tk.Label(wrapper, text="调整话术风格与数据管理方式，所有设置只保存在本机。",
                 bg=config.BG, fg=config.MUTED, font=config.font(9)).pack(anchor="w", pady=(4, 16))

        self._build_style(wrapper)
        self._build_ai(wrapper)
        self._build_data(wrapper)
        self._build_about(wrapper)

    # ---------- 区块 ----------
    def _build_style(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        tk.Label(body, text="话术风格", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w")
        tk.Label(body, text="影响建议与话术的语气，不影响安全规则。",
                 bg=config.CARD_BG, fg=config.MUTED, font=config.font(9)).pack(anchor="w", pady=(2, 10))

        ChoiceChips(body, STYLE_OPTIONS, self.style_var).pack(fill="x")

    def _build_ai(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        tk.Label(body, text="AI 接入（可选）", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w")
        tk.Label(body,
                 text="留空时使用本地引擎，断网也能完整演示；填写后优先调用真实模型，失败自动回退本地。",
                 bg=config.CARD_BG, fg=config.MUTED, font=config.font(9),
                 wraplength=780, justify="left").pack(anchor="w", pady=(2, 10))

        self._field(body, "接口地址（填到 /v1 或完整 /chat/completions）", self.url_var,
                    "例如：https://api.example.com/v1")
        self._field(body, "模型名称", self.model_var, "例如：gpt-4o-mini、deepseek-chat")

        tk.Label(body, text="API 密钥", bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w")
        key_row = tk.Frame(body, bg=config.CARD_BG)
        key_row.pack(fill="x", pady=(4, 12))
        self.key_entry = tk.Entry(
            key_row, textvariable=self.key_var, font=config.font(10), bg="#F7F6FC",
            fg=config.TEXT, relief="flat", bd=0, highlightthickness=1,
            highlightbackground=config.LINE, highlightcolor=config.PRIMARY,
            insertbackground=config.TEXT, show="*",
        )
        self.key_entry.pack(side="left", fill="x", expand=True, ipady=7)
        FlatButton(key_row, "显示", command=self._toggle_key, bg="#F4F2FF",
                   fg=config.PRIMARY_DARK, hover="#E7E2FF", font_=config.font(9),
                   padx=10, pady=5).pack(side="left", padx=(8, 0))

        action_row = tk.Frame(body, bg=config.CARD_BG)
        action_row.pack(fill="x", pady=(4, 6))
        FlatButton(action_row, "测试连接", command=self._test,
                   bg="#F4F2FF", fg=config.PRIMARY_DARK, hover="#E7E2FF",
                   font_=config.font(9), padx=14, pady=6).pack(side="left")
        FlatButton(action_row, "保存设置", command=self._save,
                   bg=config.PRIMARY, fg="#FFFFFF", hover=config.PRIMARY_DARK,
                   font_=config.font(9), padx=16, pady=6).pack(side="left", padx=(8, 0))

        self.status_label = tk.Label(body, text=self.status_text, bg=config.CARD_BG,
                                     fg=self.status_color, font=config.font(9),
                                     wraplength=760, justify="left")
        self.status_label.pack(anchor="w", pady=(2, 0))

    def _build_data(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        tk.Label(body, text="数据管理", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w")
        tk.Label(body, text="数据文件位置：" + str(config.data_file()),
                 bg=config.CARD_BG, fg=config.MUTED, font=config.font(9),
                 wraplength=800, justify="left").pack(anchor="w", pady=(2, 10))

        row = tk.Frame(body, bg=config.CARD_BG)
        row.pack(fill="x")
        FlatButton(row, "导出 JSON", command=self._export,
                   bg="#F4F2FF", fg=config.PRIMARY_DARK, hover="#E7E2FF",
                   font_=config.font(9), padx=14, pady=6).pack(side="left")
        FlatButton(row, "清空全部数据", command=self._clear,
                   bg="#FDECEC", fg=config.DANGER, hover="#FBDDDD",
                   font_=config.font(9), padx=14, pady=6).pack(side="left", padx=(8, 0))

    def _build_about(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 24))
        body = card.body

        tk.Label(body, text="关于云栖", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w")
        lines = [
            f"{config.APP_FULL_NAME}  V{config.VERSION}",
            "开发语言：Python（仅标准库，无第三方依赖）",
            "开发工具：TRAE",
            "适用场景：校园沟通与关系处理，提供建议与参考话术。",
            "安全声明：不做心理诊断，不替代专业心理咨询；遇到高风险情况会优先引导求助。",
        ]
        for line in lines:
            tk.Label(body, text=line, bg=config.CARD_BG, fg=config.TEXT_SUB,
                     font=config.font(9), wraplength=800, justify="left").pack(anchor="w", pady=1)

    # ---------- 小部件 ----------
    def _field(self, parent, label: str, variable, hint: str):
        tk.Label(parent, text=label, bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w")
        tk.Entry(parent, textvariable=variable, font=config.font(10), bg="#F7F6FC",
                 fg=config.TEXT, relief="flat", bd=0, highlightthickness=1,
                 highlightbackground=config.LINE, highlightcolor=config.PRIMARY,
                 insertbackground=config.TEXT).pack(fill="x", ipady=7, pady=(4, 2))
        tk.Label(parent, text=hint, bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(8)).pack(anchor="w", pady=(0, 10))

    # ---------- 事件 ----------
    def _toggle_key(self):
        self.key_visible = not self.key_visible
        self.key_entry.configure(show="" if self.key_visible else "*")

    def _current_settings(self) -> Settings:
        return Settings(
            style=self.style_var.get() or "温和",
            ai_base_url=self.url_var.get().strip(),
            ai_key=self.key_var.get().strip(),
            ai_model=self.model_var.get().strip(),
        )

    def _set_status(self, text: str, color: str):
        self.status_text = text
        self.status_color = color
        if hasattr(self, "status_label") and self.status_label.winfo_exists():
            self.status_label.configure(text=text, fg=color)

    def _save(self):
        current = self._current_settings()
        settings = self.app.data.settings
        settings.style = current.style
        settings.ai_base_url = current.ai_base_url
        settings.ai_key = current.ai_key
        settings.ai_model = current.ai_model
        self.app.save()
        self.app.toast("设置已保存")

    def _test(self):
        self._set_status("正在测试连接…", config.MUTED)
        settings = self._current_settings()
        threading.Thread(target=self._run_test, args=(settings,), daemon=True).start()

    def _run_test(self, settings: Settings):
        ok, message = AIClient(settings, timeout=15).test()
        color = config.SUCCESS if ok else config.DANGER
        self.app.root.after(0, lambda: self._set_status(message, color))

    def _export(self):
        path = filedialog.asksaveasfilename(
            parent=self.app.root,
            title="导出数据",
            defaultextension=".json",
            initialfile="云栖数据备份.json",
            filetypes=[("JSON 文件", "*.json")],
        )
        if not path:
            return
        ok = self.app.storage.export(self.app.data, Path(path))
        self.app.toast("导出成功" if ok else "导出失败，请检查目标路径")

    def _clear(self):
        confirmed = messagebox.askyesno(
            "清空全部数据",
            "将删除校园档案、全部对话与打卡记录，且无法恢复。确定继续吗？",
            parent=self.app.root,
        )
        if not confirmed:
            return
        self.app.reset_data()
        self.app.toast("本地数据已清空")
