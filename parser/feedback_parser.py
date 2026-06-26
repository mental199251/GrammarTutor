from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .ast import ASTNode


KEYWORDS = {
    "FEEDBACK",
    "SCORE",
    "LEVEL",
    "COMMENT",
    "TEXT",
    "SUGGESTION",
    "ERRORS",
    "ERROR",
    "line",
    "type",
    "msg",
    "easy",
    "medium",
    "hard",
    "runtime",
    "logic",
    "style",
    "syntax",
}
SYMBOLS = {
    "{": "LBRACE",
    "}": "RBRACE",
    "[": "LBRACKET",
    "]": "RBRACKET",
    "(": "LPAREN",
    ")": "RPAREN",
    ":": "COLON",
    ";": "SEMICOLON",
    ",": "COMMA",
}


@dataclass(frozen=True)
class FeedbackToken:
    type: str
    lexeme: Any
    line: int
    column: int
    position: int
    terminal: str


class FeedbackLexError(ValueError):
    pass


class FeedbackParseError(ValueError):
    def __init__(self, token: FeedbackToken, expected: list[str] | str, message: str = ""):
        self.token = token
        self.expected = [expected] if isinstance(expected, str) else expected
        self.message = message or (
            f"期望 {', '.join(self.expected)}，实际为 {token.type}({token.lexeme!r})"
        )
        super().__init__(
            f"第{token.line}行第{token.column}列，Token #{token.position}：{self.message}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "position": self.token.position,
            "line": self.token.line,
            "column": self.token.column,
            "actual_token": self.token.terminal,
            "actual_lexeme": self.token.lexeme,
            "expected_tokens": self.expected,
            "message": self.message,
        }


def tokenize_feedback(source: str) -> list[FeedbackToken]:
    tokens: list[FeedbackToken] = []
    index = 0
    line = 1
    column = 1

    def add(token_type: str, lexeme: Any, token_line: int, token_column: int, terminal: str) -> None:
        tokens.append(
            FeedbackToken(
                token_type,
                lexeme,
                token_line,
                token_column,
                len(tokens),
                terminal,
            )
        )

    while index < len(source):
        char = source[index]
        if char in " \t\r":
            index += 1
            column += 1
            continue
        if char == "\n":
            index += 1
            line += 1
            column = 1
            continue
        if char == "/" and index + 1 < len(source) and source[index + 1] == "/":
            index += 2
            column += 2
            while index < len(source) and source[index] != "\n":
                index += 1
                column += 1
            continue

        token_line, token_column = line, column
        if char in SYMBOLS:
            add(SYMBOLS[char], char, token_line, token_column, char)
            index += 1
            column += 1
            continue

        if char == '"':
            index += 1
            column += 1
            chars: list[str] = []
            while index < len(source):
                current = source[index]
                if current == '"':
                    index += 1
                    column += 1
                    add("STRING", "".join(chars), token_line, token_column, "string")
                    break
                if current == "\\":
                    if index + 1 >= len(source):
                        raise FeedbackLexError(f"第{line}行第{column}列转义字符不完整")
                    escaped = source[index + 1]
                    chars.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(escaped, escaped))
                    index += 2
                    column += 2
                    continue
                chars.append(current)
                if current == "\n":
                    line += 1
                    column = 1
                else:
                    column += 1
                index += 1
            else:
                raise FeedbackLexError(f"第{token_line}行第{token_column}列字符串未闭合")
            continue

        if char.isdigit():
            end = index + 1
            while end < len(source) and source[end].isdigit():
                end += 1
            value = int(source[index:end])
            add("NUMBER", value, token_line, token_column, "number")
            column += end - index
            index = end
            continue

        if char.isalpha() or char == "_":
            end = index + 1
            while end < len(source) and (source[end].isalnum() or source[end] == "_"):
                end += 1
            word = source[index:end]
            if word in KEYWORDS:
                add("KEYWORD", word, token_line, token_column, word)
            else:
                add("IDENT", word, token_line, token_column, "ident")
            column += end - index
            index = end
            continue
        raise FeedbackLexError(f"第{line}行第{column}列出现非法字符 {char!r}")

    add("EOF", "", line, column, "$")
    return tokens


class FeedbackParser:
    def __init__(self, tokens: list[FeedbackToken]):
        self.tokens = tokens
        self.position = 0

    def parse(self) -> ASTNode:
        self.keyword("FEEDBACK")
        self.consume("LBRACE")
        score = self.parse_score()
        level = self.parse_level()
        comment = self.parse_comment()
        errors = self.parse_errors()
        self.consume("RBRACE")
        self.consume("EOF")
        root = ASTNode("Feedback", children=[score, level, comment, errors])
        validate_feedback_ast(root)
        return root

    def parse_score(self) -> ASTNode:
        token = self.keyword("SCORE")
        self.consume("COLON")
        value = self.consume("NUMBER").lexeme
        self.consume("SEMICOLON")
        return ASTNode("Field", {"name": "SCORE", "value": value}, line=token.line, column=token.column)

    def parse_level(self) -> ASTNode:
        token = self.keyword("LEVEL")
        self.consume("COLON")
        value = self.consume_word().lexeme
        self.consume("SEMICOLON")
        return ASTNode("Field", {"name": "LEVEL", "value": value}, line=token.line, column=token.column)

    def parse_comment(self) -> ASTNode:
        token = self.keyword("COMMENT")
        self.consume("LBRACE")
        self.keyword("TEXT")
        self.consume("COLON")
        text = self.consume("STRING").lexeme
        self.consume("SEMICOLON")
        self.keyword("SUGGESTION")
        self.consume("COLON")
        suggestion = self.consume("STRING").lexeme
        self.consume("SEMICOLON")
        self.consume("RBRACE")
        return ASTNode(
            "Comment",
            {"text": text, "suggestion": suggestion},
            [ASTNode("Text", text), ASTNode("Suggestion", suggestion)],
            line=token.line,
            column=token.column,
        )

    def parse_errors(self) -> ASTNode:
        token = self.keyword("ERRORS")
        self.consume("LBRACKET")
        errors = []
        while self.is_keyword("ERROR"):
            errors.append(self.parse_error())
        self.consume("RBRACKET")
        return ASTNode("ErrorList", children=errors, line=token.line, column=token.column)

    def parse_error(self) -> ASTNode:
        token = self.keyword("ERROR")
        self.consume("LPAREN")
        values: dict[str, Any] = {}
        while True:
            name_token = self.consume_word()
            name = str(name_token.lexeme)
            if name not in {"line", "type", "msg"}:
                raise FeedbackParseError(name_token, ["line", "type", "msg"], "未知错误字段")
            if name in values:
                raise FeedbackParseError(name_token, "不重复字段", f"字段 {name} 重复")
            self.consume("COLON")
            if name == "line":
                values[name] = self.consume("NUMBER").lexeme
            elif name == "type":
                values[name] = self.consume_word().lexeme
            else:
                values[name] = self.consume("STRING").lexeme
            if not self.accept("COMMA"):
                break
        missing = [name for name in ("line", "type", "msg") if name not in values]
        if missing:
            raise FeedbackParseError(self.peek(), missing, "缺少错误字段：" + ", ".join(missing))
        self.consume("RPAREN")
        self.consume("SEMICOLON")
        return ASTNode("ErrorItem", values, line=token.line, column=token.column)

    def peek(self) -> FeedbackToken:
        return self.tokens[min(self.position, len(self.tokens) - 1)]

    def consume(self, token_type: str) -> FeedbackToken:
        token = self.peek()
        if token.type != token_type:
            raise FeedbackParseError(token, token_type)
        self.position += 1
        return token

    def accept(self, token_type: str) -> bool:
        if self.peek().type == token_type:
            self.position += 1
            return True
        return False

    def consume_word(self) -> FeedbackToken:
        token = self.peek()
        if token.type not in {"IDENT", "KEYWORD"}:
            raise FeedbackParseError(token, "word")
        self.position += 1
        return token

    def keyword(self, value: str) -> FeedbackToken:
        token = self.peek()
        if token.type != "KEYWORD" or token.lexeme != value:
            raise FeedbackParseError(token, value)
        self.position += 1
        return token

    def is_keyword(self, value: str) -> bool:
        token = self.peek()
        return token.type == "KEYWORD" and token.lexeme == value


def validate_feedback_ast(ast: ASTNode) -> None:
    data = feedback_ast_to_dict(ast)
    score = data["score"]
    if not isinstance(score, int) or not 0 <= score <= 100:
        raise ValueError("SCORE 必须是0到100之间的整数")
    if data["level"] not in {"easy", "medium", "hard"}:
        raise ValueError("LEVEL 必须是 easy、medium 或 hard")
    for error in data["errors"]:
        if error["line"] < 1:
            raise ValueError("ERROR.line 必须大于等于1")
        if error["type"] not in {"runtime", "logic", "style", "syntax"}:
            raise ValueError("ERROR.type 必须是 runtime、logic、style 或 syntax")


def parse_feedback(source: str) -> ASTNode:
    return FeedbackParser(tokenize_feedback(source)).parse()


def feedback_ast_to_dict(ast: ASTNode) -> dict[str, Any]:
    result: dict[str, Any] = {"score": None, "level": None, "comment": {}, "errors": []}
    for child in ast.children:
        if child.node_type == "Field":
            if child.value["name"] == "SCORE":
                result["score"] = child.value["value"]
            else:
                result["level"] = child.value["value"]
        elif child.node_type == "Comment":
            result["comment"] = dict(child.value)
        elif child.node_type == "ErrorList":
            result["errors"] = [dict(item.value) for item in child.children]
    return result


# Compatibility names used by assignment seven.
LexError = FeedbackLexError
ParseError = FeedbackParseError
parse_text = parse_feedback
ast_to_dict = feedback_ast_to_dict
