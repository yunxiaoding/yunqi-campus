"""可选的真实 AI 接入：调用 OpenAI 兼容的对话接口。

只使用标准库 urllib，不引入第三方依赖。未配置地址、密钥或模型时视为未启用，
由上层自动回退到本地引擎。
"""

import json
import urllib.error
import urllib.request


class AIClient:
    """封装一次对话请求，失败时抛出异常由上层兜底。"""

    def __init__(self, settings, timeout: int = 40) -> None:
        self.base_url = (settings.ai_base_url or "").strip()
        self.api_key = (settings.ai_key or "").strip()
        self.model = (settings.ai_model or "").strip()
        self.timeout = timeout

    def configured(self) -> bool:
        """三个字段都填了才算启用。"""
        return bool(self.base_url and self.api_key and self.model)

    def _endpoint(self) -> str:
        """补全对话接口路径，允许用户只填到 /v1。"""
        url = self.base_url.rstrip("/")
        if url.endswith("/chat/completions"):
            return url
        return url + "/chat/completions"

    def chat(self, system_prompt: str, history: list, user_text: str) -> str:
        """发送对话请求，返回模型输出的纯文本。"""
        messages = [{"role": "system", "content": system_prompt}]
        for item in history[-10:]:
            role = "assistant" if item.get("role") in ("assistant", "ai") else "user"
            content = item.get("text", "")
            if content:
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": user_text})

        payload = json.dumps({
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
        }).encode("utf-8")

        request = urllib.request.Request(
            self._endpoint(),
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
        data = json.loads(body)
        choices = data.get("choices") or []
        if not choices:
            raise ValueError("接口未返回 choices")
        content = (choices[0].get("message") or {}).get("content") or ""
        if not content:
            raise ValueError("接口返回内容为空")
        return content

    def test(self) -> tuple:
        """测试连接，返回 (是否成功, 提示文字)。"""
        if not self.configured():
            return False, "地址、密钥、模型三项都填好后再测试"
        try:
            content = self.chat("你是一个连接测试助手。", [], "请只回复：连接正常")
            return True, "连接成功：" + content.strip()[:30]
        except urllib.error.HTTPError as exc:
            return False, f"接口返回 HTTP {exc.code}，请检查密钥与地址"
        except urllib.error.URLError as exc:
            return False, f"网络不可达：{exc.reason}"
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            return False, f"返回格式异常：{exc}"
