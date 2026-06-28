from __future__ import annotations

import json
import os
from http.cookies import SimpleCookie
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from ui.auth import AuthError, AuthService, SESSION_MAX_AGE
from grammar.classifier import classify_grammar
from grammar.derivation import build_visualization_result
from grammar.handle import analyze_handle_process
from grammar.loader import load_grammar
from grammar.membership import analyze_form
from grammar.presets import (
    AMBIGUOUS_GRAMMAR,
    AMBIGUOUS_SENTENCE,
    FEEDBACK_GRAMMAR,
    MINI_C_GRAMMAR,
)
from lexer.dfa import analyze as lexical_analyze
from lexer.legacy_adapter import tokenize_legacy
from llm.client import Candidate, LLMClient
from llm.constrained_generator import (
    GrammarConstrainedGenerator,
    ScriptedCandidateProvider,
)
from llm.diagnosis import TeachingDiagnosisService
from llm.repair import AutoRepairService
from llm.repository import AnalysisRepository
from parser.feedback_parser import feedback_ast_to_dict, parse_feedback
from parser.ll1_table import build_ll1_analysis
from parser.minic_parser import MiniCParser
from parser.predictive_parser import PredictiveParser
from parser.ast_normalizer import normalize_ast
from parser.semantic import analyze_semantics
from parser.tree_distance import compare_ast


HOST = os.getenv("APP_HOST", "127.0.0.1")
PORT = int(os.getenv("APP_PORT", "8000"))
STATIC_ROOT = Path(__file__).resolve().parent / "static"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = AnalysisRepository(PROJECT_ROOT / "data" / "grammar_tutor.db")
AUTH = AuthService(PROJECT_ROOT / "data" / "grammar_tutor.db")
LLM = LLMClient()
REPAIR = AutoRepairService(LLM)
DIAGNOSIS = TeachingDiagnosisService(LLM)
SESSION_COOKIE = "gt_session"
PUBLIC_GET_ROUTES = {"/api/auth/me", "/api/presets"}
PUBLIC_POST_ROUTES = {"/api/auth/register", "/api/auth/login", "/api/auth/logout"}


class AppHandler(BaseHTTPRequestHandler):
    get_routes: dict[str, Callable[["AppHandler", str], Any]] = {}
    post_routes: dict[str, Callable[["AppHandler", dict[str, Any]], Any]] = {}

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in self.get_routes:
            if parsed.path not in PUBLIC_GET_ROUTES and not self.current_user():
                self._send_json({"error": "请先登录。"}, HTTPStatus.UNAUTHORIZED)
                return
            self._dispatch_get(parsed.path, parsed.query)
            return
        aliases = {
            "/grammar.html": "/app#lab-grammar",
            "/tools.html": "/app#lab-grammar",
            "/lexer.html": "/app#lab-lexer",
            "/parser.html": "/app#lab-parser",
            "/llm.html": "/app#lab-llm-access",
            "/ast.html": "/app#ai-ast",
        }
        if parsed.path in aliases:
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", aliases[parsed.path])
            self.end_headers()
            return
        if parsed.path in {"/", "/home"}:
            self._serve_file(STATIC_ROOT / "index.html", "text/html; charset=utf-8")
            return
        if parsed.path in {"/app", "/app/"}:
            self._serve_file(STATIC_ROOT / "app.html", "text/html; charset=utf-8")
            return
        static_files = {
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/app.js": ("app.js", "application/javascript; charset=utf-8"),
            "/home.js": ("home.js", "application/javascript; charset=utf-8"),
        }
        if parsed.path in static_files:
            filename, content_type = static_files[parsed.path]
            self._serve_file(STATIC_ROOT / filename, content_type)
            return
        self._send_json({"error": "Not Found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        handler = self.post_routes.get(parsed.path)
        if handler is None:
            self._send_json({"error": "Not Found"}, HTTPStatus.NOT_FOUND)
            return
        if parsed.path not in PUBLIC_POST_ROUTES and not self.current_user():
            self._send_json({"error": "请先登录。"}, HTTPStatus.UNAUTHORIZED)
            return
        payload = self._read_json()
        if payload is None:
            return
        try:
            result = handler(self, payload)
            self._send_json(result)
        except Exception as exc:
            self._send_json(
                {"error": str(exc), "error_type": type(exc).__name__},
                HTTPStatus.BAD_REQUEST,
            )

    def _dispatch_get(self, route: str, query: str) -> None:
        try:
            result = self.get_routes[route](self, query)
            self._send_json(result)
        except Exception as exc:
            self._send_json(
                {"error": str(exc), "error_type": type(exc).__name__},
                HTTPStatus.BAD_REQUEST,
            )

    def _read_json(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json({"error": "Invalid Content-Length"}, HTTPStatus.BAD_REQUEST)
            return None
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json({"error": "Invalid JSON"}, HTTPStatus.BAD_REQUEST)
            return None
        if not isinstance(payload, dict):
            self._send_json({"error": "JSON body must be an object"}, HTTPStatus.BAD_REQUEST)
            return None
        return payload

    def _serve_file(self, path: Path, content_type: str) -> None:
        if not path.is_file():
            self._send_json({"error": "Not Found"}, HTTPStatus.NOT_FOUND)
            return
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(
        self, payload: Any, status: HTTPStatus = HTTPStatus.OK
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        for key, value in getattr(self, "_extra_headers", []):
            self.send_header(key, value)
        self._extra_headers = []
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def add_header(self, key: str, value: str) -> None:
        headers = getattr(self, "_extra_headers", [])
        headers.append((key, value))
        self._extra_headers = headers

    def session_token(self) -> str:
        raw = self.headers.get("Cookie", "")
        if not raw:
            return ""
        cookie = SimpleCookie()
        cookie.load(raw)
        morsel = cookie.get(SESSION_COOKIE)
        return morsel.value if morsel else ""

    def current_user(self) -> dict[str, Any] | None:
        return AUTH.get_user_by_token(self.session_token())

    def set_session_cookie(self, token: str) -> None:
        self.add_header(
            "Set-Cookie",
            f"{SESSION_COOKIE}={token}; Path=/; Max-Age={SESSION_MAX_AGE}; HttpOnly; SameSite=Lax",
        )

    def clear_session_cookie(self) -> None:
        self.add_header(
            "Set-Cookie",
            f"{SESSION_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
        )

    def log_message(self, format: str, *args: object) -> None:  # noqa: A003
        if os.getenv("APP_QUIET", "0") != "1":
            super().log_message(format, *args)


def get_route(path: str):
    def decorator(function):
        AppHandler.get_routes[path] = function
        return function
    return decorator


def post_route(path: str):
    def decorator(function):
        AppHandler.post_routes[path] = function
        return function
    return decorator


@get_route("/api/auth/me")
def auth_me(handler: AppHandler, _query: str) -> dict[str, Any]:
    user = AUTH.get_user_by_token(handler.session_token())
    return {"authenticated": user is not None, "user": user}


@post_route("/api/auth/register")
def auth_register(handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        user, token = AUTH.register(
            str(payload.get("username", "")),
            str(payload.get("password", "")),
            str(payload.get("nickname", "")),
        )
    except AuthError as exc:
        raise ValueError(str(exc)) from exc
    handler.set_session_cookie(token)
    return {"authenticated": True, "user": user}


@post_route("/api/auth/login")
def auth_login(handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        user, token = AUTH.login(
            str(payload.get("username", "")),
            str(payload.get("password", "")),
        )
    except AuthError as exc:
        raise ValueError(str(exc)) from exc
    handler.set_session_cookie(token)
    return {"authenticated": True, "user": user}


@post_route("/api/auth/logout")
def auth_logout(handler: AppHandler, _payload: dict[str, Any]) -> dict[str, Any]:
    AUTH.logout(handler.session_token())
    handler.clear_session_cookie()
    return {"authenticated": False, "user": None}


@get_route("/api/grammar/demo")
def grammar_demo(_handler: AppHandler, _query: str) -> dict[str, Any]:
    return build_visualization_result(
        AMBIGUOUS_GRAMMAR, AMBIGUOUS_SENTENCE, max_trees=6
    )


@get_route("/api/presets")
def presets(_handler: AppHandler, _query: str) -> dict[str, Any]:
    return {
        "mini_c_grammar": MINI_C_GRAMMAR,
        "feedback_grammar": FEEDBACK_GRAMMAR,
        "ambiguous_grammar": AMBIGUOUS_GRAMMAR,
        "ambiguous_sentence": AMBIGUOUS_SENTENCE,
        "sample_source": "int x;\nx = 1 + 2 * 3;\nreturn x;",
        "invalid_source": "int x\nx = 1 + ;\nreturn x;",
        "semantic_source": "int x;\nint x;\ny = 1;\nreturn x;",
        "student_source": "int x;\nx = 1 + 2;\nreturn x;",
        "reference_source": "int x;\nx = 1 + 2 * 3;\nreturn x;",
        "llm_mode": "offline-mock" if LLM.mock else "real-api",
        "llm_model": "offline-mock" if LLM.mock else LLM.model,
        "llm_status_label": "离线Mock" if LLM.mock else f"{LLM.model} 已接入",
    }


@get_route("/api/history")
def history(_handler: AppHandler, query: str) -> list[dict[str, Any]]:
    limit = int(parse_qs(query).get("limit", ["20"])[0])
    return REPOSITORY.recent(limit)


@post_route("/api/lexer")
def legacy_lexer(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    source = str(payload.get("expression", payload.get("source", "")))
    return {"expression": source, "tokens": tokenize_legacy(source)}


@post_route("/api/dfa_lexer")
def dfa_lexer(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    source = str(payload.get("expression", payload.get("source", "")))
    result = lexical_analyze(source).to_dict()
    result["run_id"] = REPOSITORY.save("lexer", source, result)
    return result


@post_route("/api/classify")
def classify(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    return classify_grammar(str(payload.get("grammar", "")))


@post_route("/api/grammar/analyze")
def grammar_analyze(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    return build_visualization_result(
        str(payload.get("grammar", "")),
        str(payload.get("sentence", "")),
        max_trees=int(payload.get("max_trees", 8)),
    )


@post_route("/api/handle")
def handle_analyze(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    return analyze_handle_process(
        str(payload.get("grammar", "")),
        str(payload.get("sentence", "")),
        max_trees=int(payload.get("max_trees", 5)),
    )


@post_route("/api/grammar/form")
def grammar_form(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    grammar = load_grammar(str(payload.get("grammar", "")))
    symbols = [
        symbol
        for symbol in str(payload.get("form", "")).strip().split()
        if symbol
    ]
    return analyze_form(
        grammar,
        symbols,
        max_steps=int(payload.get("max_steps", 12)),
    )


@post_route("/api/ll1/analyze")
def ll1_analyze(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    grammar_text = str(payload.get("grammar", MINI_C_GRAMMAR))
    grammar = load_grammar(grammar_text)
    result = build_ll1_analysis(grammar).to_dict()
    result["grammar"] = grammar.to_dict()
    return result


@post_route("/api/parser/analyze")
def parser_analyze(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    source = str(payload.get("source", ""))
    grammar_text = str(payload.get("grammar", MINI_C_GRAMMAR))
    lexer_result = lexical_analyze(source)
    grammar = load_grammar(grammar_text)
    analysis = build_ll1_analysis(grammar)
    if analysis.conflicts:
        output = {
            "lexer": lexer_result.to_dict(),
            "ll1": analysis.to_dict(),
            "parser": {
                "accepted": False,
                "recovered": False,
                "completed": False,
                "steps": [],
                "errors": [],
                "cst": None,
            },
            "parser_blocked": "文法存在LL(1)冲突，已停止确定性预测分析。",
        }
        output["run_id"] = REPOSITORY.save("parser-conflict", source, output)
        return output
    parse_result = PredictiveParser(grammar, analysis).parse(
        lexer_result.tokens,
        recover=bool(payload.get("recover", True)),
    )
    output: dict[str, Any] = {
        "lexer": lexer_result.to_dict(),
        "ll1": analysis.to_dict(),
        "parser": parse_result.to_dict(),
    }
    if parse_result.errors:
        output["diagnosis"] = DIAGNOSIS.diagnose(
            source, parse_result.errors[0], use_llm=bool(payload.get("use_llm", True))
        ).to_dict()
    if parse_result.accepted and not lexer_result.errors:
        try:
            ast = MiniCParser.parse_source(source)
            output["ast"] = ast.to_dict()
            output["ast_text"] = ast.pretty()
            output["semantic"] = analyze_semantics(ast)
        except ValueError as exc:
            output["ast_error"] = str(exc)
    output["run_id"] = REPOSITORY.save("parser", source, output)
    return output


@post_route("/api/full-analysis")
def full_analysis(handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    source = str(payload.get("source", ""))
    output = parser_analyze(handler, payload)
    output["workflow"] = {
        "base_chain": ["lexer", "ll1", "parser", "ast", "semantic"],
        "ai_branches": ["diagnosis", "llm_feedback", "constrained_feedback", "ast_score"],
    }

    output["llm_feedback"] = _safe_branch(
        lambda: llm_evaluate(handler, {"source": source})
    )

    constrained_prompt = _feedback_prompt_for_source(source)
    output["constrained_feedback"] = _safe_branch(
        lambda: llm_constrained(
            handler,
            {
                "prompt": constrained_prompt,
                "demonstrate_rejection": True,
            },
        )
    )

    reference_source = str(payload.get("reference_source", "")).strip()
    if reference_source and output.get("ast"):
        output["ast_score"] = _safe_branch(
            lambda: ast_compare(
                handler,
                {
                    "student_source": source,
                    "reference_source": reference_source,
                    "normalize_identifiers": bool(payload.get("normalize_identifiers", False)),
                    "normalize_numbers": bool(payload.get("normalize_numbers", False)),
                },
            )
        )
    else:
        output["ast_score"] = {
            "skipped": True,
            "reason": "未提供参考答案或学生代码未生成 AST。",
        }

    output["run_id"] = REPOSITORY.save("full-analysis", source, output)
    return output


def _safe_branch(factory: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    try:
        return factory()
    except Exception as exc:
        return {
            "error": str(exc),
            "error_type": type(exc).__name__,
        }


def _feedback_prompt_for_source(source: str) -> str:
    return "\n".join(
        [
            "请对下面 Mini-C 学生代码生成符合 FEEDBACK 文法的结构化批改结果。",
            "要求包含 SCORE、LEVEL、COMMENT 和 ERRORS；不要输出 Markdown 或解释性前后缀。",
            "代码：",
            source,
        ]
    )


@post_route("/api/ast/compare")
def ast_compare(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    student_source = str(payload.get("student_source", ""))
    reference_source = str(payload.get("reference_source", ""))
    student = MiniCParser.parse_source(student_source)
    reference = MiniCParser.parse_source(reference_source)
    normalized_student = normalize_ast(
        student,
        normalize_identifiers=bool(payload.get("normalize_identifiers", False)),
        normalize_numbers=bool(payload.get("normalize_numbers", False)),
    )
    normalized_reference = normalize_ast(
        reference,
        normalize_identifiers=bool(payload.get("normalize_identifiers", False)),
        normalize_numbers=bool(payload.get("normalize_numbers", False)),
    )
    comparison = compare_ast(normalized_student, normalized_reference)
    result = {
        "student_ast": normalized_student.to_dict(),
        "student_text": normalized_student.pretty(),
        "reference_ast": normalized_reference.to_dict(),
        "reference_text": normalized_reference.pretty(),
        **comparison.to_dict(),
    }
    result["run_id"] = REPOSITORY.save(
        "ast-similarity",
        json.dumps(
            {"student": student_source, "reference": reference_source},
            ensure_ascii=False,
        ),
        result,
    )
    return result


@post_route("/api/semantic/analyze")
def semantic_analyze(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    source = str(payload.get("source", ""))
    ast = MiniCParser.parse_source(source)
    return {"ast": ast.to_dict(), "semantic": analyze_semantics(ast)}


@post_route("/api/llm/evaluate")
def llm_evaluate(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    code = str(payload.get("source", payload.get("code", "")))
    prompt = (
        "请批改下面 Mini-C 代码。你只能输出一段合法 FEEDBACK，不能输出 Markdown，"
        "不能输出解释性前后缀。\n\n"
        "必须严格使用以下格式：\n"
        "FEEDBACK {\n"
        "  SCORE: 80;\n"
        "  LEVEL: medium;\n"
        "  COMMENT {\n"
        "    TEXT: \"总体评价\";\n"
        "    SUGGESTION: \"修改建议\";\n"
        "  }\n"
        "  ERRORS [\n"
        "    ERROR(line:1, type:syntax, msg:\"错误说明\");\n"
        "  ]\n"
        "}\n\n"
        "约束：SCORE 必须是 0 到 100 的整数；LEVEL 只能是 easy、medium、hard；"
        "ERROR.type 只能是 runtime、logic、style、syntax；如果没有错误，输出 ERRORS [ ]。"
        "\n\n代码：\n" + code
    )
    raw = LLM.complete(
        [
            {"role": "system", "content": "你是编程课AI助教。只输出合法 FEEDBACK 文法文本。"},
            {"role": "user", "content": prompt},
        ]
    )
    repaired = REPAIR.repair(raw, original_prompt=prompt)
    result = {"raw_output": raw, "repair": repaired.to_dict()}
    result["run_id"] = REPOSITORY.save("llm-evaluate", code, result)
    return result


def _fallback_feedback() -> str:
    return (
        'FEEDBACK { SCORE: 70; LEVEL: medium; COMMENT { '
        'TEXT: "系统已生成结构化批改反馈。"; '
        'SUGGESTION: "请检查代码结构、变量声明和边界情况后重新运行。"; '
        '} ERRORS [ ] }'
    )


def _build_constrained_feedback_target(task_prompt: str) -> tuple[str, str, dict[str, Any] | None]:
    if LLM.mock:
        target = (
            'FEEDBACK { SCORE: 88; LEVEL: medium; COMMENT { '
            'TEXT: "结构完整"; SUGGESTION: "补充边界测试"; } '
            'ERRORS [ ERROR(line:3, type:logic, msg:"边界条件遗漏"); ] }'
        )
        return target, target, None

    raw = LLM.complete(
        [
            {"role": "system", "content": "你是编程课AI助教。只输出合法 FEEDBACK 文法文本。"},
            {
                "role": "user",
                "content": (
                    f"{task_prompt}\n\n"
                    "只输出 FEEDBACK 文法文本，不要输出 Markdown、JSON 或解释性前后缀。"
                ),
            },
        ],
        temperature=0.1,
    )
    repaired = REPAIR.repair(raw, original_prompt=task_prompt)
    target = repaired.text if repaired.success else _fallback_feedback()
    try:
        parse_feedback(target)
    except Exception:
        target = _fallback_feedback()
    return target, raw, repaired.to_dict()


@post_route("/api/llm/constrained")
def llm_constrained(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    prompt = str(payload.get("prompt", "生成一条合法的编程作业反馈"))
    grammar = load_grammar(FEEDBACK_GRAMMAR)
    target, raw_output, repair = _build_constrained_feedback_target(prompt)
    invalid = (
        {4: Candidate("number", "999")}
        if bool(payload.get("demonstrate_rejection", True))
        else {}
    )
    provider = ScriptedCandidateProvider(target, invalid)
    result = GrammarConstrainedGenerator(grammar, provider).generate(prompt).to_dict()
    if result["accepted"]:
        result["parsed"] = feedback_ast_to_dict(parse_feedback(result["text"]))
    result["mode"] = "offline-scripted" if LLM.mock else "api-plan-controlled-token"
    result["raw_output"] = raw_output
    result["repair"] = repair
    result["run_id"] = REPOSITORY.save("llm-constrained", prompt, result)
    return result


@post_route("/api/llm/repair")
def llm_repair(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    raw = str(payload.get("raw_output", ""))
    result = REPAIR.repair(
        raw,
        original_prompt=str(payload.get("prompt", "")),
    ).to_dict()
    result["run_id"] = REPOSITORY.save("llm-repair", raw, result)
    return result


@post_route("/api/diagnosis/compare")
def diagnosis_compare(_handler: AppHandler, payload: dict[str, Any]) -> dict[str, Any]:
    source = str(payload.get("source", ""))
    grammar = load_grammar(str(payload.get("grammar", MINI_C_GRAMMAR)))
    analysis = build_ll1_analysis(grammar)
    result = PredictiveParser(grammar, analysis).parse(
        lexical_analyze(source).tokens,
        recover=True,
    )
    if not result.errors:
        return {"has_error": False, "message": "输入未检测到语法错误"}
    error = result.errors[0]
    structured = DIAGNOSIS.diagnose(source, error, use_llm=True).to_dict()
    direct_prompt = "请直接诊断下面代码中的语法错误：\n" + source
    direct = LLM.complete(
        [
            {"role": "system", "content": "你是编译原理助教。"},
            {"role": "user", "content": direct_prompt},
        ]
    )
    return {
        "has_error": True,
        "parser_error": error.to_dict(),
        "direct_llm": direct,
        "structured_diagnosis": structured,
    }


def run_server(host: str = HOST, port: int = PORT) -> None:
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"GrammarTutor running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
