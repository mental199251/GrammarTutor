from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, List, Optional, Sequence


KEYWORDS = {
    "FEEDBACK",
    "SCORE",
    "LEVEL",
    "COMMENT",
    "TEXT",
    "SUGGESTION",
    "ERRORS",
    "ERROR",
}

SYMBOL_TOKENS = {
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
class Token:
    type: str
    lexeme: Any
    line: int = 1
    column: int = 1
    position: int = 0


class LexError(Exception):
    """Raised when the raw LLM text cannot be tokenized."""


class ParseError(Exception):
    """Raised when the token stream violates the EduAssist grammar."""

    def __init__(self, token: Token, expected: str, message: Optional[str] = None):
        self.token = token
        self.expected = expected
        detail = message or f"expected {expected}, got {token.type}({token.lexeme!r})"
        super().__init__(
            f"ParseError at line {token.line}, column {token.column}, "
            f"token position {token.position}: {detail}"
        )


@dataclass
class ASTNode:
    node_type: str
    value: Any = None
    children: List["ASTNode"] = field(default_factory=list)

    def label(self) -> str:
        if self.node_type == "Field":
            return f"Field({self.value['name']}={self.value['value']})"
        if self.node_type == "Comment":
            return "Comment"
        if self.node_type == "ErrorList":
            return f"ErrorList(count={len(self.children)})"
        if self.node_type == "ErrorItem":
            return (
                "Error("
                f"line={self.value['line']}, "
                f"type={self.value['type']}, "
                f"msg={self.value['msg']!r})"
            )
        if self.value is not None:
            return f"{self.node_type}({self.value!r})"
        return self.node_type

    def pprint(self, indent: int = 0) -> str:
        prefix = "  " * indent
        lines = [prefix + self.label()]
        for child in self.children:
            lines.append(child.pprint(indent + 1))
        return "\n".join(lines)


def tokenize(source: str) -> List[Token]:
    """Tokenize the LLM output language used by EduAssist."""
    tokens: List[Token] = []
    i = 0
    line = 1
    column = 1

    def add(token_type: str, lexeme: Any, start_line: int, start_column: int, start_pos: int) -> None:
        tokens.append(Token(token_type, lexeme, start_line, start_column, start_pos))

    while i < len(source):
        ch = source[i]

        if ch in " \t\r":
            i += 1
            column += 1
            continue

        if ch == "\n":
            i += 1
            line += 1
            column = 1
            continue

        # The assignment examples contain // comments. They are ignored by the lexer.
        if ch == "/" and i + 1 < len(source) and source[i + 1] == "/":
            i += 2
            column += 2
            while i < len(source) and source[i] != "\n":
                i += 1
                column += 1
            continue

        start_line = line
        start_column = column
        start_pos = len(tokens)

        if ch in SYMBOL_TOKENS:
            add(SYMBOL_TOKENS[ch], ch, start_line, start_column, start_pos)
            i += 1
            column += 1
            continue

        if ch == '"':
            i += 1
            column += 1
            chars: List[str] = []
            while i < len(source):
                cur = source[i]
                if cur == '"':
                    i += 1
                    column += 1
                    add("STRING", "".join(chars), start_line, start_column, start_pos)
                    break
                if cur == "\\":
                    if i + 1 >= len(source):
                        raise LexError(f"Unfinished escape at line {line}, column {column}")
                    nxt = source[i + 1]
                    escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
                    chars.append(escapes.get(nxt, nxt))
                    i += 2
                    column += 2
                    continue
                chars.append(cur)
                if cur == "\n":
                    line += 1
                    column = 1
                else:
                    column += 1
                i += 1
            else:
                raise LexError(f"Unterminated string at line {start_line}, column {start_column}")
            continue

        if ch.isdigit():
            j = i
            while j < len(source) and source[j].isdigit():
                j += 1
            number = source[i:j]
            add("NUMBER", int(number), start_line, start_column, start_pos)
            column += j - i
            i = j
            continue

        if ch.isalpha() or ch == "_":
            j = i
            while j < len(source) and (source[j].isalnum() or source[j] == "_"):
                j += 1
            word = source[i:j]
            token_type = "KEYWORD" if word in KEYWORDS else "IDENT"
            add(token_type, word, start_line, start_column, start_pos)
            column += j - i
            i = j
            continue

        raise LexError(f"Unexpected character {ch!r} at line {line}, column {column}")

    tokens.append(Token("EOF", "", line, column, len(tokens)))
    return tokens


def _coerce_token(raw: Any, index: int) -> Token:
    if isinstance(raw, Token):
        return raw
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
        if len(raw) == 2:
            return Token(str(raw[0]), raw[1], position=index)
        if len(raw) == 3:
            return Token(str(raw[0]), raw[1], int(raw[2]), 1, index)
        if len(raw) >= 4:
            return Token(str(raw[0]), raw[1], int(raw[2]), int(raw[3]), index)
    raise TypeError(f"Unsupported token representation at index {index}: {raw!r}")


class EduParser:
    def __init__(self, tokens: Iterable[Any]):
        self.tokens = [_coerce_token(token, idx) for idx, token in enumerate(tokens)]
        if not self.tokens or self.tokens[-1].type != "EOF":
            last = self.tokens[-1] if self.tokens else Token("EOF", "", 1, 1, 0)
            self.tokens.append(Token("EOF", "", last.line, last.column, len(self.tokens)))
        self.pos = 0

    def peek(self, offset: int = 0) -> Token:
        index = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[index]

    def consume(self, expected_type: str, expected_lexeme: Optional[str] = None) -> Token:
        token = self.peek()
        if token.type != expected_type:
            raise ParseError(token, expected_type)
        if expected_lexeme is not None and token.lexeme != expected_lexeme:
            raise ParseError(token, f"{expected_type}({expected_lexeme})")
        self.pos += 1
        return token

    def _accept(self, token_type: str, lexeme: Optional[str] = None) -> Optional[Token]:
        token = self.peek()
        if token.type == token_type and (lexeme is None or token.lexeme == lexeme):
            self.pos += 1
            return token
        return None

    def _consume_keyword(self, keyword: str) -> Token:
        return self.consume("KEYWORD", keyword)

    def _peek_keyword(self, keyword: str) -> bool:
        token = self.peek()
        return token.type == "KEYWORD" and token.lexeme == keyword

    def parse(self) -> ASTNode:
        ast = self.parse_feedback()
        self.consume("EOF")
        return ast

    def parse_feedback(self) -> ASTNode:
        self._consume_keyword("FEEDBACK")
        self.consume("LBRACE")
        fields = self.parse_field_list()
        comment = self.parse_comment_block()
        errors = self.parse_error_list()
        self.consume("RBRACE")
        return ASTNode("Feedback", children=fields.children + [comment, errors])

    def parse_field_list(self) -> ASTNode:
        score = self.parse_field("SCORE")
        level = self.parse_field("LEVEL")
        return ASTNode("FieldList", children=[score, level])

    def parse_field(self, expected_name: Optional[str] = None) -> ASTNode:
        token = self.consume("KEYWORD")
        name = token.lexeme
        if name not in {"SCORE", "LEVEL"}:
            raise ParseError(token, "KEYWORD(SCORE or LEVEL)")
        if expected_name is not None and name != expected_name:
            raise ParseError(token, f"KEYWORD({expected_name})")

        self.consume("COLON")
        if name == "SCORE":
            value = self.consume("NUMBER").lexeme
            # Optional challenge: SCORE may omit the semicolon when LEVEL follows.
            if not self._accept("SEMICOLON"):
                if not self._peek_keyword("LEVEL"):
                    raise ParseError(self.peek(), "SEMICOLON after SCORE")
        else:
            value = self.consume("IDENT").lexeme
            self.consume("SEMICOLON")

        return ASTNode("Field", {"name": name, "value": value})

    def parse_comment_block(self) -> ASTNode:
        self._consume_keyword("COMMENT")
        self.consume("LBRACE")

        self._consume_keyword("TEXT")
        self.consume("COLON")
        text = self.consume("STRING").lexeme
        self.consume("SEMICOLON")

        self._consume_keyword("SUGGESTION")
        self.consume("COLON")
        suggestion = self.consume("STRING").lexeme
        self.consume("SEMICOLON")

        self.consume("RBRACE")
        return ASTNode(
            "Comment",
            {"text": text, "suggestion": suggestion},
            [ASTNode("Text", text), ASTNode("Suggestion", suggestion)],
        )

    def parse_error_list(self) -> ASTNode:
        self._consume_keyword("ERRORS")
        self.consume("LBRACKET")
        errors: List[ASTNode] = []
        while self._peek_keyword("ERROR"):
            errors.append(self.parse_error_item())
        self.consume("RBRACKET")
        return ASTNode("ErrorList", children=errors)

    def parse_error_item(self) -> ASTNode:
        self._consume_keyword("ERROR")
        self.consume("LPAREN")

        values: dict[str, Any] = {}
        if self.peek().type == "RPAREN":
            raise ParseError(self.peek(), "IDENT(line/type/msg)")

        while True:
            name_token = self.consume("IDENT")
            name = name_token.lexeme
            if name not in {"line", "type", "msg"}:
                raise ParseError(name_token, "IDENT(line/type/msg)")
            if name in values:
                raise ParseError(name_token, f"non-duplicate ERROR field, duplicate {name!r}")

            self.consume("COLON")
            if name == "line":
                values[name] = self.consume("NUMBER").lexeme
            elif name == "type":
                values[name] = self.consume("IDENT").lexeme
            else:
                values[name] = self.consume("STRING").lexeme

            if self._accept("COMMA"):
                continue
            break

        missing = [name for name in ("line", "type", "msg") if name not in values]
        if missing:
            raise ParseError(self.peek(), "missing ERROR field(s): " + ", ".join(missing))

        self.consume("RPAREN")
        self.consume("SEMICOLON")
        return ASTNode("ErrorItem", {"line": values["line"], "type": values["type"], "msg": values["msg"]})


def parse_text(source: str) -> ASTNode:
    return EduParser(tokenize(source)).parse()


def ast_to_dict(ast: ASTNode) -> dict[str, Any]:
    if ast.node_type != "Feedback":
        raise ValueError("Expected Feedback AST root")

    result: dict[str, Any] = {"score": None, "level": None, "comment": {}, "errors": []}
    for child in ast.children:
        if child.node_type == "Field":
            if child.value["name"] == "SCORE":
                result["score"] = child.value["value"]
            elif child.value["name"] == "LEVEL":
                result["level"] = child.value["value"]
        elif child.node_type == "Comment":
            result["comment"] = dict(child.value)
        elif child.node_type == "ErrorList":
            result["errors"] = [dict(error.value) for error in child.children]
    return result


SAMPLE_INPUT = """FEEDBACK {
  SCORE: 85;
  LEVEL: medium;
  COMMENT {
    TEXT: "逻辑清晰，但边界处理不足";
    SUGGESTION: "增加空指针检查";
  }
  ERRORS [
    ERROR(line:12, type:runtime, msg:"NullPointerException");
    ERROR(line:27, type:logic, msg:"边界条件错误");
  ]
}"""


if __name__ == "__main__":
    import json

    tree = parse_text(SAMPLE_INPUT)
    print(tree.pprint())
    print(json.dumps(ast_to_dict(tree), ensure_ascii=False, indent=2))
