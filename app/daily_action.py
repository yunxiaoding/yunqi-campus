"""今日小行动：每天一张低门槛的校园小任务，支持打卡与连续天数统计。"""

from datetime import date, timedelta

ACTIONS = [
    {"id": "greet", "text": "主动和一位同学打招呼，叫出对方的名字", "hint": "被记住名字，是最快拉近距离的方式。"},
    {"id": "water", "text": "给室友带一杯水，或顺手取一个快递", "hint": "小事先做，关系才有的谈。"},
    {"id": "early", "text": "提前十分钟出门，不赶时间", "hint": "把早晨的慌乱换成从容。"},
    {"id": "desk", "text": "整理一次书桌，只留今天要用的东西", "hint": "环境清爽，注意力才回得来。"},
    {"id": "family", "text": "给家里发一条近况消息", "hint": "不用长，一句就够了。"},
    {"id": "ask", "text": "课后向老师或助教问一个具体问题", "hint": "具体的问题更容易得到回应。"},
    {"id": "three", "text": "写下今天完成的三件小事", "hint": "把「什么都没做」换成看得见的进度。"},
    {"id": "walk", "text": "走路时不看手机十分钟", "hint": "给大脑留一点空白。"},
    {"id": "refuse", "text": "拒绝一件你不想做的事，并说明原因", "hint": "边界清楚，关系才长久。"},
    {"id": "friend", "text": "给久没联系的朋友发一句问候", "hint": "不必等有事才联系。"},
    {"id": "plan", "text": "睡前写下明天最重要的三件事", "hint": "只写三件，写得出来才做得到。"},
    {"id": "newplace", "text": "去一次没去过的食堂窗口或自习室", "hint": "换条路走，校园会变大一点。"},
]

ACTION_MAP = {item["id"]: item for item in ACTIONS}


def get_action(action_id: str) -> dict:
    """按 id 取任务，找不到返回第一条。"""
    return ACTION_MAP.get(action_id, ACTIONS[0])


def _today_str() -> str:
    return date.today().isoformat()


def ensure_today(state, today: str | None = None):
    """确保 state 里是今天的任务，跨天时自动轮换并重置完成状态。"""
    current = today or _today_str()
    if state.task_date != current:
        ordinal = date.fromisoformat(current).toordinal()
        state.task_date = current
        state.task_id = ACTIONS[ordinal % len(ACTIONS)]["id"]
        state.done = False
    return state


def toggle(state, today: str | None = None):
    """切换今日打卡，并维护连续天数。"""
    current = today or _today_str()
    ensure_today(state, current)

    if not state.done:
        state.done = True
        yesterday = (date.fromisoformat(current) - timedelta(days=1)).isoformat()
        state.streak = state.streak + 1 if state.last_done == yesterday else 1
        state.last_done = current
    else:
        state.done = False
        state.streak = max(0, state.streak - 1)
        if state.streak == 0:
            state.last_done = ""
    return state
