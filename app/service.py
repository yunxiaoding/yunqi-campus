"""回复服务：安全检测 → 真实 AI（已配置时）→ 本地引擎兜底。

界面层只调用 generate()，不关心当前走的是哪条通路。
"""

import json
import re

from . import context, local_engine, safety
from .ai_client import AIClient
from .scenes import get_scene


class ReplyService:
    """统一回复入口。"""

    def generate(self, scene_id: str, text: str, history: list, profile, settings) -> dict:
        guarded = safety.guard(text)
        if guarded:
            return guarded

        scene = get_scene(scene_id)
        client = AIClient(settings)
        if client.configured():
            try:
                prompt = context.build_system_prompt(scene, profile, settings.style)
                content = client.chat(prompt, history, text)
                result = self._parse(content)
                result["source"] = "ai"
                if profile and not profile.is_empty():
                    result["ref"] = "已参考校园档案：" + (profile.nickname or "对方")
                return result
            except Exception:
                pass  # 任何异常都回退本地，保证对话不中断

        return local_engine.reply(scene_id, text, profile)

    def _parse(self, content: str) -> dict:
        """优先按 JSON 解析；否则按段落与列表粗略拆分。"""
        raw = content.strip()
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                suggestions = data.get("suggestions") or []
                if isinstance(suggestions, str):
                    suggestions = [suggestions]
                return {
                    "empathy": str(data.get("empathy", "")).strip(),
                    "suggestions": [str(item).strip() for item in suggestions if str(item).strip()],
                    "script": str(data.get("script", "")).strip(),
                }
        except (ValueError, TypeError):
            pass
        return self._parse_text(raw)

    @staticmethod
    def _parse_text(raw: str) -> dict:
        """把普通文本拆成共情、建议与话术。"""
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        empathy = lines[0] if lines else raw
        suggestions = []
        script = ""
        for line in lines[1:]:
            cleaned = line.lstrip("-*·•0123456789.、 ").strip()
            if not cleaned:
                continue
            if "话术" in line or "可以说" in line:
                script = cleaned.split("：", 1)[-1].strip()
            else:
                suggestions.append(cleaned)
        return {
            "empathy": empathy,
            "suggestions": suggestions[:4],
            "script": script,
        }
