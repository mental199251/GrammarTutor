from __future__ import annotations

from enum import Enum

from .models import LexerResult, LexerStep, Token


KEYWORDS = {
    "if",
    "else",
    "while",
    "for",
    "return",
    "int",
    "float",
    "double",
    "char",
    "void",
    "break",
    "continue",
    "struct",
}

DOUBLE_OPERATORS = {
    "==",
    "!=",
    "<=",
    ">=",
    "&&",
    "||",
    "++",
    "--",
    "+=",
    "-=",
    "*=",
    "/=",
}
OPERATOR_CHARS = set("+-*/%<>!&|=")
DELIMITERS = set("(){}[],;:")


class State(str, Enum):
    START = "START"
    ID = "IN_ID"
    INT = "IN_INT"
    FLOAT_DOT = "IN_FLOAT_DOT"
    FLOAT = "IN_FLOAT_FRAC"
    FLOAT_ERROR = "IN_FLOAT_ERR"
    STRING = "IN_STRING"
    COMMENT = "IN_COMMENT"


def _char_class(ch: str) -> str:
    if ch == "":
        return "EOF"
    if ch.isspace():
        return "SPACE"
    if ch.isalpha() or ch == "_":
        return "LETTER"
    if ch.isdigit():
        return "DIGIT"
    if ch == ".":
        return "DOT"
    if ch == '"':
        return "QUOTE"
    if ch in OPERATOR_CHARS:
        return "OPERATOR"
    if ch in DELIMITERS:
        return "DELIMITER"
    return "OTHER"


def _terminal(token_type: str, lexeme: str) -> str:
    if token_type == "ID":
        return "id"
    if token_type in {"INT", "FLOAT"}:
        return "num"
    if token_type == "STRING":
        return "string"
    if token_type == "EOF":
        return "$"
    return lexeme


def analyze(source: str) -> LexerResult:
    tokens: list[Token] = []
    steps: list[LexerStep] = []
    text = str(source)
    n = len(text)
    i = 0
    line = 1
    column = 1

    def record(
        index: int,
        state: State,
        char: str,
        next_state: State,
        action: str,
    ) -> None:
        steps.append(
            LexerStep(
                index=index,
                state=state.value,
                char=char,
                char_class=_char_class(char),
                next_state=next_state.value,
                action=action,
            )
        )

    def add(
        token_type: str,
        lexeme: str,
        start: int,
        end: int,
        token_line: int,
        token_column: int,
        *,
        valid: bool = True,
        message: str = "",
    ) -> None:
        tokens.append(
            Token(
                type=token_type,
                lexeme=lexeme,
                terminal=_terminal(token_type, lexeme),
                start=start,
                end=end,
                line=token_line,
                column=token_column,
                valid=valid,
                message=message,
            )
        )

    while i < n:
        ch = text[i]
        if ch.isspace():
            record(i, State.START, ch, State.START, "skip whitespace")
            if ch == "\n":
                line += 1
                column = 1
            else:
                column += 1
            i += 1
            continue

        start = i
        token_line = line
        token_column = column

        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            record(i, State.START, "//", State.COMMENT, "enter line comment")
            i += 2
            column += 2
            while i < n and text[i] != "\n":
                record(i, State.COMMENT, text[i], State.COMMENT, "consume comment")
                i += 1
                column += 1
            continue

        if ch.isalpha() or ch == "_":
            record(i, State.START, ch, State.ID, "start identifier")
            i += 1
            column += 1
            while i < n and (text[i].isalnum() or text[i] == "_"):
                record(i, State.ID, text[i], State.ID, "extend identifier")
                i += 1
                column += 1
            value = text[start:i]
            token_type = "KEYWORD" if value in KEYWORDS else "ID"
            add(token_type, value, start, i, token_line, token_column)
            record(i, State.ID, text[i] if i < n else "", State.START, f"emit {token_type}")
            continue

        if ch.isdigit():
            state = State.INT
            record(i, State.START, ch, state, "start number")
            i += 1
            column += 1
            while i < n and text[i].isdigit():
                record(i, state, text[i], state, "extend integer")
                i += 1
                column += 1
            if i < n and text[i] == ".":
                state = State.FLOAT_DOT
                record(i, State.INT, ".", state, "read decimal point")
                i += 1
                column += 1
                if i < n and text[i].isdigit():
                    state = State.FLOAT
                    while i < n and text[i].isdigit():
                        record(i, state, text[i], state, "extend fraction")
                        i += 1
                        column += 1
                    if i < n and text[i] == ".":
                        state = State.FLOAT_ERROR
                        while i < n and (text[i].isdigit() or text[i] == "."):
                            record(i, state, text[i], state, "consume malformed number")
                            i += 1
                            column += 1
                elif i < n and text[i] == ".":
                    state = State.FLOAT_ERROR
                    while i < n and (text[i].isdigit() or text[i] == "."):
                        record(i, state, text[i], state, "consume malformed number")
                        i += 1
                        column += 1
                value = text[start:i]
                if state is State.FLOAT:
                    add("FLOAT", value, start, i, token_line, token_column)
                elif state is State.FLOAT_DOT:
                    add(
                        "ERROR",
                        value,
                        start,
                        i,
                        token_line,
                        token_column,
                        valid=False,
                        message=f"非法数字 '{value}'：小数点后缺少数字",
                    )
                else:
                    add(
                        "ERROR",
                        value,
                        start,
                        i,
                        token_line,
                        token_column,
                        valid=False,
                        message=f"非法数字 '{value}'：包含多个小数点",
                    )
            else:
                add("INT", text[start:i], start, i, token_line, token_column)
            record(i, state, text[i] if i < n else "", State.START, "emit number")
            continue

        if ch == '"':
            record(i, State.START, ch, State.STRING, "start string")
            i += 1
            column += 1
            escaped = False
            closed = False
            while i < n:
                cur = text[i]
                if escaped:
                    escaped = False
                elif cur == "\\":
                    escaped = True
                elif cur == '"':
                    i += 1
                    column += 1
                    closed = True
                    break
                if cur == "\n":
                    line += 1
                    column = 1
                else:
                    column += 1
                record(i, State.STRING, cur, State.STRING, "consume string")
                i += 1
            value = text[start:i]
            if closed:
                add("STRING", value, start, i, token_line, token_column)
            else:
                add(
                    "ERROR",
                    value,
                    start,
                    i,
                    token_line,
                    token_column,
                    valid=False,
                    message="字符串缺少结束引号",
                )
            continue

        if ch in OPERATOR_CHARS:
            candidate = text[i : i + 2]
            value = candidate if candidate in DOUBLE_OPERATORS else ch
            token_type = "ASSIGN" if value == "=" else "OPERATOR"
            add(token_type, value, i, i + len(value), line, column)
            record(i, State.START, value, State.START, f"emit {token_type}")
            i += len(value)
            column += len(value)
            continue

        if ch in DELIMITERS:
            add("DELIMITER", ch, i, i + 1, line, column)
            record(i, State.START, ch, State.START, "emit delimiter")
            i += 1
            column += 1
            continue

        add(
            "ERROR",
            ch,
            i,
            i + 1,
            line,
            column,
            valid=False,
            message=f"非法字符 '{ch}'",
        )
        record(i, State.START, ch, State.START, "emit lexical error")
        i += 1
        column += 1

    errors = [token for token in tokens if not token.valid]
    return LexerResult(source=text, tokens=tokens, errors=errors, steps=steps)


def tokenize(source: str) -> list[dict]:
    """Compatibility API used by assignment five."""
    return [token.to_dict() for token in analyze(source).tokens]
