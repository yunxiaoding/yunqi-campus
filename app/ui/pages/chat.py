"""对话页：场景横幅、消息流、快捷问题与输入区。

回复请求放在后台线程执行，界面通过 after() 回到主线程更新，
避免网络较慢时窗口卡住。
"""

import threading
import time
import tkinter as tk

from ... import config
from ...models import Message
from ...scenes import SCENES, get_scene
from ..widgets import FlatButton, ScrollFrame

SOURCE_LABELS = {
    "local": "本地引擎 · 断网可用",
    "ai": "AI 生成",
    "safety": "安全提示",
    "pending": "正在整理",
}


class ChatPage(tk.Frame):
    """单个对话页，切换场景时复用同一个页面。"""

    def __init__(self, master, app):
        super().__init__(master, bg=config.BG)
        self.app = app
        self.scene_id = "fresh"
        self.sending = False
        self._build()

    # ---------- 界面搭建 ----------
    def _build(self):
        header = tk.Frame(self, bg=config.CARD_BG, height=80)
        header.pack(fill="x")
        header.pack_propagate(False)

        title_box = tk.Frame(header, bg=config.CARD_BG)
        title_box.pack(side="left", padx=24, pady=12)
        self.title_label = tk.Label(title_box, text="", bg=config.CARD_BG, fg=config.TEXT,
                                    font=config.font(16, True), anchor="w")
        self.title_label.pack(anchor="w")
        self.desc_label = tk.Label(title_box, text="", bg=config.CARD_BG, fg=config.MUTED,
                                   font=config.font(9), anchor="w")
        self.desc_label.pack(anchor="w", pady=(3, 0))

        action_box = tk.Frame(header, bg=config.CARD_BG)
        action_box.pack(side="right", padx=24)
        FlatButton(action_box, "切换场景", command=self._pick_scene,
                   bg=config.PRIMARY, fg="#FFFFFF", hover=config.PRIMARY_DARK,
                   font_=config.font(9), padx=16, pady=8).pack(side="right")

        footer = tk.Frame(self, bg=config.CARD_BG)
        footer.pack(side="bottom", fill="x")

        self.quick_row = tk.Frame(footer, bg=config.CARD_BG)
        self.quick_row.pack(fill="x", padx=20, pady=(10, 0))

        input_row = tk.Frame(footer, bg=config.CARD_BG)
        input_row.pack(fill="x", padx=20, pady=(10, 4))
        self.input = tk.Text(
            input_row, height=2, font=config.font(11), bg="#F7F6FC", fg=config.TEXT,
            relief="flat", bd=0, highlightthickness=1, highlightbackground=config.LINE,
            highlightcolor=config.PRIMARY, wrap="word", padx=10, pady=8,
            insertbackground=config.TEXT,
        )
        self.input.pack(side="left", fill="x", expand=True)
        self.input.bind("<Return>", self._on_return)

        FlatButton(input_row, "发送", command=self.send, bg=config.PRIMARY, fg="#FFFFFF",
                   hover=config.PRIMARY_DARK, font_=config.font(10, True),
                   padx=20, pady=12).pack(side="left", padx=(10, 0))

        tk.Label(footer, text="Enter 发送 · Shift+Enter 换行 · 对话只保存在本机",
                 bg=config.CARD_BG, fg=config.MUTED, font=config.font(8)).pack(pady=(0, 8))

        self.scroll = ScrollFrame(self, bg="#F1F0F8")
        self.scroll.pack(fill="both", expand=True)
        self.msg_box = tk.Frame(self.scroll.body, bg="#F1F0F8")
        self.msg_box.pack(fill="both", expand=True, padx=22, pady=14)

    # ---------- 展示 ----------
    def show_scene(self, scene_id: str):
        self.scene_id = scene_id
        self.app.last_scene = scene_id
        scene = get_scene(scene_id)

        desc = scene["desc"]
        profile = self.app.data.profile
        if profile and not profile.is_empty():
            desc += " · 参考档案：" + (profile.nickname or "已填写")
        self.title_label.configure(text=scene["name"])
        self.desc_label.configure(text=desc)

        for child in self.quick_row.winfo_children():
            child.destroy()
        tk.Label(self.quick_row, text="可以这样问：", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(8)).pack(side="left", padx=(0, 6))
        for text in scene["quick_replies"]:
            FlatButton(self.quick_row, text, command=lambda t=text: self._fill_input(t),
                       bg="#F4F2FF", fg=config.PRIMARY_DARK, hover="#E7E2FF",
                       font_=config.font(9), padx=10, pady=5).pack(side="left", padx=(0, 6))

        self.refresh()

    def refresh(self):
        self._render_messages()
        self.scroll.to_bottom()

    def _render_messages(self):
        for child in self.msg_box.winfo_children():
            child.destroy()

        messages = self.app.get_messages(self.scene_id)
        if not messages:
            empty = tk.Frame(self.msg_box, bg="#F1F0F8")
            empty.pack(fill="x", pady=70)
            tk.Label(empty, text="从下面的快捷问题开始，也可以直接说出你遇到的事。",
                     bg="#F1F0F8", fg=config.MUTED, font=config.font(10)).pack()
            return

        last_index = len(messages) - 1
        for index, message in enumerate(messages):
            self._render_message(message, index == last_index)

    def _render_message(self, message: Message, is_last: bool):
        row = tk.Frame(self.msg_box, bg="#F1F0F8")
        row.pack(fill="x", pady=5)

        if message.role == "user":
            bubble = tk.Frame(row, bg=config.USER_BUBBLE)
            bubble.pack(side="right")
            tk.Label(bubble, text=message.text, bg=config.USER_BUBBLE, fg=config.USER_BUBBLE_TEXT,
                     font=config.font(10), wraplength=460, justify="left",
                     padx=14, pady=10).pack()
            return

        card = tk.Frame(row, bg=config.AI_BUBBLE, highlightthickness=1,
                        highlightbackground=config.LINE)
        card.pack(side="left", fill="x", expand=True, padx=(0, 80))
        inner = tk.Frame(card, bg=config.AI_BUBBLE)
        inner.pack(fill="x", padx=16, pady=12)

        if message.source == "pending":
            tk.Label(inner, text="正在整理思路…", bg=config.AI_BUBBLE, fg=config.MUTED,
                     font=config.font(10)).pack(anchor="w")
            return

        if message.ref:
            tk.Label(inner, text=message.ref, bg=config.AI_BUBBLE, fg=config.PRIMARY,
                     font=config.font(8)).pack(anchor="w", pady=(0, 6))

        if message.empathy:
            tk.Label(inner, text=message.empathy, bg=config.AI_BUBBLE, fg=config.AI_BUBBLE_TEXT,
                     font=config.font(11), wraplength=560, justify="left").pack(anchor="w")

        if message.suggestions:
            tk.Label(inner, text="可以这样做", bg=config.AI_BUBBLE, fg=config.TEXT_SUB,
                     font=config.font(9, True)).pack(anchor="w", pady=(10, 4))
            for item in message.suggestions:
                line = tk.Frame(inner, bg=config.AI_BUBBLE)
                line.pack(fill="x", pady=1)
                tk.Label(line, text="·", bg=config.AI_BUBBLE, fg=config.PRIMARY,
                         font=config.font(10, True)).pack(side="left", anchor="n")
                tk.Label(line, text=item, bg=config.AI_BUBBLE, fg=config.TEXT,
                         font=config.font(10), wraplength=550, justify="left").pack(
                    side="left", anchor="w", padx=(4, 0))

        if message.script:
            block = tk.Frame(inner, bg=config.SCRIPT_BG)
            block.pack(fill="x", pady=(10, 0))
            top = tk.Frame(block, bg=config.SCRIPT_BG)
            top.pack(fill="x", padx=12, pady=(8, 0))
            tk.Label(top, text="可以直接说", bg=config.SCRIPT_BG, fg=config.PRIMARY,
                     font=config.font(9, True)).pack(side="left")
            FlatButton(top, "复制", command=lambda s=message.script: self.app.copy_text(s),
                       bg="#FFFFFF", fg=config.PRIMARY, hover="#F0EDFF",
                       font_=config.font(9), padx=10, pady=3).pack(side="right")
            tk.Label(block, text=message.script, bg=config.SCRIPT_BG, fg=config.TEXT,
                     font=config.font(10), wraplength=540, justify="left").pack(
                anchor="w", padx=12, pady=(4, 10))

        foot = tk.Frame(inner, bg=config.AI_BUBBLE)
        foot.pack(fill="x", pady=(8, 0))
        tk.Label(foot, text=SOURCE_LABELS.get(message.source, "本地引擎"),
                 bg=config.AI_BUBBLE, fg=config.MUTED, font=config.font(8)).pack(side="left")
        if is_last and not self.sending:
            link = tk.Label(foot, text="重新生成", bg=config.AI_BUBBLE, fg=config.PRIMARY,
                            font=config.font(8), cursor="hand2")
            link.pack(side="right")
            link.bind("<Button-1>", lambda _event: self.regenerate())

    # ---------- 交互 ----------
    def _fill_input(self, text: str):
        self.input.delete("1.0", "end")
        self.input.insert("1.0", text)
        self.input.focus_set()

    def _on_return(self, _event):
        self.send()
        return "break"

    def send(self):
        if self.sending:
            return
        text = self.input.get("1.0", "end").strip()
        if not text:
            return

        messages = self.app.get_messages(self.scene_id)
        messages.append(Message(role="user", text=text))
        placeholder = Message(role="assistant", source="pending")
        messages.append(placeholder)

        history = [
            {"role": item.role, "text": item.text if item.role == "user" else (item.empathy or item.script)}
            for item in messages[:-2]
        ]

        self.input.delete("1.0", "end")
        self.sending = True
        self.app.save()
        self._render_messages()
        self.scroll.to_bottom()

        scene_id = self.scene_id
        threading.Thread(
            target=self._request,
            args=(scene_id, text, history, placeholder),
            daemon=True,
        ).start()

    def regenerate(self):
        if self.sending:
            return
        messages = self.app.get_messages(self.scene_id)
        while messages and messages[-1].role == "assistant":
            messages.pop()
        if not messages or messages[-1].role != "user":
            return

        last_user = messages[-1].text
        placeholder = Message(role="assistant", source="pending")
        messages.append(placeholder)

        history = [
            {"role": item.role, "text": item.text if item.role == "user" else (item.empathy or item.script)}
            for item in messages[:-2]
        ]

        self.sending = True
        self._render_messages()
        scene_id = self.scene_id
        threading.Thread(
            target=self._request,
            args=(scene_id, last_user, history, placeholder),
            daemon=True,
        ).start()

    def _request(self, scene_id: str, text: str, history: list, placeholder: Message):
        try:
            result = self.app.service.generate(
                scene_id, text, history, self.app.data.profile, self.app.data.settings
            )
        except Exception:
            result = {
                "empathy": "刚才的请求没有成功，把这句话再发一次试试。",
                "suggestions": [],
                "script": "",
                "source": "local",
            }
        self.app.root.after(0, lambda: self._apply(scene_id, placeholder, result))

    def _apply(self, scene_id: str, placeholder: Message, result: dict):
        placeholder.empathy = result.get("empathy", "")
        placeholder.suggestions = list(result.get("suggestions", []) or [])
        placeholder.script = result.get("script", "")
        placeholder.source = result.get("source", "local")
        placeholder.ref = result.get("ref", "")
        placeholder.time = time.time()

        self.sending = False
        self.app.save()
        if scene_id == self.scene_id:
            self._render_messages()
            self.scroll.to_bottom()

    def _pick_scene(self):
        top = tk.Toplevel(self)
        top.title("切换场景")
        top.configure(bg=config.BG)
        top.resizable(False, False)
        top.transient(self.app.root)
        top.grab_set()

        width, height = 640, 340
        x = self.app.root.winfo_rootx() + (self.app.root.winfo_width() - width) // 2
        y = self.app.root.winfo_rooty() + (self.app.root.winfo_height() - height) // 2
        top.geometry(f"{width}x{height}+{x}+{y}")

        tk.Label(top, text="选择一个场景", bg=config.BG, fg=config.TEXT,
                 font=config.font(13, True)).pack(anchor="w", padx=20, pady=(18, 8))

        grid = tk.Frame(top, bg=config.BG)
        grid.pack(fill="both", expand=True, padx=14, pady=(0, 16))
        for column in range(3):
            grid.columnconfigure(column, weight=1, uniform="pick")

        for index, scene in enumerate(SCENES):
            text = f"{scene['badge']}　{scene['name']}"
            button = FlatButton(
                grid, text,
                command=lambda sid=scene["id"]: self._choose_scene(top, sid),
                bg=config.CARD_BG, fg=config.TEXT, hover=config.PRIMARY_SOFT,
                font_=config.font(10), padx=10, pady=16,
            )
            button.grid(row=index // 3, column=index % 3, sticky="nsew", padx=6, pady=6)

    def _choose_scene(self, window, scene_id: str):
        window.destroy()
        self.show_scene(scene_id)
