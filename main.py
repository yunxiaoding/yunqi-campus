"""云栖——校园沟通助手（Web 版）：程序入口。

启动 HTTP 服务后，在 TRAE 内置浏览器或任意浏览器打开 http://localhost:8765

架构：
  - 前端：web/index.html + css + js（单页应用）
  - 后端：Python http.server（仅标准库）
  - 业务逻辑：直接复用 app/ 下的全部模块
  - 热更新：前端每 2 秒轮询 /api/version，代码变动后自动刷新页面

运行：
    python main.py
"""

import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

# 确保项目根目录在 sys.path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import config
from app.models import AppData
from app.service import ReplyService
from app.storage import Storage
from app import daily_action, mood
from app.scenes import SCENES


# ---------- 全局状态 ----------
_storage = Storage()
_data = _storage.load()
_service = ReplyService()
_VERSION_COUNTER = [int(time.time() * 1000)]  # 每次保存递增，前端据此热更新
_LOCK = threading.Lock()  # 串行化数据文件的读改写，避免并发写坏同一个临时文件


def _bump_version():
    _VERSION_COUNTER[0] += 1


# ---------- 通用 JSON 响应 ----------
def _json_response(handler, status: int, payload: dict):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def _read_json_body(handler) -> dict:
    length = int(handler.headers.get("Content-Length", 0))
    if length == 0:
        return {}
    raw = handler.rfile.read(length)
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}


# ---------- Handler ----------
class Handler(BaseHTTPRequestHandler):
    # 静态文件目录
    WEB_DIR = ROOT / "web"

    # 禁止访问 app/ 等敏感路径
    BLOCKED_PREFIXES = ("/app/", "/main_tk.py", "/.git", "/docs")

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {args[0]}")

    # ---------- GET ----------
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        # API 路由
        if path.startswith("/api/"):
            self._handle_api_get(path)
            return

        # 禁止访问
        for blocked in self.BLOCKED_PREFIXES:
            if path.startswith(blocked):
                _json_response(self, 403, {"error": "forbidden"})
                return

        # 静态文件
        self._serve_static(path)

    # ---------- POST ----------
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path.startswith("/api/"):
            self._handle_api_post(path)
            return

        _json_response(self, 404, {"error": "not found"})

    # ---------- 静态文件 ----------
    def _serve_static(self, url_path: str):
        # 首页
        if url_path == "/" or url_path == "/index.html":
            url_path = "/index.html"

        # 映射到 web 目录，并强制限制在 web 目录内，防止 ../ 穿越读取源码
        relative = url_path.lstrip("/")
        try:
            web_root = self.WEB_DIR.resolve()
            full_path = (web_root / relative).resolve()
        except (OSError, ValueError):
            _json_response(self, 400, {"error": "bad path"})
            return

        if not full_path.is_relative_to(web_root) or not full_path.is_file():
            _json_response(self, 404, {"error": "not found", "path": url_path})
            return

        # MIME
        ext = full_path.suffix.lower()
        mime_map = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".ico": "image/x-icon",
        }
        mime = mime_map.get(ext, "application/octet-stream")

        try:
            body = full_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            # 开发时禁用缓存
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)
        except OSError as exc:
            _json_response(self, 500, {"error": str(exc)})

    # ---------- API GET ----------
    def _handle_api_get(self, path: str):
        try:
            if path == "/api/version":
                return _json_response(self, 200, {"version": _VERSION_COUNTER[0]})

            if path == "/api/scenes":
                data = [{
                    "id": s["id"],
                    "name": s["name"],
                    "badge": s["badge"],
                    "desc": s["desc"],
                    "quick_replies": s["quick_replies"],
                } for s in SCENES]
                return _json_response(self, 200, {"scenes": data})

            if path == "/api/data":
                return self._api_get_data()

            _json_response(self, 404, {"error": "unknown endpoint"})
        except Exception as exc:
            traceback.print_exc()
            _json_response(self, 500, {"error": str(exc)})

    def _api_get_data(self):
        global _data

        all_messages = []
        for items in _data.sessions.values():
            all_messages.extend(items)

        mood_result = mood.calc(all_messages)
        with _LOCK:
            task_state = daily_action.ensure_today(_data.task)
            _storage.save(_data)

        # 统计本周对话
        week_count = 0
        scene_count = 0
        now = time.time()
        for scene_id, msgs in _data.sessions.items():
            recent = [m for m in msgs if now - m.time <= 7 * 24 * 3600 and m.role == "user"]
            if recent:
                scene_count += 1
                week_count += len(recent)

        # 今日一句
        from datetime import datetime
        tip_index = datetime.now().toordinal() % 7
        tips = [
            "好的沟通从听清对方这句话背后的感受开始。",
            "不用急着表现完美，真诚比技巧更长久。",
            "关系往前推一小步，比原地猜来猜去更有用。",
            "先照顾好自己的情绪，再回应别人。",
            "把评价换成具体描述，对方更容易接住。",
            "边界清楚，关系才轻松。",
            "日常里的小在意，是长期关系的底气。",
        ]

        # 问候语
        now_dt = datetime.now()
        hour = now_dt.hour
        if hour < 6:
            period = "夜深了"
        elif hour < 12:
            period = "早上好"
        elif hour < 18:
            period = "下午好"
        else:
            period = "晚上好"
        name = _data.profile.nickname
        greeting = f"{period}，{name}" if name else f"{period}，同学"

        # 最近对话
        recent_list = []
        for scene_id, messages in _data.sessions.items():
            if not messages:
                continue
            last = messages[-1]
            from app.scenes import get_scene
            scene = get_scene(scene_id)
            if last.role == "user":
                preview = last.text
            else:
                preview = last.empathy or last.script or "（正在整理）"
            preview = preview.replace("\n", " ")
            if len(preview) > 28:
                preview = preview[:28] + "…"
            recent_list.append({
                "scene_id": scene_id,
                "badge": scene["badge"],
                "name": scene["name"],
                "preview": preview,
                "time": _fmt_time(last.time),
                "ts": last.time,
            })
        recent_list.sort(key=lambda item: item["ts"], reverse=True)
        recent_list = recent_list[:5]

        # 今日小行动
        action = daily_action.get_action(task_state.task_id)

        payload = {
            "version": _VERSION_COUNTER[0],
            "profile": _data.profile.to_dict(),
            "settings": _data.settings.to_dict(),
            "task": _data.task.to_dict(),
            "task_action": action,
            "sessions": {
                sid: [m.to_dict() for m in msgs]
                for sid, msgs in _data.sessions.items()
            },
            "stats": {
                "week_count": week_count,
                "scene_count": scene_count,
                "mood": mood_result,
            },
            "daily_tip": tips[tip_index],
            "greeting": greeting,
            "date_text": f"{now_dt.year} 年 {now_dt.month} 月 {now_dt.day} 日 · 周{'一二三四五六日'[now_dt.weekday()]}",
            "recent": recent_list,
            "data_file": str(config.data_file()),
        }
        _json_response(self, 200, payload)

    # ---------- API POST ----------
    def _handle_api_post(self, path: str):
        try:
            body = _read_json_body(self)
            if path == "/api/generate":
                return self._api_generate(body)
            if path == "/api/save_messages":
                return self._api_save_messages(body)
            if path == "/api/save_profile":
                return self._api_save_profile(body)
            if path == "/api/save_settings":
                return self._api_save_settings(body)
            if path == "/api/task_toggle":
                return self._api_task_toggle()
            if path == "/api/clear_data":
                return self._api_clear_data()
            _json_response(self, 404, {"error": "unknown endpoint"})
        except Exception as exc:
            traceback.print_exc()
            _json_response(self, 500, {"error": str(exc)})

    def _api_generate(self, body: dict):
        global _data
        scene_id = body.get("scene_id", "fresh")
        text = (body.get("text") or "").strip()
        history = body.get("history") or []

        if not text:
            return _json_response(self, 400, {"error": "empty text"})

        # 转换 history 为 ReplyService 期望的格式
        conv_history = []
        for item in history:
            role = item.get("role", "user")
            content = item.get("text") or item.get("empathy") or item.get("script") or ""
            if content:
                conv_history.append({"role": role, "text": content})

        result = _service.generate(scene_id, text, conv_history, _data.profile, _data.settings)

        # 保存消息：追加与落盘在锁内完成，返回副本避免并发读到中间态
        from app.models import Message
        with _LOCK:
            messages = _data.sessions.setdefault(scene_id, [])
            messages.append(Message(role="user", text=text))
            messages.append(Message(
                role="assistant",
                empathy=result.get("empathy", ""),
                suggestions=list(result.get("suggestions", []) or []),
                script=result.get("script", ""),
                source=result.get("source", ""),
                ref=result.get("ref", ""),
            ))
            _storage.save(_data)
            snapshot = [m.to_dict() for m in messages]
        _bump_version()

        _json_response(self, 200, {
            "ok": True,
            "scene_id": scene_id,
            "reply": result,
            "messages": snapshot,
        })

    def _api_save_messages(self, body: dict):
        global _data
        scene_id = body.get("scene_id", "fresh")
        messages = body.get("messages") or []
        from app.models import Message
        rows = [Message.from_dict(m) for m in messages]
        with _LOCK:
            _data.sessions[scene_id] = rows
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True})

    def _api_save_profile(self, body: dict):
        global _data
        with _LOCK:
            profile = _data.profile
            profile.nickname = str(body.get("nickname") or "").strip()
            profile.identity = str(body.get("identity") or "").strip()
            profile.relation = str(body.get("relation") or "").strip()
            profile.likes = [str(x).strip() for x in (body.get("likes") or []) if str(x).strip()]
            profile.avoid = [str(x).strip() for x in (body.get("avoid") or []) if str(x).strip()]
            raw_dates = body.get("dates") or []
            profile.dates = [
                {"title": str(d.get("title", "")), "date": str(d.get("date", ""))}
                for d in raw_dates
                if isinstance(d, dict)
            ]
            profile.note = str(body.get("note") or "").strip()
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True})

    def _api_save_settings(self, body: dict):
        global _data
        with _LOCK:
            settings = _data.settings
            settings.style = str(body.get("style") or "温和")
            settings.ai_base_url = str(body.get("ai_base_url") or "").strip()
            settings.ai_key = str(body.get("ai_key") or "").strip()
            settings.ai_model = str(body.get("ai_model") or "").strip()
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True})

    def _api_task_toggle(self):
        global _data
        with _LOCK:
            daily_action.toggle(_data.task)
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True, "task": _data.task.to_dict()})

    def _api_clear_data(self):
        global _data
        with _LOCK:
            _data = AppData()
            _storage.clear()
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True})


# ---------- 工具 ----------
def _fmt_time(timestamp: float) -> str:
    from datetime import datetime
    moment = datetime.fromtimestamp(timestamp)
    today = datetime.now().date()
    if moment.date() == today:
        return moment.strftime("今天 %H:%M")
    if (today - moment.date()).days == 1:
        return moment.strftime("昨天 %H:%M")
    return moment.strftime("%m-%d")


# ---------- 启动 ----------
def main():
    port = int(os.environ.get("PORT", "8765"))
    host = os.environ.get("HOST", "127.0.0.1")

    print("=" * 50)
    print(f"云栖——校园沟通助手 (Web 版)")
    print(f"访问地址:  http://{host}:{port}")
    print(f"数据文件:  {config.data_file()}")
    print(f"前端目录:  {ROOT / 'web'}")
    print("=" * 50)

    server = ThreadingHTTPServer((host, port), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
