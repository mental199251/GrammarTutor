from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Callable

from parser.feedback_parser import (
    FeedbackLexError,
    FeedbackParseError,
    feedback_ast_to_dict,
    parse_feedback,
)

from .client import LLMClient


@dataclass
class RepairAttempt:
    round: int
    input_text: str
    error: str
    method: str
    output_text: str
    accepted: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RepairResult:
    success: bool
    text: str
    data: dict[str, Any] | None
    attempts: list[RepairAttempt]

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "text": self.text,
            "data": self.data,
            "attempts": [attempt.to_dict() for attempt in self.attempts],
        }


class AutoRepairService:
    def __init__(self, client: LLMClient | None = None):
        self.client = client or LLMClient()

    def repair(
        self,
        raw_output: str,
        *,
        original_prompt: str = "",
        max_rounds: int = 3,
    ) -> RepairResult:
        attempts: list[RepairAttempt] = []
        current = raw_output
        for round_number in range(max_rounds + 1):
            try:
                ast = parse_feedback(current)
                return RepairResult(True, current, feedback_ast_to_dict(ast), attempts)
            except (FeedbackLexError, FeedbackParseError, ValueError) as exc:
                error = str(exc)
                if round_number >= max_rounds:
                    break
                if round_number == 0:
                    method = "deterministic-normalization"
                    candidate = deterministic_repair(current)
                else:
                    method = "llm-parser-guided-regeneration"
                    candidate = self._llm_repair(original_prompt, current, error)
                accepted = _is_valid(candidate)
                attempts.append(
                    RepairAttempt(
                        round_number + 1,
                        current,
                        error,
                        method,
                        candidate,
                        accepted,
                    )
                )
                current = candidate
        return RepairResult(False, current, None, attempts)

    def _llm_repair(self, original_prompt: str, current: str, error: str) -> str:
        prompt = (
            f"{original_prompt}\n"
            "上一轮输出未通过Parser，请只重新输出合法 FEEDBACK，不要输出Markdown。"
            f"\nParser错误：{error}\n待修复输出：\n{current}"
        )
        return self.client.complete(
            [
                {"role": "system", "content": "只重新输出合法 FEEDBACK。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )


def deterministic_repair(text: str) -> str:
    value = text.strip()
    value = re.sub(r"^```(?:\w+)?\s*", "", value)
    value = re.sub(r"\s*```$", "", value)
    start = value.find("FEEDBACK")
    if start >= 0:
        value = value[start:]
    last_brace = value.rfind("}")
    if last_brace >= 0:
        value = value[: last_brace + 1]

    # Add a semicolon before the next fixed field/closing delimiter when an
    # LLM omitted only that punctuation.
    value = re.sub(
        r'("(?:[^"\\]|\\.)*")\s*(?=(?:SUGGESTION|ERRORS|\}))',
        r"\1;\n",
        value,
    )
    value = re.sub(
        r"\b(easy|medium|hard)\s*(?=COMMENT)",
        r"\1;\n",
        value,
    )
    value = re.sub(
        r"(\d+)\s*(?=LEVEL)",
        r"\1;\n",
        value,
    )
    return value


def _is_valid(text: str) -> bool:
    try:
        parse_feedback(text)
        return True
    except (FeedbackLexError, FeedbackParseError, ValueError):
        return False
