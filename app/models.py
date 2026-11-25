"""数据模型：联系人档案、消息、会话、任务、偏好与整体数据结构。

全部使用 dataclass 描述，并提供 to_dict / from_dict，
以便 storage 模块直接序列化为 JSON 文件。
"""

from dataclasses import dataclass, field
import time


@dataclass
class Message:
    """一条对话消息。用户消息只用 text，助手消息使用 empathy/suggestions/script。"""

    role: str = "user"                    # user 或 assistant
    text: str = ""                        # 用户原话
    empathy: str = ""                     # 共情句
    suggestions: list = field(default_factory=list)   # 建议列表
    script: str = ""                      # 可直接使用的话术
    source: str = ""                      # local / ai / safety / pending
    ref: str = ""                         # 参考提示，例如已引用校园档案
    time: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "role": self.role,
            "text": self.text,
            "empathy": self.empathy,
            "suggestions": list(self.suggestions),
            "script": self.script,
            "source": self.source,
            "ref": self.ref,
            "time": self.time,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Message":
        return cls(
            role=str(raw.get("role", "user")),
            text=str(raw.get("text", "")),
            empathy=str(raw.get("empathy", "")),
            suggestions=list(raw.get("suggestions", []) or []),
            script=str(raw.get("script", "")),
            source=str(raw.get("source", "")),
            ref=str(raw.get("ref", "")),
            time=float(raw.get("time", time.time())),
        )


@dataclass
class Profile:
    """校园联系人档案：描述一位你在意或需要打交道的同学、室友、老师。"""

    nickname: str = ""
    identity: str = ""              # 室友 / 同班同学 / 任课老师 / 学长学姐 / 社团伙伴 / 实习 HR
    relation: str = ""              # 当前相处状态
    likes: list = field(default_factory=list)    # 在意的事 / 话题
    avoid: list = field(default_factory=list)    # 雷区
    dates: list = field(default_factory=list)    # [{"title": "生日", "date": "03-12"}]
    note: str = ""

    def is_empty(self) -> bool:
        return not any([
            self.nickname, self.identity, self.relation,
            self.likes, self.avoid, self.dates, self.note,
        ])

    def to_dict(self) -> dict:
        return {
            "nickname": self.nickname,
            "identity": self.identity,
            "relation": self.relation,
            "likes": list(self.likes),
            "avoid": list(self.avoid),
            "dates": [dict(item) for item in self.dates],
            "note": self.note,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Profile":
        return cls(
            nickname=str(raw.get("nickname", "")),
            identity=str(raw.get("identity", "")),
            relation=str(raw.get("relation", "")),
            likes=list(raw.get("likes", []) or []),
            avoid=list(raw.get("avoid", []) or []),
            dates=[dict(item) for item in (raw.get("dates", []) or []) if isinstance(item, dict)],
            note=str(raw.get("note", "")),
        )


@dataclass
class Settings:
    """用户偏好与可选的 AI 接入配置。"""

    style: str = "温和"                 # 话术风格
    ai_base_url: str = ""               # 例如 https://api.example.com/v1/chat/completions
    ai_key: str = ""
    ai_model: str = ""

    def to_dict(self) -> dict:
        return {
            "style": self.style,
            "ai_base_url": self.ai_base_url,
            "ai_key": self.ai_key,
            "ai_model": self.ai_model,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Settings":
        return cls(
            style=str(raw.get("style", "温和")),
            ai_base_url=str(raw.get("ai_base_url", "")),
            ai_key=str(raw.get("ai_key", "")),
            ai_model=str(raw.get("ai_model", "")),
        )


@dataclass
class TaskState:
    """今日小行动的完成情况与连续打卡天数。"""

    task_date: str = ""       # 任务所属日期 YYYY-MM-DD
    task_id: str = ""
    done: bool = False
    streak: int = 0
    last_done: str = ""       # 最近一次完成打卡的日期

    def to_dict(self) -> dict:
        return {
            "task_date": self.task_date,
            "task_id": self.task_id,
            "done": self.done,
            "streak": self.streak,
            "last_done": self.last_done,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "TaskState":
        return cls(
            task_date=str(raw.get("task_date", "")),
            task_id=str(raw.get("task_id", "")),
            done=bool(raw.get("done", False)),
            streak=int(raw.get("streak", 0)),
            last_done=str(raw.get("last_done", "")),
        )


@dataclass
class AppData:
    """应用整体数据，对应本地 JSON 文件的根节点。"""

    profile: Profile = field(default_factory=Profile)
    sessions: dict = field(default_factory=dict)   # 场景 id -> [Message]
    task: TaskState = field(default_factory=TaskState)
    settings: Settings = field(default_factory=Settings)
    created_at: float = field(default_factory=time.time)
    version: str = "1"

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "created_at": self.created_at,
            "profile": self.profile.to_dict(),
            "sessions": {
                scene_id: [msg.to_dict() for msg in messages]
                for scene_id, messages in self.sessions.items()
            },
            "task": self.task.to_dict(),
            "settings": self.settings.to_dict(),
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "AppData":
        sessions = {}
        for scene_id, messages in (raw.get("sessions") or {}).items():
            if isinstance(messages, list):
                sessions[scene_id] = [Message.from_dict(m) for m in messages]
        return cls(
            profile=Profile.from_dict(raw.get("profile") or {}),
            sessions=sessions,
            task=TaskState.from_dict(raw.get("task") or {}),
            settings=Settings.from_dict(raw.get("settings") or {}),
            created_at=float(raw.get("created_at", time.time())),
            version=str(raw.get("version", "1")),
        )
