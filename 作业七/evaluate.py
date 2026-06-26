from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, List

from edu_parser import LexError, ParseError, ast_to_dict, parse_text


SYSTEM_PROMPT = """你是 EduAssist 平台中的编程课 AI 助教。
你必须只输出一个 FEEDBACK 块，不要输出 Markdown、解释文字或代码块标记。

输出格式必须满足以下约束：
FEEDBACK {
  SCORE: <0到100的整数>;
  LEVEL: <easy|medium|hard>;
  COMMENT {
    TEXT: "<一句中文评价>";
    SUGGESTION: "<一句中文改进建议>";
  }
  ERRORS [
    ERROR(line:<行号>, type:<runtime|logic|style|syntax>, msg:"<错误说明>");
  ]
}

如果没有错误，ERRORS 中输出空列表：ERRORS [ ]。
字符串必须使用英文双引号；字段名、冒号、逗号、分号和括号必须按格式输出。
"""


def build_messages(code_snippet: str, retry_error: str | None = None) -> List[Dict[str, str]]:
    user_prompt = (
        "请批改下面的学生代码，并按照 System Prompt 中规定的 FEEDBACK 文法输出。\n\n"
        f"学生代码：\n{code_snippet}"
    )
    if retry_error:
        user_prompt += (
            "\n\n上一轮输出没有通过语法分析器，请只重新输出合法 FEEDBACK。"
            f"\nParser 错误信息：{retry_error}"
        )
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}]


def _mock_llm_response(messages: List[Dict[str, str]]) -> str:
    user_text = messages[-1]["content"]
    is_retry = "上一轮输出没有通过语法分析器" in user_text

    if "FORCE_RETRY" in user_text and not is_retry:
        return """FEEDBACK {
  SCORE: 70;
  LEVEL: medium;
  COMMENT {
    TEXT: "代码思路基本正确，但输出格式故意缺少分号"
    SUGGESTION: "修复格式后再解析";
  }
  ERRORS [ ]
}"""

    if "除以零" in user_text or "ZeroDivision" in user_text:
        return """FEEDBACK {
  SCORE: 62;
  LEVEL: medium;
  COMMENT {
    TEXT: "函数主体可读，但缺少对除数为零的保护";
    SUGGESTION: "在执行除法前增加参数校验并返回明确错误";
  }
  ERRORS [
    ERROR(type:runtime, msg:"可能发生除以零错误", line:3);
  ]
}"""

    if "return a + b" in user_text:
        return """FEEDBACK {
  SCORE: 95;
  LEVEL: easy;
  COMMENT {
    TEXT: "实现简洁清晰，能够正确完成加法";
    SUGGESTION: "可以补充边界值和类型测试";
  }
  ERRORS [ ]
}"""

    return """FEEDBACK {
  SCORE: 82;
  LEVEL: medium;
  COMMENT {
    TEXT: "整体结构完整，但部分边界条件考虑不足";
    SUGGESTION: "增加异常输入和边界样例测试";
  }
  ERRORS [
    ERROR(line:4, type:logic, msg:"循环边界可能遗漏最后一个元素");
  ]
}"""


def call_llm(messages: List[Dict[str, str]]) -> str:
    """Call an OpenAI-compatible chat completions API."""
    if os.getenv("LLM_MOCK") == "1":
        return _mock_llm_response(messages)

    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise RuntimeError("未配置 LLM_API_KEY；如需离线验证，可设置 LLM_MOCK=1")

    base_url = os.getenv("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
    url = os.getenv("LLM_CHAT_COMPLETIONS_URL", f"{base_url}/v1/chat/completions")
    model = os.getenv("LLM_MODEL", "deepseek-chat")
    timeout = int(os.getenv("LLM_TIMEOUT_SECONDS", "60"))

    payload = json.dumps(
        {"model": model, "messages": messages, "temperature": 0.2},
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LLM API HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LLM API 请求失败: {exc}") from exc

    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"无法从 API 响应中提取文本: {data}") from exc


def evaluate_submission(code_snippet: str) -> Dict[str, Any]:
    messages = build_messages(code_snippet)
    raw_output = call_llm(messages)
    retry_used = False

    try:
        ast = parse_text(raw_output)
        result = ast_to_dict(ast)
        result.update({"retry_used": False, "retry_success": False, "raw_output": raw_output})
        return result
    except (LexError, ParseError) as first_error:
        retry_used = True
        retry_messages = build_messages(code_snippet, str(first_error))
        retry_output = call_llm(retry_messages)
        ast = parse_text(retry_output)
        result = ast_to_dict(ast)
        result.update({"retry_used": retry_used, "retry_success": True, "raw_output": retry_output})
        return result


def run_demo() -> None:
    snippets = [
        "def add(a, b):\n    return a + b\n",
        "def div(a, b):\n    # 可能出现除以零\n    return a / b\n",
        "def buggy(values):\n    # FORCE_RETRY\n    return values[0]\n",
    ]
    results = [evaluate_submission(snippet) for snippet in snippets]
    print(json.dumps(results, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate code with an LLM and parse EduAssist FEEDBACK.")
    parser.add_argument("--code-file", help="Path to a file containing a student code snippet.")
    parser.add_argument("--demo", action="store_true", help="Run three built-in examples.")
    args = parser.parse_args()

    if args.demo:
        run_demo()
        return

    if args.code_file:
        with open(args.code_file, "r", encoding="utf-8") as handle:
            code = handle.read()
    else:
        code = sys.stdin.read()

    result = evaluate_submission(code)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
