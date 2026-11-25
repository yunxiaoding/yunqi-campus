"""首页「心境」：问候、今日一句、状态指数、今日小行动、九大场景与最近对话。"""

import tkinter as tk
from datetime import datetime

from ... import config
from ... import daily_action, mood
from ...scenes import SCENES, get_scene
from ..widgets import Card, FlatButton, ScrollFrame

DAILY_TIPS = [
    "好的沟通从听清对方这句话背后的感受开始。",
    "不用急着表现完美，真诚比技巧更长久。",
    "关系往前推一小步，比原地猜来猜去更有用。",
    "先照顾好自己的情绪，再回应别人。",
    "把评价换成具体描述，对方更容易接住。",
    "边界清楚，关系才轻松。",
    "日常里的小在意，是长期关系的底气。",
]


def _bind_click(widget, callback):
    """给控件及其所有子控件绑定左键点击。"""
    widget.bind("<Button-1>", lambda _event: callback())
    for child in widget.winfo_children():
        _bind_click(child, callback)


def _format_time(timestamp: float) -> str:
    moment = datetime.fromtimestamp(timestamp)
    today = datetime.now().date()
    if moment.date() == today:
        return moment.strftime("今天 %H:%M")
    if (today - moment.date()).days == 1:
        return moment.strftime("昨天 %H:%M")
    return moment.strftime("%m-%d")


class HomePage(tk.Frame):
    """首页。每次展示时重新计算数据并重建内容。"""

    def __init__(self, master, app):
        super().__init__(master, bg=config.BG)
        self.app = app

        self.scroll = ScrollFrame(self, bg=config.BG)
        self.scroll.pack(fill="both", expand=True)

    def refresh(self):
        body = self.scroll.body
        for child in body.winfo_children():
            child.destroy()
        self.scroll.canvas.yview_moveto(0)

        wrapper = tk.Frame(body, bg=config.BG)
        wrapper.pack(fill="both", expand=True, padx=config.PAGE_PAD, pady=config.PAGE_PAD)

        self._build_header(wrapper)
        self._build_tip(wrapper)
        self._build_metrics(wrapper)
        self._build_scenes(wrapper)
        self._build_recent(wrapper)

    # ---------- 各区块 ----------
    def _build_header(self, parent):
        now = datetime.now()
        hour = now.hour
        if hour < 6:
            period = "夜深了"
        elif hour < 12:
            period = "早上好"
        elif hour < 18:
            period = "下午好"
        else:
            period = "晚上好"

        name = self.app.data.profile.nickname
        greeting = f"{period}，{name}" if name else f"{period}，同学"
        date_text = f"{now.year} 年 {now.month} 月 {now.day} 日 · 周{'一二三四五六日'[now.weekday()]}"

        row = tk.Frame(parent, bg=config.BG)
        row.pack(fill="x")
        tk.Label(row, text=greeting, bg=config.BG, fg=config.TEXT, font=config.font(21, True)).pack(side="left")
        tk.Label(row, text=date_text, bg=config.BG, fg=config.MUTED, font=config.font(10)).pack(side="right", pady=(10, 0))

    def _build_tip(self, parent):
        ordinal = datetime.now().toordinal()
        tip = DAILY_TIPS[ordinal % len(DAILY_TIPS)]

        strip = tk.Frame(parent, bg=config.PRIMARY_SOFT)
        strip.pack(fill="x", pady=(16, 0))
        tk.Label(strip, text="今日一句", bg=config.PRIMARY_SOFT, fg=config.PRIMARY,
                 font=config.font(9, True)).pack(side="left", padx=(16, 10), pady=12)
        tk.Label(strip, text=tip, bg=config.PRIMARY_SOFT, fg=config.PRIMARY_DARK,
                 font=config.font(10), anchor="w").pack(side="left", fill="x", expand=True, pady=12)

    def _build_metrics(self, parent):
        data = self.app.data
        messages = self.app.all_messages()

        mood_result = mood.calc(messages)
        task_state = daily_action.ensure_today(data.task)
        action = daily_action.get_action(task_state.task_id)
        self.app.save()

        week_count = 0
        scene_count = 0
        now = datetime.now().timestamp()
        for scene_id, msgs in data.sessions.items():
            recent = [m for m in msgs if now - m.time <= 7 * 24 * 3600 and m.role == "user"]
            if recent:
                scene_count += 1
                week_count += len(recent)

        grid = tk.Frame(parent, bg=config.BG)
        grid.pack(fill="x", pady=(16, 0))
        for column in range(3):
            grid.columnconfigure(column, weight=1, uniform="metric")

        self._metric_mood(grid, mood_result).grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=0)
        self._metric_task(grid, action, task_state).grid(row=0, column=1, sticky="nsew", padx=8)
        self._metric_week(grid, week_count, scene_count).grid(row=0, column=2, sticky="nsew", padx=(8, 0))

    def _metric_card(self, parent):
        card = Card(parent, pad=16)
        card.configure(height=150)
        card.grid_propagate(False)
        return card

    def _metric_mood(self, parent, result):
        card = self._metric_card(parent)
        body = card.body
        tk.Label(body, text="状态指数 · 近 7 天", bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w")

        value_row = tk.Frame(body, bg=config.CARD_BG)
        value_row.pack(anchor="w", pady=(6, 2))
        score_text = str(result["score"]) if result["score"] is not None else "--"
        tk.Label(value_row, text=score_text, bg=config.CARD_BG, fg=config.PRIMARY,
                 font=config.font(26, True)).pack(side="left")
        tk.Label(value_row, text=" / 100", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(9)).pack(side="left", pady=(12, 0))

        tag = tk.Label(body, text=result["trend"], bg=config.PRIMARY_SOFT, fg=config.PRIMARY_DARK,
                       font=config.font(9), padx=8, pady=2)
        tag.pack(anchor="w", pady=(0, 6))
        tk.Label(body, text=result["note"], bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(9), wraplength=220, justify="left").pack(anchor="w")
        return card

    def _metric_task(self, parent, action, state):
        card = self._metric_card(parent)
        body = card.body
        tk.Label(body, text="今日小行动", bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w")
        tk.Label(body, text=action["text"], bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(10, True), wraplength=220, justify="left").pack(anchor="w", pady=(6, 4))
        tk.Label(body, text=f"已连续 {state.streak} 天", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(9)).pack(anchor="w")

        if state.done:
            button = FlatButton(body, "已完成 · 点击取消", command=self._toggle_task,
                                bg="#E8F8F2", fg=config.SUCCESS, hover="#DDF4EC", font_=config.font(9))
        else:
            button = FlatButton(body, "完成打卡", command=self._toggle_task,
                                bg=config.PRIMARY, fg="#FFFFFF", hover=config.PRIMARY_DARK,
                                font_=config.font(9), padx=12, pady=5)
        button.pack(anchor="w", pady=(8, 0))
        return card

    def _metric_week(self, parent, week_count, scene_count):
        card = self._metric_card(parent)
        body = card.body
        tk.Label(body, text="本周对话", bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w")
        value_row = tk.Frame(body, bg=config.CARD_BG)
        value_row.pack(anchor="w", pady=(6, 2))
        tk.Label(value_row, text=str(week_count), bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(26, True)).pack(side="left")
        tk.Label(value_row, text=" 条", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(9)).pack(side="left", pady=(12, 0))
        tk.Label(body, text=f"覆盖 {scene_count} 个场景", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(9)).pack(anchor="w", pady=(0, 6))
        tk.Label(body, text="对话只保存在本机，可随时导出。", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(9), wraplength=220, justify="left").pack(anchor="w")
        return card

    def _build_scenes(self, parent):
        head = tk.Frame(parent, bg=config.BG)
        head.pack(fill="x", pady=(22, 10))
        tk.Label(head, text="九大场景", bg=config.BG, fg=config.TEXT, font=config.font(13, True)).pack(side="left")
        tk.Label(head, text="选一个场景，先聊清楚再行动", bg=config.BG, fg=config.MUTED,
                 font=config.font(9)).pack(side="left", padx=10, pady=(4, 0))

        grid = tk.Frame(parent, bg=config.BG)
        grid.pack(fill="x")
        for column in range(3):
            grid.columnconfigure(column, weight=1, uniform="scene")

        for index, scene in enumerate(SCENES):
            card = Card(grid, pad=14)
            card.configure(cursor="hand2")
            card.grid(row=index // 3, column=index % 3, sticky="nsew",
                      padx=(0 if index % 3 == 0 else 8, 0 if index % 3 == 2 else 8),
                      pady=(0, 8))

            body = card.body
            top = tk.Frame(body, bg=config.CARD_BG)
            top.pack(fill="x")
            tk.Label(top, text=scene["badge"], bg=config.PRIMARY_SOFT, fg=config.PRIMARY,
                     font=config.font(11, True), width=2, pady=4).pack(side="left")
            tk.Label(top, text=scene["name"], bg=config.CARD_BG, fg=config.TEXT,
                     font=config.font(11, True)).pack(side="left", padx=8)
            tk.Label(body, text=scene["desc"], bg=config.CARD_BG, fg=config.MUTED,
                     font=config.font(9), wraplength=250, justify="left").pack(anchor="w", pady=(6, 0))

            _bind_click(card, lambda sid=scene["id"]: self.app.open_chat(sid))

    def _build_recent(self, parent):
        head = tk.Frame(parent, bg=config.BG)
        head.pack(fill="x", pady=(18, 10))
        tk.Label(head, text="最近对话", bg=config.BG, fg=config.TEXT, font=config.font(13, True)).pack(side="left")

        rows = self._recent_rows()
        if not rows:
            hint = tk.Frame(parent, bg=config.CARD_BG, highlightthickness=1, highlightbackground=config.LINE)
            hint.pack(fill="x")
            tk.Label(hint, text="还没有对话记录，从上面的任意场景开始吧。",
                     bg=config.CARD_BG, fg=config.MUTED, font=config.font(10)).pack(padx=16, pady=16)
            return

        for row_data in rows:
            card = Card(parent, pad=12)
            card.configure(cursor="hand2")
            card.pack(fill="x", pady=(0, 8))
            body = card.body

            tk.Label(body, text=row_data["badge"], bg=config.PRIMARY_SOFT, fg=config.PRIMARY,
                     font=config.font(10, True), width=2, pady=3).pack(side="left")
            text_box = tk.Frame(body, bg=config.CARD_BG)
            text_box.pack(side="left", fill="x", expand=True, padx=10)
            tk.Label(text_box, text=row_data["name"], bg=config.CARD_BG, fg=config.TEXT,
                     font=config.font(10, True), anchor="w").pack(anchor="w")
            tk.Label(text_box, text=row_data["preview"], bg=config.CARD_BG, fg=config.MUTED,
                     font=config.font(9), anchor="w").pack(anchor="w", pady=(2, 0))
            tk.Label(body, text=row_data["time"], bg=config.CARD_BG, fg=config.MUTED,
                     font=config.font(9)).pack(side="right")

            _bind_click(card, lambda sid=row_data["scene_id"]: self.app.open_chat(sid))

    def _recent_rows(self):
        rows = []
        for scene_id, messages in self.app.data.sessions.items():
            if not messages:
                continue
            last = messages[-1]
            scene = get_scene(scene_id)
            if last.role == "user":
                preview = last.text
            else:
                preview = last.empathy or last.script or "（正在整理）"
            preview = preview.replace("\n", " ")
            if len(preview) > 28:
                preview = preview[:28] + "…"
            rows.append({
                "scene_id": scene_id,
                "badge": scene["badge"],
                "name": scene["name"],
                "preview": preview,
                "time": _format_time(last.time),
                "ts": last.time,
            })
        rows.sort(key=lambda item: item["ts"], reverse=True)
        return rows[:5]

    # ---------- 交互 ----------
    def _toggle_task(self):
        daily_action.toggle(self.app.data.task)
        self.app.save()
        self.refresh()
