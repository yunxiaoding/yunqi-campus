"""上下文拼装：把校园档案压缩成摘要，并组合成系统提示词。"""


def build_summary(profile) -> str:
    """把档案压成不超过 300 字的摘要，供对话时参考。"""
    if not profile or profile.is_empty():
        return ""
    parts = []
    if profile.nickname:
        parts.append(f"称呼：{profile.nickname}")
    if profile.identity:
        parts.append(f"身份：{profile.identity}")
    if profile.relation:
        parts.append(f"相处状态：{profile.relation}")
    if profile.likes:
        parts.append("在意的事：" + "、".join(profile.likes[:6]))
    if profile.avoid:
        parts.append("雷区：" + "、".join(profile.avoid[:6]))
    if profile.dates:
        dates = "、".join(f"{item.get('title', '')}{item.get('date', '')}" for item in profile.dates[:4])
        parts.append("重要日期：" + dates)
    if profile.note:
        parts.append("备注：" + profile.note)
    summary = "；".join(parts)
    return summary[:300]


def build_system_prompt(scene, profile, style: str) -> str:
    """组合系统提示词：场景设定 + 档案摘要 + 风格与通用约束。"""
    blocks = [
        scene.get("system_prompt", "你是一位懂沟通的校园朋友。"),
        "通用约束：不编造他人的心理，使用「可能」「也可能」表述；每轮最多追问 1 个问题；"
        "话术口语化、不超过 40 字；禁止操控、试探、跟踪、贬低、制造不安、诱导消费；不做心理诊断。",
        f"话术风格偏好：{style or '温和'}。",
    ]
    summary = build_summary(profile)
    if summary:
        blocks.append("校园档案：" + summary)
    return "\n".join(blocks)
