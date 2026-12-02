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
    custom_text: str = ""     # 用户自定义的今日小行动文案（可选）

    def to_dict(self) -> dict:
        return {
            "task_date": self.task_date,
            "task_id": self.task_id,
            "done": self.done,
            "streak": self.streak,
            "last_done": self.last_done,
            "custom_text": self.custom_text,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "TaskState":
        return cls(
            task_date=str(raw.get("task_date", "")),
            task_id=str(raw.get("task_id", "")),
            done=bool(raw.get("done", False)),
            streak=int(raw.get("streak", 0)),
            last_done=str(raw.get("last_done", "")),
            custom_text=str(raw.get("custom_text", "")),
        )


# ==================== 校园食堂 ====================

@dataclass
class CanteenReview:
    """一条食堂评价（整星评分 + 文字 + 图片 + 时间 + 来源 + 唯一评论ID）。"""

    rating: int = 0        # 1~5 星
    text: str = ""
    images: list = field(default_factory=list)   # [str] 相对访问路径，如 "/images/canteen/xxx.jpg"
    time: float = field(default_factory=time.time)
    rid: str = ""          # 评论唯一标识（时间戳+随机数），历史数据缺 → 运行时兜底
    source: str = "user"   # "user" 用户提交 / "system" 预置评论

    def to_dict(self) -> dict:
        return {
            "rating": self.rating, "text": self.text,
            "images": list(self.images), "time": self.time,
            "rid": self.rid,
            "source": self.source or "system",
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "CanteenReview":
        # 兼容历史数据：无 source → 默认 system（不可删）
        source_raw = raw.get("source")
        source = source_raw if source_raw in ("user", "system") else "system"
        # 兼容历史数据：无 rid → 运行时用 time + 随机生成唯一 ID
        rid_val = str(raw.get("rid") or "").strip()
        if not rid_val:
            import random as _rnd
            rid_val = f"r_{int(float(raw.get('time', 0)) * 1000)}_{_rnd.randint(100, 999)}"
        return cls(
            rating=int(raw.get("rating", 0)),
            text=str(raw.get("text", "")),
            images=[str(x) for x in (raw.get("images", []) or [])],
            time=float(raw.get("time", time.time())),
            rid=rid_val,
            source=source,
        )


@dataclass
class Canteen:
    """一条食堂信息，可本校或周边。"""

    cid: str = ""           # 唯一 id
    kind: str = "school"    # school / nearby
    name: str = ""
    location: str = ""
    specialty: str = ""     # 主打菜品
    note: str = ""
    reviews: list = field(default_factory=list)   # [CanteenReview]

    def to_dict(self) -> dict:
        return {
            "cid": self.cid,
            "kind": self.kind,
            "name": self.name,
            "location": self.location,
            "specialty": self.specialty,
            "note": self.note,
            "reviews": [r.to_dict() for r in self.reviews],
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Canteen":
        return cls(
            cid=str(raw.get("cid", "")),
            kind=str(raw.get("kind", "school")),
            name=str(raw.get("name", "")),
            location=str(raw.get("location", "")),
            specialty=str(raw.get("specialty", "")),
            note=str(raw.get("note", "")),
            reviews=[CanteenReview.from_dict(r) for r in (raw.get("reviews", []) or [])],
        )


@dataclass
class CrossFoodItem:
    """跨校美食参考条目（只读预置 + 用户可补充）。"""

    fid: str = ""
    school: str = ""
    dish: str = ""
    intro: str = ""
    user_added: bool = False   # False = 预置只读，True = 用户自加可删
    reviews: list = field(default_factory=list)   # [CanteenReview]

    def to_dict(self) -> dict:
        return {
            "fid": self.fid,
            "school": self.school,
            "dish": self.dish,
            "intro": self.intro,
            "user_added": self.user_added,
            "reviews": [r.to_dict() for r in self.reviews],
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "CrossFoodItem":
        return cls(
            fid=str(raw.get("fid", "")),
            school=str(raw.get("school", "")),
            dish=str(raw.get("dish", "")),
            intro=str(raw.get("intro", "")),
            user_added=bool(raw.get("user_added", False)),
            reviews=[CanteenReview.from_dict(r) for r in (raw.get("reviews", []) or [])],
        )


@dataclass
class CanteenHub:
    """食堂模块全部数据。"""

    canteens: list = field(default_factory=list)        # [Canteen]
    cross_foods: list = field(default_factory=list)     # [CrossFoodItem]

    def to_dict(self) -> dict:
        return {
            "canteens": [c.to_dict() for c in self.canteens],
            "cross_foods": [f.to_dict() for f in self.cross_foods],
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "CanteenHub":
        return cls(
            canteens=[Canteen.from_dict(c) for c in (raw.get("canteens", []) or [])],
            cross_foods=[CrossFoodItem.from_dict(f) for f in (raw.get("cross_foods", []) or [])],
        )


@dataclass
class AppData:
    """应用整体数据，对应本地 JSON 文件的根节点。"""

    profile: Profile = field(default_factory=Profile)
    sessions: dict = field(default_factory=dict)   # 场景 id -> [Message]
    task: TaskState = field(default_factory=TaskState)
    settings: Settings = field(default_factory=Settings)
    canteen: CanteenHub = field(default_factory=CanteenHub)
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
            "canteen": self.canteen.to_dict(),
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "AppData":
        sessions = {}
        for scene_id, messages in (raw.get("sessions") or {}).items():
            if isinstance(messages, list):
                sessions[scene_id] = [Message.from_dict(m) for m in messages]
        data = cls(
            profile=Profile.from_dict(raw.get("profile") or {}),
            sessions=sessions,
            task=TaskState.from_dict(raw.get("task") or {}),
            settings=Settings.from_dict(raw.get("settings") or {}),
            canteen=CanteenHub.from_dict(raw.get("canteen") or {}),
            created_at=float(raw.get("created_at", time.time())),
            version=str(raw.get("version", "1")),
        )
        _ensure_canteen_seed(data.canteen)
        return data


def _ensure_canteen_seed(hub: CanteenHub) -> None:
    """首次使用时，塞入 12 条预置跨校美食参考 + 每条 2-3 条示例评价。"""
    if hub.cross_foods:
        return
    presets = [
        ("p1", "清华大学", "紫荆园麻辣香锅", "自选荤素现炒，量大味足，食堂中的王者。", [
            (5, "麻辣度刚好，自选菜种类多，每次都选微辣。"),
            (4, "性价比很高，就是饭点排队有点长。"),
            (5, "来清华交流时吃了一次，念念不忘。"),
        ]),
        ("p2", "北京大学", "农园二层黄焖鸡", "汤汁浓郁，鸡肉嫩滑，米饭管够。", [
            (5, "鸡肉很嫩，土豆粉糯，汤汁拌饭绝了。"),
            (4, "味道不错，价格也合理。"),
        ]),
        ("p3", "复旦大学", "旦苑食堂红烧肉", "本帮口味，肥而不腻，排队十分钟值得。", [
            (5, "肥瘦相间，入口即化，本帮经典。"),
            (5, "排队 15 分钟，吃到的那一刻值了。"),
            (4, "偏甜口，不喜欢的可能不习惯。"),
        ]),
        ("p4", "上海交通大学", "闵行校区三食堂烧烤", "晚餐开启，羊肉串现烤现卖。", [
            (5, "晚餐最爱的去处，羊肉串和烤鸡翅必点。"),
            (4, "现烤的香气四溢，价格比外面便宜。"),
        ]),
        ("p5", "浙江大学", "玉泉校区老食堂片儿川", "雪菜笋片肉丝，杭州经典味道。", [
            (5, "杭州味正，雪菜鲜笋肉丝都不糊弄。"),
            (4, "清淡口，适合爱吃不那么辣的同学。"),
        ]),
        ("p6", "南京大学", "仙林校区二食堂炸鸡饭", "外酥里嫩，搭配甜辣酱一绝。", [
            (5, "炸鸡外壳酥脆，里面很嫩，甜辣酱加分。"),
            (4, "分量有点大，小胃女生可能吃不完。"),
            (5, "每次必点，百吃不厌。"),
        ]),
        ("p7", "武汉大学", "珞珈山工学部热干面", "武汉早餐名片，芝麻酱香浓。", [
            (5, "麻酱香浓，面条筋道，武汉早餐标配。"),
            (4, "一定要拌匀，不然酱会沉底。"),
        ]),
        ("p8", "中山大学", "南校区陶陶居云吞面", "皮薄馅大，汤底鲜甜。", [
            (5, "云吞皮薄得能透光，虾肉弹牙。"),
            (4, "汤底很鲜，面也够筋道。"),
            (4, "分量适中，作为早饭刚好。"),
        ]),
        ("p9", "四川大学", "望江校区西区食堂冒菜", "自选冒菜，麻辣鲜香超过瘾。", [
            (5, "川味正宗，麻辣鲜香，自选菜种类多。"),
            (5, "辣度自己选，能吃辣一定要挑战特辣。"),
            (4, "高峰期人有点多。"),
        ]),
        ("p10", "西安交通大学", "兴庆校区梧桐苑肉夹馍", "腊汁肉香，馍脆汁多。", [
            (5, "腊汁肉炖得够烂，馍外脆内软。"),
            (4, "地道陕西味，一口一个满足。"),
        ]),
        ("p11", "同济大学", "四平路校区学苑食堂手抓饼", "阿姨手法娴熟，加蛋加肠管饱。", [
            (4, "早餐必选，加蛋加肠加生菜管饱。"),
            (4, "阿姨手速超快，不排队也能很快。"),
        ]),
        ("p12", "厦门大学", "芙蓉餐厅沙茶面", "厦门特色，汤头浓郁。", [
            (5, "沙茶汤头浓郁，配料丰富，厦门必吃。"),
            (5, "海蛎子新鲜，面条筋道。"),
            (4, "价格比外面的沙茶面便宜不少。"),
        ]),
    ]
    for fid, school, dish, intro, reviews in presets:
        hub.cross_foods.append(CrossFoodItem(
            fid=fid, school=school, dish=dish, intro=intro, user_added=False,
            reviews=[CanteenReview(rating=r, text=t, source="system") for r, t in reviews],
        ))
