"""校园档案页：记录一位联系人，供对话时参考。

档案只保存在本机，可随时修改、删除标签、导出或清空。
"""

import tkinter as tk

from ... import config
from ..widgets import Card, ChoiceChips, FlatButton, ScrollFrame

IDENTITIES = ["室友", "同班同学", "任课老师", "学长学姐", "社团伙伴", "实习 HR", "其他"]


class ArchivePage(tk.Frame):
    """档案编辑页。"""

    def __init__(self, master, app):
        super().__init__(master, bg=config.BG)
        self.app = app

        self.nickname_var = tk.StringVar()
        self.identity_var = tk.StringVar()
        self.relation_var = tk.StringVar()
        self.like_entry_var = tk.StringVar()
        self.avoid_entry_var = tk.StringVar()
        self.date_title_var = tk.StringVar()
        self.date_value_var = tk.StringVar()

        self.likes = []
        self.avoid = []
        self.dates = []

        self.scroll = ScrollFrame(self, bg=config.BG)
        self.scroll.pack(fill="both", expand=True)

    # ---------- 数据同步 ----------
    def _load_profile(self):
        profile = self.app.data.profile
        self.nickname_var.set(profile.nickname)
        self.identity_var.set(profile.identity)
        self.relation_var.set(profile.relation)
        self.likes = list(profile.likes)
        self.avoid = list(profile.avoid)
        self.dates = [dict(item) for item in profile.dates]

    def refresh(self):
        self._load_profile()
        self.scroll.canvas.yview_moveto(0)

        body = self.scroll.body
        for child in body.winfo_children():
            child.destroy()

        wrapper = tk.Frame(body, bg=config.BG)
        wrapper.pack(fill="both", expand=True, padx=config.PAGE_PAD, pady=config.PAGE_PAD)

        tk.Label(wrapper, text="校园档案", bg=config.BG, fg=config.TEXT,
                 font=config.font(20, True)).pack(anchor="w")
        tk.Label(wrapper, text="记下一位你在意或需要打交道的联系人，对话时会自动参考这些信息。",
                 bg=config.BG, fg=config.MUTED, font=config.font(9)).pack(anchor="w", pady=(4, 16))

        self._build_basic(wrapper)
        self._build_tags(wrapper)
        self._build_dates(wrapper)
        self._build_note(wrapper)
        self._build_actions(wrapper)

    # ---------- 区块 ----------
    def _build_basic(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        tk.Label(body, text="基本认识", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w", pady=(0, 10))

        row = tk.Frame(body, bg=config.CARD_BG)
        row.pack(fill="x")
        left = tk.Frame(row, bg=config.CARD_BG)
        left.pack(side="left", fill="x", expand=True, padx=(0, 8))
        right = tk.Frame(row, bg=config.CARD_BG)
        right.pack(side="left", fill="x", expand=True, padx=(8, 0))

        self._entry_field(left, "称呼 / 昵称", self.nickname_var, "例如：小林、张老师")
        self._entry_field(right, "当前相处状态", self.relation_var, "例如：刚开始认识、同组做项目")

        tk.Label(body, text="身份", bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w", pady=(2, 6))
        ChoiceChips(body, IDENTITIES, self.identity_var, columns=4).pack(fill="x")

    def _build_tags(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        tk.Label(body, text="在意的事与雷区", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w", pady=(0, 8))

        tk.Label(body, text="在意的事 / 喜欢的话题", bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w")
        self.like_tags = tk.Frame(body, bg=config.CARD_BG)
        self.like_tags.pack(fill="x", pady=(4, 4))
        self._entry_with_add(body, self.like_entry_var, "例如：摄影、考研", self._add_like)

        tk.Label(body, text="雷区 / 不要碰的话题", bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w", pady=(10, 0))
        self.avoid_tags = tk.Frame(body, bg=config.CARD_BG)
        self.avoid_tags.pack(fill="x", pady=(4, 4))
        self._entry_with_add(body, self.avoid_entry_var, "例如：不要提身高、不喜欢被催", self._add_avoid)

        self._render_tag_rows()

    def _build_dates(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        tk.Label(body, text="重要日期", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w", pady=(0, 8))
        self.date_rows = tk.Frame(body, bg=config.CARD_BG)
        self.date_rows.pack(fill="x")

        add_row = tk.Frame(body, bg=config.CARD_BG)
        add_row.pack(fill="x", pady=(6, 0))

        name_box = tk.Frame(add_row, bg=config.CARD_BG)
        name_box.pack(side="left")
        tk.Label(name_box, text="名称", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(8)).pack(anchor="w")
        tk.Entry(name_box, textvariable=self.date_title_var, font=config.font(10), bg="#F7F6FC",
                 relief="flat", bd=0, highlightthickness=1, highlightbackground=config.LINE,
                 highlightcolor=config.PRIMARY, insertbackground=config.TEXT,
                 width=16).pack(ipady=6)

        date_box = tk.Frame(add_row, bg=config.CARD_BG)
        date_box.pack(side="left", padx=8)
        tk.Label(date_box, text="日期", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(8)).pack(anchor="w")
        tk.Entry(date_box, textvariable=self.date_value_var, font=config.font(10), bg="#F7F6FC",
                 relief="flat", bd=0, highlightthickness=1, highlightbackground=config.LINE,
                 highlightcolor=config.PRIMARY, insertbackground=config.TEXT,
                 width=12).pack(ipady=6)

        FlatButton(add_row, "添加", command=self._add_date, bg=config.PRIMARY_SOFT,
                   fg=config.PRIMARY_DARK, hover="#E7E2FF", font_=config.font(9),
                   padx=12, pady=5).pack(side="left", pady=(14, 0))
        tk.Label(add_row, text="格式：生日 / 03-12", bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(8)).pack(side="left", padx=8, pady=(14, 0))

        self._render_date_rows()

    def _build_note(self, parent):
        card = Card(parent, pad=18)
        card.pack(fill="x", pady=(0, 12))
        body = card.body

        tk.Label(body, text="备注", bg=config.CARD_BG, fg=config.TEXT,
                 font=config.font(12, True)).pack(anchor="w", pady=(0, 8))
        self.note_text = tk.Text(body, height=3, font=config.font(10), bg="#F7F6FC",
                                 fg=config.TEXT, relief="flat", bd=0, highlightthickness=1,
                                 highlightbackground=config.LINE, highlightcolor=config.PRIMARY,
                                 wrap="word", padx=10, pady=8, insertbackground=config.TEXT)
        self.note_text.pack(fill="x")
        self.note_text.insert("1.0", self.app.data.profile.note)

    def _build_actions(self, parent):
        row = tk.Frame(parent, bg=config.BG)
        row.pack(fill="x", pady=(0, 24))
        tk.Label(row, text="档案只保存在本机，可随时修改。", bg=config.BG, fg=config.MUTED,
                 font=config.font(9)).pack(side="left")
        FlatButton(row, "保存档案", command=self._save, bg=config.PRIMARY, fg="#FFFFFF",
                   hover=config.PRIMARY_DARK, font_=config.font(10, True),
                   padx=22, pady=9).pack(side="right")

    # ---------- 小部件 ----------
    def _entry_field(self, parent, label: str, variable, hint: str):
        tk.Label(parent, text=label, bg=config.CARD_BG, fg=config.TEXT_SUB,
                 font=config.font(9)).pack(anchor="w")
        tk.Entry(parent, textvariable=variable, font=config.font(10), bg="#F7F6FC",
                 fg=config.TEXT, relief="flat", bd=0, highlightthickness=1,
                 highlightbackground=config.LINE, highlightcolor=config.PRIMARY,
                 insertbackground=config.TEXT).pack(fill="x", ipady=7, pady=(4, 2))
        tk.Label(parent, text=hint, bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(8)).pack(anchor="w", pady=(0, 10))

    def _entry_with_add(self, parent, variable, hint: str, command):
        row = tk.Frame(parent, bg=config.CARD_BG)
        row.pack(fill="x")
        tk.Entry(row, textvariable=variable, font=config.font(10), bg="#F7F6FC",
                 fg=config.TEXT, relief="flat", bd=0, highlightthickness=1,
                 highlightbackground=config.LINE, highlightcolor=config.PRIMARY,
                 insertbackground=config.TEXT).pack(side="left", fill="x", expand=True, ipady=6)
        FlatButton(row, "添加", command=command, bg=config.PRIMARY_SOFT,
                   fg=config.PRIMARY_DARK, hover="#E7E2FF", font_=config.font(9),
                   padx=12, pady=5).pack(side="left", padx=(8, 0))
        tk.Label(row, text=hint, bg=config.CARD_BG, fg=config.MUTED,
                 font=config.font(8)).pack(side="left", padx=8)

    def _render_tag_rows(self):
        for container, items, remove in (
            (self.like_tags, self.likes, self._remove_like),
            (self.avoid_tags, self.avoid, self._remove_avoid),
        ):
            for child in container.winfo_children():
                child.destroy()
            if not items:
                tk.Label(container, text="还没有添加", bg=config.CARD_BG, fg=config.MUTED,
                         font=config.font(8)).pack(anchor="w")
                continue
            for index, item in enumerate(items):
                chip = tk.Frame(container, bg=config.PRIMARY_SOFT)
                chip.pack(side="left", padx=(0, 6), pady=2)
                tk.Label(chip, text=item, bg=config.PRIMARY_SOFT, fg=config.PRIMARY_DARK,
                         font=config.font(9)).pack(side="left", padx=(8, 4), pady=4)
                closer = tk.Label(chip, text="×", bg=config.PRIMARY_SOFT, fg=config.PRIMARY_DARK,
                                  font=config.font(10, True), cursor="hand2")
                closer.pack(side="left", padx=(0, 6))
                closer.bind("<Button-1>", lambda _event, i=index, fn=remove: fn(i))

    def _render_date_rows(self):
        for child in self.date_rows.winfo_children():
            child.destroy()
        if not self.dates:
            tk.Label(self.date_rows, text="还没有添加重要日期", bg=config.CARD_BG,
                     fg=config.MUTED, font=config.font(8)).pack(anchor="w", pady=2)
            return
        for index, item in enumerate(self.dates):
            row = tk.Frame(self.date_rows, bg=config.CARD_BG)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=item.get("title", ""), bg=config.CARD_BG, fg=config.TEXT,
                     font=config.font(9)).pack(side="left")
            tk.Label(row, text=item.get("date", ""), bg=config.CARD_BG, fg=config.MUTED,
                     font=config.font(9)).pack(side="left", padx=10)
            closer = tk.Label(row, text="删除", bg=config.CARD_BG, fg=config.DANGER,
                              font=config.font(8), cursor="hand2")
            closer.pack(side="right")
            closer.bind("<Button-1>", lambda _event, i=index: self._remove_date(i))

    # ---------- 事件 ----------
    def _add_like(self):
        value = self.like_entry_var.get().strip()
        if value and value not in self.likes:
            self.likes.append(value)
            self.like_entry_var.set("")
            self._render_tag_rows()

    def _add_avoid(self):
        value = self.avoid_entry_var.get().strip()
        if value and value not in self.avoid:
            self.avoid.append(value)
            self.avoid_entry_var.set("")
            self._render_tag_rows()

    def _remove_like(self, index: int):
        if 0 <= index < len(self.likes):
            self.likes.pop(index)
            self._render_tag_rows()

    def _remove_avoid(self, index: int):
        if 0 <= index < len(self.avoid):
            self.avoid.pop(index)
            self._render_tag_rows()

    def _add_date(self):
        title = self.date_title_var.get().strip()
        value = self.date_value_var.get().strip()
        if not title or not value:
            self.app.toast("日期名称和日期都要填")
            return
        self.dates.append({"title": title, "date": value})
        self.date_title_var.set("")
        self.date_value_var.set("")
        self._render_date_rows()

    def _remove_date(self, index: int):
        if 0 <= index < len(self.dates):
            self.dates.pop(index)
            self._render_date_rows()

    def _save(self):
        profile = self.app.data.profile
        profile.nickname = self.nickname_var.get().strip()
        profile.identity = self.identity_var.get().strip()
        profile.relation = self.relation_var.get().strip()
        profile.likes = list(self.likes)
        profile.avoid = list(self.avoid)
        profile.dates = [dict(item) for item in self.dates]
        profile.note = self.note_text.get("1.0", "end").strip()
        self.app.save()
        self.app.toast("校园档案已保存")
