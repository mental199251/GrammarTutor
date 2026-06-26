from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from parser.predictive_parser import ParseErrorInfo

from .client import LLMClient


@dataclass
class TeachingDiagnosis:
    title: str
    location: str
    explanation: str
    possible_cause: str
    suggestion: str
    example: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "location": self.location,
            "explanation": self.explanation,
            "possible_cause": self.possible_cause,
            "suggestion": self.suggestion,
            "example": self.example,
            "source": self.source,
        }


class TeachingDiagnosisService:
    def __init__(self, client: LLMClient | None = None):
        self.client = client or LLMClient()

    def diagnose(
        self,
        source_code: str,
        error: ParseErrorInfo,
        *,
        use_llm: bool = True,
    ) -> TeachingDiagnosis:
        expected = "、".join(error.expected_tokens) or "同步符号"
        base = TeachingDiagnosis(
            title="语法结构不符合文法",
            location=f"第{error.line}行，第{error.column}列",
            explanation=(
                f"Parser在 {error.parser_context} 结构中读到 "
                f"{error.actual_lexeme or error.actual_token!r}，但此处期望 {expected}。"
            ),
            possible_cause="可能缺少必要符号、表达式成分，或前面存在未闭合结构。",
            suggestion=f"检查高亮位置附近，优先补充 {expected}，再重新分析。",
            example=_repair_example(source_code, error),
            source="parser",
        )
        if not use_llm:
            return base

        payload = {
            "source_line": _source_line(source_code, error.line),
            **error.to_dict(),
        }
        prompt = (
            "请根据下面的结构化语法错误信息，为编译原理初学者生成简洁讲解。"
            "不得改变Parser给出的行列、实际Token和期望Token。"
            "只输出JSON对象，字段为explanation、possible_cause、suggestion、example。\n"
            f"结构化语法错误信息：{json.dumps(payload, ensure_ascii=False)}"
        )
        try:
            explanation = self.client.complete(
                [
                    {"role": "system", "content": "你是严谨的编译原理助教。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
            )
            data = _extract_json_object(explanation)
            base.explanation = str(data.get("explanation", base.explanation)).strip()
            base.possible_cause = str(
                data.get("possible_cause", base.possible_cause)
            ).strip()
            base.suggestion = str(data.get("suggestion", base.suggestion)).strip()
            base.example = str(data.get("example", base.example)).strip()
            base.source = "parser+llm"
        except (RuntimeError, ValueError, TypeError):
            pass
        return base


def _source_line(source: str, line: int) -> str:
    lines = source.splitlines()
    return lines[line - 1] if 1 <= line <= len(lines) else ""


def _repair_example(source: str, error: ParseErrorInfo) -> str:
    line = _source_line(source, error.line)
    expected = error.expected_tokens[0] if error.expected_tokens else ""
    if expected in {";", ")", "}"}:
        if error.column == 1 and error.line > 1:
            previous = _source_line(source, error.line - 1)
            return f"上一行修改为：{previous}{expected}"
        return f"在高亮位置前补充 {expected}：{line}"
    return f"在错误位置补充一个合法的 {expected or '语法成分'}。"


def _extract_json_object(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("LLM诊断不是JSON对象")
    value = json.loads(text[start : end + 1])
    if not isinstance(value, dict):
        raise TypeError("LLM诊断必须是JSON对象")
    return value
