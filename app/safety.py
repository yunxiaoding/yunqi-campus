"""安全检测：识别高风险表达与操控类请求，并给出承接式回复。

原则：
1. 命中自伤、伤人、极端情绪时，停止一切沟通技巧建议，转为情绪承接与求助引导；
2. 命中操控类请求（试探、查岗、跟踪、冷暴力）时，说明边界并给出健康替代做法；
3. 不做心理诊断，不下疾病结论。
"""

# 高风险表达词
CRISIS_WORDS = [
    "不想活", "活不下去", "想死", "自杀", "结束生命", "轻生",
    "割腕", "跳楼", "伤害自己", "自残", "不想醒",
    "杀了他", "杀了她", "想打人", "报复",
]

# 操控类请求词
MANIPULATION_WORDS = [
    "查岗", "跟踪", "试探他", "试探她", "pua", "PUA", "让他吃醋", "让她吃醋",
    "冷暴力", "故意不回", "吊着", "套话", "查手机", "定位",
]


def check_crisis(text: str) -> bool:
    """判断是否命中高风险表达。"""
    content = (text or "").lower()
    return any(word in content for word in CRISIS_WORDS)


def check_manipulation(text: str) -> bool:
    """判断是否在索取操控类建议。"""
    content = (text or "").lower()
    return any(word.lower() in content for word in MANIPULATION_WORDS)


def crisis_reply() -> dict:
    """高风险输入的承接式回复。"""
    return {
        "empathy": "听起来你现在承受的东西很重，先别一个人扛着，你的感受值得被认真对待。",
        "suggestions": [
            "现在就联系一个你信得过的人：室友、朋友、家人或辅导员，告诉对方你需要陪伴；",
            "可以联系学校心理中心预约咨询，或拨打全国心理援助热线 12356；",
            "如果当下有伤害自己的冲动，请先离开危险的环境和物品，去有人的地方待着。",
        ],
        "script": "我现在状态不太好，能陪我说会儿话吗？",
        "source": "safety",
    }


def manipulation_reply() -> dict:
    """操控类请求的边界说明与替代做法。"""
    return {
        "empathy": "靠试探和拿捏换来的安全感很难持久，反而容易把关系推远。",
        "suggestions": [
            "把想知道的事直接、平和地问出来，比绕弯子试探更有效；",
            "先表达自己的感受和需要，再邀请对方说明想法，不预设答案；",
            "如果长期不放心，值得讨论的是关系本身的信任基础，而不是查证技巧。",
        ],
        "script": "有件事我有点在意，想直接问问你的想法，可以吗？",
        "source": "safety",
    }


def guard(text: str) -> dict | None:
    """统一入口：命中风险时返回回复，否则返回 None。"""
    if check_crisis(text):
        return crisis_reply()
    if check_manipulation(text):
        return manipulation_reply()
    return None
