from __future__ import annotations

import json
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

    if _is_valid(value):
        return value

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
    if _is_valid(value):
        return value

    canonical = _canonical_feedback_from_loose_text(value)
    if canonical:
        return canonical
    return value


def _canonical_feedback_from_loose_text(text: str) -> str | None:
    canonical_json = _canonical_feedback_from_json(text)
    if canonical_json:
        return canonical_json

    upper = text.upper()
    if "FEEDBACK" not in upper and "SCORE" not in upper and "ERROR" not in upper:
        return None

    score = _extract_score(text)
    level = _extract_level(text)
    error_type, message = _extract_error(text)
    line = _extract_line(text)
    comment_text = (
        _extract_quoted_field(text, "TEXT")
        or _extract_quoted_field(text, "COMMENT")
        or "模型已返回代码批改信息。"
    )
    suggestion = (
        _extract_quoted_field(text, "SUGGESTION")
        or _extract_quoted_field(text, "ADVICE")
        or "请根据错误列表修正代码，并重新运行分析。"
    )
    errors = [{"line": line, "type": error_type, "msg": message}] if message else []
    return _build_feedback(score, level, comment_text, suggestion, errors)


def _canonical_feedback_from_json(text: str) -> str | None:
    obj = _load_json_object(text)
    if not isinstance(obj, dict):
        return None
    score = _coerce_score(_pick(obj, "SCORE", "score", "Score"), 70)
    level = _coerce_level(_pick(obj, "LEVEL", "level", "Level"), "medium")
    comment = _pick(obj, "COMMENT", "comment", "Comment") or {}
    if not isinstance(comment, dict):
        comment = {"TEXT": str(comment)}
    comment_text = str(_pick(comment, "TEXT", "text", "comment", "description") or "模型已返回代码批改信息。")
    suggestion = str(_pick(comment, "SUGGESTION", "suggestion", "advice") or "请根据错误列表修正代码，并重新运行分析。")
    raw_errors = _pick(obj, "ERRORS", "errors", "ERROR", "error")
    errors = _normalize_error_items(raw_errors)
    return _build_feedback(score, level, comment_text, suggestion, errors)


def _load_json_object(text: str) -> Any:
    value = text.strip()
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        pass
    start = value.find("{")
    end = value.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(value[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


def _build_feedback(
    score: int,
    level: str,
    comment_text: str,
    suggestion: str,
    errors: list[dict[str, Any]],
) -> str:
    errors_block = ""
    if errors:
        lines = []
        for error in errors:
            line = max(1, int(error.get("line") or 1))
            error_type = _coerce_error_type(error.get("type"), "logic")
            message = str(error.get("msg") or error.get("message") or error.get("description") or "代码存在需要修正的问题。")
            lines.append(f"    ERROR(line:{line}, type:{error_type}, msg:{_quote(message)});")
        errors_block = "\n" + "\n".join(lines) + "\n  "
    return (
        "FEEDBACK {\n"
        f"  SCORE: {score};\n"
        f"  LEVEL: {level};\n"
        "  COMMENT {\n"
        f"    TEXT: {_quote(comment_text)};\n"
        f"    SUGGESTION: {_quote(suggestion)};\n"
        "  }\n"
        f"  ERRORS [{errors_block}]\n"
        "}"
    )


def _extract_score(text: str) -> int:
    match = re.search(r'["\']?\bSCORE\b["\']?\s*[:：]\s*["\']?(\d{1,3})', text, flags=re.IGNORECASE)
    if not match:
        return 70
    return _coerce_score(match.group(1), 70)


def _extract_level(text: str) -> str:
    match = re.search(r'["\']?\bLEVEL\b["\']?\s*[:：]\s*["\']?(easy|medium|hard)', text, flags=re.IGNORECASE)
    return _coerce_level(match.group(1), "medium") if match else "medium"


def _extract_error(text: str) -> tuple[str, str]:
    type_match = re.search(
        r'["\']?\btype\b["\']?\s*[:：]\s*["\']?(runtime|logic|style|syntax)',
        text,
        flags=re.IGNORECASE,
    )
    field_message = _extract_field_value(text, "msg", "message", "description")
    line_match = re.search(
        r'\bERRORS?\b\s*[:：]\s*(?:(runtime|logic|style|syntax)\s*[-:：,]\s*)?([^\n\r]+)',
        text,
        flags=re.IGNORECASE,
    )
    error_type = _coerce_error_type(
        (type_match.group(1) if type_match else None)
        or (line_match.group(1) if line_match else None),
        "logic",
    )
    message = field_message or (line_match.group(2).strip() if line_match else "")
    if not message:
        return error_type, ""
    message = re.sub(r"[;。]\s*$", "", message)
    message = re.sub(r"^[{\\[]?\s*[-,]?\s*", "", message)
    return error_type, message


def _extract_line(text: str) -> int:
    match = re.search(r'["\']?\bline\b["\']?\s*[:：]\s*["\']?(\d+)|第\s*(\d+)\s*行', text, flags=re.IGNORECASE)
    if not match:
        return 1
    value = match.group(1) or match.group(2)
    return max(1, int(value))


def _extract_quoted_field(text: str, field: str) -> str | None:
    match = re.search(
        rf'["\']?\b{field}\b["\']?\s*[:：]\s*["\']((?:[^"\'\\]|\\.)*)["\']',
        text,
        flags=re.IGNORECASE,
    )
    return match.group(1) if match else None


def _extract_field_value(text: str, *fields: str) -> str:
    for field in fields:
        quoted = _extract_quoted_field(text, field)
        if quoted:
            return quoted
        match = re.search(
            rf'["\']?\b{field}\b["\']?\s*[:：]\s*([^\n\r,}}]+)',
            text,
            flags=re.IGNORECASE,
        )
        if match:
            return match.group(1).strip().strip('"\'')
    return ""


def _pick(mapping: dict[str, Any], *keys: str) -> Any:
    lowered = {str(key).lower(): value for key, value in mapping.items()}
    for key in keys:
        if key in mapping:
            return mapping[key]
        lowered_key = key.lower()
        if lowered_key in lowered:
            return lowered[lowered_key]
    return None


def _normalize_error_items(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if isinstance(raw, dict):
        raw_items = [raw]
    elif isinstance(raw, list):
        raw_items = raw
    else:
        return [{"line": 1, "type": "logic", "msg": str(raw)}]
    errors: list[dict[str, Any]] = []
    for item in raw_items:
        if isinstance(item, dict):
            errors.append(
                {
                    "line": _coerce_line(_pick(item, "line", "LINE"), 1),
                    "type": _coerce_error_type(_pick(item, "type", "TYPE"), "logic"),
                    "msg": str(
                        _pick(item, "msg", "message", "description", "error")
                        or "代码存在需要修正的问题。"
                    ),
                }
            )
        else:
            errors.append({"line": 1, "type": "logic", "msg": str(item)})
    return errors


def _coerce_score(value: Any, default: int) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return default


def _coerce_line(value: Any, default: int) -> int:
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return default


def _coerce_level(value: Any, default: str) -> str:
    level = str(value or "").lower()
    return level if level in {"easy", "medium", "hard"} else default


def _coerce_error_type(value: Any, default: str) -> str:
    error_type = str(value or "").lower()
    return error_type if error_type in {"runtime", "logic", "style", "syntax"} else default


def _quote(text: str) -> str:
    value = re.sub(r"\s+", " ", str(text)).strip()
    value = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{value}"'


def _is_valid(text: str) -> bool:
    try:
        parse_feedback(text)
        return True
    except (FeedbackLexError, FeedbackParseError, ValueError):
        return False
