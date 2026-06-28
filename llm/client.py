from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from . import config


@dataclass
class Candidate:
    terminal: str
    lexeme: str
    raw: str = ""


class LLMClient:
    """Small OpenAI-compatible client with a deterministic offline mode."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
        mock: bool | None = None,
    ):
        self.api_key = (
            api_key if api_key is not None else str(config.LLM_API_KEY).strip()
        )
        self.base_url = (
            base_url or str(config.LLM_BASE_URL or "https://api.deepseek.com")
        ).rstrip("/")
        self.model = model or str(config.LLM_MODEL or "deepseek-chat")
        self.timeout = timeout or int(config.LLM_TIMEOUT_SECONDS or 60)
        # 没有 API Key 时自动进入 Mock，避免演示时直接报鉴权错误。
        self.mock = bool(mock) if mock is not None else bool(config.LLM_MOCK)
        if not self.api_key:
            self.mock = True

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> str:
        if self.mock:
            return self._mock_complete(messages)
        url = str(config.LLM_CHAT_COMPLETIONS_URL).strip() or (
            f"{self.base_url}/v1/chat/completions"
        )
        payload = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"LLM API HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"LLM API 请求失败：{exc}") from exc
        try:
            return str(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"无法读取LLM响应：{data}") from exc

    def next_candidate(
        self,
        task_prompt: str,
        allowed_tokens: set[str],
        generated: list[Candidate],
    ) -> Candidate:
        generated_text = " ".join(item.lexeme for item in generated)
        prompt = (
            f"{task_prompt}\n"
            "你正在逐个生成文法Token。只返回JSON，不要输出其他文字："
            '{"terminal":"候选终结符","lexeme":"实际词素"}。\n'
            f"允许的terminal集合：{sorted(allowed_tokens)}\n"
            f"已经生成：{generated_text}"
        )
        raw = self.complete(
            [
                {
                    "role": "system",
                    "content": "你是受LL(1)分析器约束的Token生成器。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        try:
            data = json.loads(_extract_json(raw))
            return Candidate(str(data["terminal"]), str(data["lexeme"]), raw)
        except (ValueError, KeyError, TypeError) as exc:
            raise RuntimeError(f"LLM候选Token不是合法JSON：{raw}") from exc

    def _mock_complete(self, messages: list[dict[str, str]]) -> str:
        text = messages[-1]["content"]
        if "逐个生成文法Token" in text:
            allowed = _extract_allowed(text)
            terminal = allowed[0] if allowed else "$"
            defaults = {
                "number": "85",
                "ident": "medium",
                "string": "结构清晰",
            }
            return json.dumps(
                {"terminal": terminal, "lexeme": defaults.get(terminal, terminal)},
                ensure_ascii=False,
            )
        if "结构化语法错误信息" in text:
            return json.dumps(
                {
                    "explanation": "Parser已经定位到不符合文法的位置。",
                    "possible_cause": "附近可能缺少必要符号或表达式成分。",
                    "suggestion": "按照期望Token集合补充或调整代码后重新分析。",
                    "example": "在高亮位置补充Parser给出的首个期望Token。",
                },
                ensure_ascii=False,
            )
        if "只重新输出合法 FEEDBACK" in text or "修复" in text:
            return _valid_feedback()
        if "批改" in text or "FEEDBACK" in text:
            if "FORCE_RETRY" in text:
                return _valid_feedback().replace('TEXT: "实现结构清晰";', 'TEXT: "实现结构清晰"')
            return _valid_feedback()
        return "离线Mock模式：已收到请求。"


def _valid_feedback() -> str:
    return """FEEDBACK {
  SCORE: 85;
  LEVEL: medium;
  COMMENT {
    TEXT: "实现结构清晰";
    SUGGESTION: "补充边界条件测试";
  }
  ERRORS [ ]
}"""


def _extract_json(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("missing JSON object")
    return text[start : end + 1]


def _extract_allowed(text: str) -> list[str]:
    marker = "允许的terminal集合："
    if marker not in text:
        return []
    raw = text.split(marker, 1)[1].splitlines()[0].strip()
    try:
        value: Any = json.loads(raw.replace("'", '"'))
        return sorted(str(item) for item in value)
    except (ValueError, TypeError):
        return []
