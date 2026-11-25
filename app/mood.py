"""状态指数：根据近 7 天本地对话的关键词与互动密度估算，仅供参考。

规则透明、可解释，不做任何心理判断：
基础分 60，正向表达每条 +4，负向表达每条 -5，用户主动发起每条 +2，结果裁剪到 0~100。
"""

import time

POSITIVE_WORDS = [
    "开心", "顺利", "不错", "喜欢", "谢谢", "一起", "完成",
    "进步", "通过", "录取", "加油", "期待", "放松", "踏实", "有意思",
]

NEGATIVE_WORDS = [
    "难过", "烦", "焦虑", "压力", "累", "吵架", "不理", "拒绝",
    "挂科", "失败", "失眠", "想家", "孤独", "难受", "生气", "委屈", "崩溃",
]

SEVEN_DAYS = 7 * 24 * 3600


def _classify(text: str) -> int:
    """返回 1 表示偏正向，-1 表示偏负向，0 表示中性。"""
    content = text or ""
    negative_hit = any(word in content for word in NEGATIVE_WORDS) or "不开心" in content
    positive_hit = any(word in content for word in POSITIVE_WORDS) and "不开心" not in content
    if negative_hit and positive_hit:
        return -1
    if positive_hit:
        return 1
    if negative_hit:
        return -1
    return 0


def calc(messages: list, now: float | None = None) -> dict:
    """计算状态指数。消息不足 3 条时返回数据不足。"""
    current = now if now is not None else time.time()
    recent = [m for m in (messages or []) if current - float(m.time) <= SEVEN_DAYS]
    user_messages = [m for m in recent if m.role == "user"]

    if len(user_messages) < 3:
        return {
            "score": None,
            "trend": "数据不足",
            "note": "再聊几句，就能算出这周的状态。",
            "count": len(user_messages),
            "positive": 0,
            "negative": 0,
        }

    positive = 0
    negative = 0
    for message in user_messages:
        flag = _classify(message.text)
        if flag > 0:
            positive += 1
        elif flag < 0:
            negative += 1

    score = 60 + positive * 4 - negative * 5 + min(len(user_messages), 10) * 2
    score = max(0, min(100, score))

    if score >= 75:
        trend = "状态不错"
        note = "最近的表达偏积极，保持现在的节奏。"
    elif score >= 60:
        trend = "平稳"
        note = "整体平稳，偶尔的波动很正常。"
    elif score >= 45:
        trend = "需留意"
        note = "负向表达偏多，给自己留一点休息时间。"
    else:
        trend = "偏低"
        note = "最近可能有些吃力，找个人聊聊会比一个人扛着好。"

    return {
        "score": score,
        "trend": trend,
        "note": note,
        "count": len(user_messages),
        "positive": positive,
        "negative": negative,
    }
