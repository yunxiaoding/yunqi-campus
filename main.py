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

import base64
import json
import os
import re
import sys
import threading
import random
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
from app.models import AppData, Canteen, CanteenReview, CrossFoodItem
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

# 图片存储目录
IMAGE_DIR = ROOT / "data" / "canteen_images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)

# 违禁词库 —— 覆盖辱骂低俗、敏感违规、违法违规三类基础词汇
BANNED_WORDS = [
    # 辱骂低俗
    "傻逼", "操", "操你", "操我", "去死", "废物", "垃圾人", "畜生", "贱人",
    "狗东西", "滚蛋", "白痴", "蠢货", "混账", "王八蛋", "混账东西", "low逼",
    "菜鸡", "弱智", "他妈", "他妈的", "他娘的", "你妈", "你他妈", "傻b", "sb",
    "shit", "fuck", "asshole", "bitch",
    # 敏感违规
    "台独", "港独", "藏独", "疆独",
    # 违法违规
    "赌博", "博彩", "六合彩", "彩票代理", "毒品", "吸毒", "贩毒", "约炮",
    "一夜情", "卖淫", "嫖娼",
]

# 图片格式校验常量
ALLOWED_IMAGE_EXTS = {"jpg", "jpeg", "png", "webp"}
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}
IMAGE_MAX_BYTES = 2 * 1024 * 1024   # 单张 2MB 上限
MAGIC_MAP = {
    b"\xff\xd8\xff": "jpg",
    b"\x89PNG\r\n\x1a\n": "png",
}


def _bump_version():
    _VERSION_COUNTER[0] += 1


# ---------- 违禁词校验 ----------
def _strip_noise(text: str) -> str:
    """移除空格、标点、特殊符号，让纯文本做匹配。"""
    if not text:
        return ""
    return re.sub(r"[\s\W_]+", "", text)


def _contains_banned(text: str) -> str | None:
    """命中违禁词返回原词，否则返回 None。忽略大小写、空格、标点。"""
    if not text:
        return None
    lowered = text.lower()
    noise_less = _strip_noise(lowered)
    for word in BANNED_WORDS:
        w = word.lower()
        if w in lowered or w in noise_less:
            return word
    return None


# ---------- 图片校验与保存 ----------
def _detect_magic(data: bytes) -> str | None:
    """根据 magic bytes 判断格式，返回 'jpg'/'png'/'webp' 或 None。"""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"RIFF") and b"WEBP" in data[:30]:
        return "webp"
    return None


def _save_one_image(b64_data: str, ext_hint: str | None = None) -> str:
    """校验并保存一张图片，返回相对访问路径 "/images/canteen/<uuid>.<ext>"。

    校验顺序：大小 → magic bytes → 扩展名一致性。
    任意一步失败直接抛出 ValueError，让调用方返回错误信息。
    """
    # 先尝试从 data URI 里切出 base64 本体
    raw = b64_data.strip()
    mime_hint = None
    if raw.startswith("data:"):
        # data:image/jpeg;base64,<payload>
        comma = raw.find(",")
        if comma != -1:
            head = raw[:comma]
            raw = raw[comma + 1:]
            m = re.match(r"^data:(image/\w+);base64$", head)
            if m:
                mime_hint = m.group(1)

    try:
        payload = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise ValueError(f"图片数据解析失败：{exc}")

    if len(payload) > IMAGE_MAX_BYTES:
        raise ValueError("单张图片大小不能超过 2MB，请压缩后上传")

    magic_ext = _detect_magic(payload)
    if not magic_ext:
        raise ValueError("仅支持上传 JPG/PNG/WebP 格式的图片")

    # 扩展名一致性（如果前端传了提示）
    if ext_hint and ext_hint.lower() != magic_ext and not (ext_hint.lower() == "jpeg" and magic_ext == "jpg"):
        # 不一致但 magic bytes 可靠，以 magic 为准，仅在日志里提一下
        pass
    if mime_hint:
        ext_from_mime = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}.get(mime_hint)
        if ext_from_mime and ext_from_mime != magic_ext:
            # 继续信任 magic
            pass

    # 生成唯一文件名
    import uuid
    fname = f"{uuid.uuid4().hex}.{magic_ext}"
    fpath = IMAGE_DIR / fname
    fpath.write_bytes(payload)
    return f"/images/canteen/{fname}"


def _process_images(raw_list: list) -> list:
    """校验并保存一组图片。任意一张失败全部中止、不生成文件。

    raw_list 中每项可以是：
      - data URI 字符串："data:image/jpeg;base64,...."
      - 纯 base64 字符串
      - {"data": "...", "name": "xxx.jpg"} dict 形式（兼容未来扩展）
    """
    saved: list[str] = []
    # 先全部 decode+validate 一遍，确保没有垃圾写入
    decoded_buffer: list[tuple[bytes, str]] = []
    for item in raw_list:
        if isinstance(item, dict):
            data_str = item.get("data", "")
            filename = str(item.get("name", "") or "")
        elif isinstance(item, str):
            data_str = item
            filename = ""
        else:
            raise ValueError("图片数据格式错误")

        # 文件名违禁词检查
        if filename:
            hit = _contains_banned(filename)
            if hit:
                raise ValueError(f"图片文件名包含违规词「{hit}」")

        raw_str = data_str.strip()
        mime_hint = None
        if raw_str.startswith("data:"):
            comma = raw_str.find(",")
            if comma != -1:
                head = raw_str[:comma]
                raw_str = raw_str[comma + 1:]
                m = re.match(r"^data:(image/\w+);base64$", head)
                if m:
                    mime_hint = m.group(1)
                    # MIME 白名单
                    if mime_hint not in ALLOWED_MIMES:
                        raise ValueError("仅支持上传 JPG/PNG/WebP 格式的图片")

        try:
            payload = base64.b64decode(raw_str, validate=True)
        except Exception as exc:
            raise ValueError(f"图片数据解析失败：{exc}")

        if len(payload) > IMAGE_MAX_BYTES:
            raise ValueError("单张图片大小不能超过 2MB，请压缩后上传")

        magic_ext = _detect_magic(payload)
        if not magic_ext:
            raise ValueError("仅支持上传 JPG/PNG/WebP 格式的图片")

        decoded_buffer.append((payload, magic_ext))

    # 全部校验通过后才真正写入
    import uuid
    for payload, ext in decoded_buffer:
        fname = f"{uuid.uuid4().hex}.{ext}"
        fpath = IMAGE_DIR / fname
        fpath.write_bytes(payload)
        saved.append(f"/images/canteen/{fname}")

    return saved


def _safe_read_image(fname: str) -> bytes | None:
    """安全地读取一张图片文件，路径穿越保护。"""
    fname = os.path.basename(fname)
    if not fname:
        return None
    fpath = IMAGE_DIR / fname
    if not fpath.exists() or not fpath.is_file():
        return None
    try:
        return fpath.read_bytes()
    except OSError:
        return None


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

        # 图片静态路由（路径穿越防护：只允许访问 data/canteen_images 下的文件）
        if path.startswith("/images/canteen/"):
            self._serve_canteen_image(path)
            return

        # 禁止访问
        for blocked in self.BLOCKED_PREFIXES:
            if path.startswith(blocked):
                _json_response(self, 403, {"error": "forbidden"})
                return

        # 静态文件
        self._serve_static(path)

    def _serve_canteen_image(self, url_path: str):
        fname = os.path.basename(url_path)
        data = _safe_read_image(fname)
        if not data:
            _json_response(self, 404, {"error": "not found"})
            return
        ext = fname.rsplit(".", 1)[-1].lower()
        mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg",
                "png": "image/png", "webp": "image/webp"}.get(ext, "image/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(data)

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

        # 今日小行动：有 custom_text 优先返回它，否则返回每日推荐
        default_action = daily_action.get_action(task_state.task_id)
        task_payload = {
            "id": task_state.task_id,
            "text": task_state.custom_text.strip() or default_action["text"],
            "hint": default_action.get("hint", ""),
            "custom_text": task_state.custom_text,
        }

        # 食堂模块：全部食堂（含评分摘要）+ 跨校美食
        canteen_summaries = []
        for c in _data.canteen.canteens:
            ratings = [r.rating for r in c.reviews if 1 <= r.rating <= 5]
            avg = round(sum(ratings) / len(ratings), 2) if ratings else 0
            canteen_summaries.append({
                **c.to_dict(),
                "avg_rating": avg,
                "review_count": len(ratings),
            })
        # 跨校美食：每条带评分摘要 + 完整 reviews 数组
        cross_items = []
        for f in _data.canteen.cross_foods:
            ratings = [r.rating for r in f.reviews if 1 <= r.rating <= 5]
            avg = round(sum(ratings) / len(ratings), 2) if ratings else 0
            cross_items.append({
                **f.to_dict(),
                "avg_rating": avg,
                "review_count": len(ratings),
            })

        payload = {
            "version": _VERSION_COUNTER[0],
            "profile": _data.profile.to_dict(),
            "settings": _data.settings.to_dict(),
            "task": _data.task.to_dict(),
            "task_action": task_payload,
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
            "canteens": canteen_summaries,
            "cross_foods": cross_items,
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
            if path == "/api/task_edit":
                return self._api_task_edit(body)
            if path == "/api/clear_data":
                return self._api_clear_data()
            # 食堂
            if path == "/api/canteen/add":
                return self._api_canteen_add(body)
            if path == "/api/canteen/edit":
                return self._api_canteen_edit(body)
            if path == "/api/canteen/delete":
                return self._api_canteen_delete(body)
            if path == "/api/canteen/review":
                return self._api_canteen_review(body)
            if path == "/api/canteen/review/delete":
                return self._api_canteen_review_delete(body)
            if path == "/api/canteen/cross_add":
                return self._api_canteen_cross_add(body)
            if path == "/api/canteen/cross_delete":
                return self._api_canteen_cross_delete(body)
            if path == "/api/canteen/cross_review_delete":
                return self._api_canteen_cross_review_delete(body)
            if path == "/api/canteen/cross_review":
                return self._api_canteen_cross_review(body)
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

    def _api_task_edit(self, body: dict):
        """保存用户自定义的今日小行动文案。空字符串表示恢复每日推荐。"""
        global _data
        text = str(body.get("text") or "").strip()
        with _LOCK:
            daily_action.ensure_today(_data.task)
            _data.task.custom_text = text
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True, "custom_text": text})

    # ---------- 食堂模块 ----------
    def _api_canteen_add(self, body: dict):
        global _data
        name = str(body.get("name") or "").strip()
        if not name:
            return _json_response(self, 400, {"error": "name required"})
        kind = "nearby" if str(body.get("kind") or "").startswith("near") else "school"
        cid = _new_id("c")
        with _LOCK:
            _data.canteen.canteens.append(Canteen(
                cid=cid,
                kind=kind,
                name=name,
                location=str(body.get("location") or "").strip(),
                specialty=str(body.get("specialty") or "").strip(),
                note=str(body.get("note") or "").strip(),
            ))
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True, "cid": cid})

    def _api_canteen_edit(self, body: dict):
        global _data
        cid = str(body.get("cid") or "").strip()
        if not cid:
            return _json_response(self, 400, {"error": "cid required"})
        with _LOCK:
            target = None
            for c in _data.canteen.canteens:
                if c.cid == cid:
                    target = c; break
            if not target:
                return _json_response(self, 404, {"error": "not found"})
            if body.get("name") is not None:
                target.name = str(body.get("name") or "").strip()
            if body.get("kind") is not None:
                target.kind = "nearby" if str(body.get("kind") or "").startswith("near") else "school"
            if body.get("location") is not None:
                target.location = str(body.get("location") or "").strip()
            if body.get("specialty") is not None:
                target.specialty = str(body.get("specialty") or "").strip()
            if body.get("note") is not None:
                target.note = str(body.get("note") or "").strip()
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True})

    def _api_canteen_delete(self, body: dict):
        global _data
        cid = str(body.get("cid") or "").strip()
        with _LOCK:
            before = len(_data.canteen.canteens)
            _data.canteen.canteens = [c for c in _data.canteen.canteens if c.cid != cid]
            if len(_data.canteen.canteens) == before:
                return _json_response(self, 404, {"error": "not found"})
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True})

    def _api_canteen_review(self, body: dict):
        global _data
        cid = str(body.get("cid") or "").strip()
        rating = int(body.get("rating") or 0)
        text = str(body.get("text") or "").strip()
        if not cid:
            return _json_response(self, 400, {"error": "cid required"})
        if rating < 1 or rating > 5:
            return _json_response(self, 400, {"error": "rating must be 1-5"})
        # 1) 文本违禁词校验
        hit = _contains_banned(text)
        if hit:
            return _json_response(self, 400, {"error": f"内容包含违规词汇「{hit}」，请修改后再提交"})
        # 2) 图片校验与保存（最多 3 张）
        raw_images = body.get("images") or []
        if not isinstance(raw_images, list):
            return _json_response(self, 400, {"error": "images must be a list"})
        if len(raw_images) > 3:
            return _json_response(self, 400, {"error": "单条评价最多 3 张图片"})
        try:
            saved_paths = _process_images(raw_images) if raw_images else []
        except ValueError as exc:
            return _json_response(self, 400, {"error": str(exc)})

        with _LOCK:
            target = None
            for c in _data.canteen.canteens:
                if c.cid == cid:
                    target = c; break
            if not target:
                return _json_response(self, 404, {"error": "not found"})
            rev = CanteenReview(rating=rating, text=text, images=saved_paths, source="user")
            rev.rid = f"r_{int(rev.time * 1000)}_{random.randint(100, 999)}"
            target.reviews.append(rev)
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True, "images": saved_paths})

    def _api_canteen_review_delete(self, body: dict):
        """删除食堂单条评论。

        请求参数（按规格精确名称，dish_id 按现有模型忽略）：
            canteen_id / cid      —— 食堂唯一 ID
            dish_id               —— 规格参数，项目模型无此字段，忽略
            review_id / time      —— 评论唯一标识，用时间戳匹配现有 CanteenReview.time

        返回：{"ok": True, "data": {"score": float, "review_count": int, "reviews": [...]}}
        """
        global _data

        # 1) 参数校验（兼容规格 canteen_id 和项目现有 cid）
        cid_raw = body.get("canteen_id") or body.get("cid") or ""
        review_id_raw = body.get("review_id") or body.get("time") or ""
        cid = str(cid_raw).strip()
        review_id_str = str(review_id_raw).strip()

        if not cid or not review_id_str:
            return _json_response(self, 400, {"ok": False, "error": "参数不完整"})

        # review_id 优先用 rid（唯一字符串），也兼容 time（float）
        review_id_str = str(review_id_raw).strip()
        review_time = None
        try:
            review_time = float(review_id_str)
        except ValueError:
            pass
        review_index = body.get("review_index")

        try:
            with _LOCK:
                # 2) 定位食堂
                target = None
                for c in _data.canteen.canteens:
                    if c.cid == cid:
                        target = c; break
                if not target:
                    return _json_response(self, 404, {"ok": False, "error": "食堂不存在"})

                old_reviews = list(target.reviews)

                # 3) 定位评论（rid 优先 → time 兜底 → index 兜底）
                matched_review = None

                # 3a. 优先 rid 精确匹配
                for i, r in enumerate(target.reviews):
                    if r.rid and r.rid == review_id_str:
                        matched_review = (i, r); break

                if matched_review is None and review_time is not None:
                    # 3b. 兜底：用 time 精确匹配
                    for i, r in enumerate(target.reviews):
                        if abs(r.time - review_time) < 1e-6:
                            matched_review = (i, r); break

                if matched_review is None and review_index is not None:
                    # 3c. 最后兜底：用 index
                    try:
                        idx = int(review_index)
                        if 0 <= idx < len(target.reviews):
                            matched_review = (idx, target.reviews[idx])
                    except (ValueError, TypeError):
                        pass

                if matched_review is None:
                    return _json_response(self, 404, {"ok": False, "error": "评论不存在"})

                # 3a. 权限校验：仅 user 评论可删，system（预置/老数据）不可删
                _, rev = matched_review
                if rev.source != "user":
                    return _json_response(self, 403, {"ok": False, "error": "仅可删除自己发布的评论"})

                idx, _ = matched_review
                target.reviews.pop(idx)
                removed = True

                # 4) 重新计算评分（保留 1 位小数）
                remaining = target.reviews
                if remaining:
                    avg = sum(r.rating for r in remaining) / len(remaining)
                    score = round(avg, 1)
                    review_count = len(remaining)
                else:
                    score = 0.0
                    review_count = 0

                # 5) 持久化
                ok_save = _storage.save(_data)
                if not ok_save:
                    # 保存失败 → 回滚，恢复原数据
                    target.reviews = old_reviews
                    return _json_response(self, 500, {"ok": False, "error": "数据保存失败"})

        except Exception as exc:
            return _json_response(self, 500, {"ok": False, "error": f"删除失败: {exc}"})

        _bump_version()

        # 6) 返回更新后的食堂评分 + 完整评论列表
        reviews_out = [r.to_dict() for r in target.reviews]
        return _json_response(self, 200, {
            "ok": True,
            "data": {
                "score": score,
                "review_count": review_count,
                "reviews": reviews_out,
            },
        })

    def _api_canteen_cross_add(self, body: dict):
        global _data
        school = str(body.get("school") or "").strip()
        dish = str(body.get("dish") or "").strip()
        if not school or not dish:
            return _json_response(self, 400, {"error": "school and dish required"})
        fid = _new_id("f")
        with _LOCK:
            _data.canteen.cross_foods.append(CrossFoodItem(
                fid=fid, school=school, dish=dish,
                intro=str(body.get("intro") or "").strip(),
                user_added=True,
            ))
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True, "fid": fid})

    def _api_canteen_cross_review_delete(self, body: dict):
        """跨校美食单条评论删除 —— 权限规则与本校食堂完全一致。"""
        global _data

        fid = str(body.get("fid") or "").strip()
        review_id_raw = body.get("review_id") or ""
        review_id_str = str(review_id_raw).strip()
        if not fid or not review_id_str:
            return _json_response(self, 400, {"error": "参数不完整"})
        try:
            review_time = float(review_id_str)
        except ValueError:
            review_time = None

        try:
            with _LOCK:
                # 1) 定位 CrossFoodItem
                target = None
                for f in _data.canteen.cross_foods:
                    if f.fid == fid:
                        target = f; break
                if not target:
                    return _json_response(self, 404, {"error": "跨校美食不存在"})

                # 2) 定位评论（rid 优先 → time 兜底）
                matched = None
                for i, r in enumerate(target.reviews):
                    if r.rid and r.rid == review_id_str:
                        matched = (i, r); break

                if matched is None and review_time is not None:
                    for i, r in enumerate(target.reviews):
                        if abs(r.time - review_time) < 1e-6:
                            matched = (i, r); break

                if matched is None:
                    return _json_response(self, 404, {"error": "评论不存在"})

                # 3) 权限校验：source != user → 403
                _, rev = matched
                if rev.source != "user":
                    return _json_response(self, 403, {"error": "仅可删除自己发布的评论"})

                # 4) 执行删除
                idx, _ = matched
                target.reviews.pop(idx)

                # 5) 重算评分
                remaining = target.reviews
                if remaining:
                    score = round(sum(r.rating for r in remaining) / len(remaining), 1)
                    review_count = len(remaining)
                else:
                    score = 0.0
                    review_count = 0

                # 6) 持久化
                if not _storage.save(_data):
                    return _json_response(self, 500, {"error": "数据保存失败"})
        except Exception as exc:
            return _json_response(self, 500, {"error": f"删除失败: {exc}"})

        _bump_version()
        return _json_response(self, 200, {
            "ok": True,
            "data": {
                "score": score,
                "review_count": review_count,
                "reviews": [r.to_dict() for r in target.reviews],
            },
        })

    def _api_canteen_cross_delete(self, body: dict):
        global _data
        fid = str(body.get("fid") or "").strip()
        if not fid:
            return _json_response(self, 400, {"error": "fid required"})

        with _LOCK:
            target = None
            for f in _data.canteen.cross_foods:
                if f.fid == fid:
                    target = f; break
            if not target:
                return _json_response(self, 404, {"error": "not found"})

            # 级联清理图片文件（校验路径必须在 IMAGE_DIR 内）
            for rev in target.reviews:
                for img_path in (rev.images or []):
                    self._delete_image_safely(img_path)

            _data.canteen.cross_foods = [f for f in _data.canteen.cross_foods if f.fid != fid]
            _storage.save(_data)

        _bump_version()
        _json_response(self, 200, {"ok": True})

    def _delete_image_safely(self, url_path: str):
        """删除 /images/canteen/<name>.xxx 对应的本地文件，路径穿越防护。"""
        import os
        if not url_path or not url_path.startswith("/images/canteen/"):
            return
        fname = os.path.basename(url_path)
        if not fname or fname in (".", ".."):
            return
        fpath = IMAGE_DIR / fname
        if not fpath.exists() or not fpath.is_file():
            return
        try:
            fpath.unlink()
        except OSError:
            pass

    def _api_canteen_cross_review(self, body: dict):
        global _data
        fid = str(body.get("fid") or "").strip()
        rating = int(body.get("rating") or 0)
        text = str(body.get("text") or "").strip()
        if not fid:
            return _json_response(self, 400, {"error": "fid required"})
        if rating < 1 or rating > 5:
            return _json_response(self, 400, {"error": "rating must be 1-5"})
        hit = _contains_banned(text)
        if hit:
            return _json_response(self, 400, {"error": f"内容包含违规词汇「{hit}」，请修改后再提交"})
        raw_images = body.get("images") or []
        if not isinstance(raw_images, list):
            return _json_response(self, 400, {"error": "images must be a list"})
        if len(raw_images) > 3:
            return _json_response(self, 400, {"error": "单条评价最多 3 张图片"})
        try:
            saved_paths = _process_images(raw_images) if raw_images else []
        except ValueError as exc:
            return _json_response(self, 400, {"error": str(exc)})

        with _LOCK:
            target = None
            for f in _data.canteen.cross_foods:
                if f.fid == fid:
                    target = f; break
            if not target:
                return _json_response(self, 404, {"error": "not found"})
            rev = CanteenReview(rating=rating, text=text, images=saved_paths, source="user")
            rev.rid = f"r_{int(rev.time * 1000)}_{random.randint(100, 999)}"
            target.reviews.append(rev)
            _storage.save(_data)
        _bump_version()
        _json_response(self, 200, {"ok": True, "images": saved_paths})


# ---------- 工具 ----------
def _new_id(prefix: str) -> str:
    """生成一个带前缀的唯一 id（毫秒时间戳 + 短随机后缀）。"""
    import random
    tail = "".join(random.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=4))
    return f"{prefix}_{int(time.time()*1000)}_{tail}"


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
