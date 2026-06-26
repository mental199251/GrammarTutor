from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

from grammar.models import ENDMARK, Grammar, ParseNode
from lexer.models import Token

from .ll1_table import LL1Analysis, build_ll1_analysis


@dataclass
class ParseStep:
    index: int
    stack: list[str]
    remaining_input: list[str]
    action: str
    production_id: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParseErrorInfo:
    position: int
    line: int
    column: int
    actual_token: str
    actual_lexeme: str
    expected_tokens: list[str]
    parser_context: str
    stack_snapshot: list[str]
    sync_symbol: str | None
    skipped_tokens: list[str]
    recovery_action: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParseResult:
    accepted: bool
    recovered: bool
    completed: bool = False
    steps: list[ParseStep] = field(default_factory=list)
    errors: list[ParseErrorInfo] = field(default_factory=list)
    cst: ParseNode | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "recovered": self.recovered,
            "completed": self.completed,
            "steps": [step.to_dict() for step in self.steps],
            "errors": [error.to_dict() for error in self.errors],
            "cst": self.cst.to_dict() if self.cst else None,
        }


class PredictiveParser:
    def __init__(self, grammar: Grammar, analysis: LL1Analysis | None = None):
        self.grammar = grammar
        self.analysis = analysis or build_ll1_analysis(grammar)
        if self.analysis.conflicts:
            raise ValueError("文法存在LL(1)冲突，不能执行确定性预测分析")

    def parse(
        self,
        tokens: Iterable[Token | str],
        *,
        recover: bool = True,
        max_errors: int = 20,
    ) -> ParseResult:
        normalized = _normalize_tokens(tokens)
        eof_item = _eof_item_from_tokens(normalized)
        terminals = [item["terminal"] for item in normalized] + [ENDMARK]
        root = ParseNode(self.grammar.start_symbol)
        stack: list[tuple[str, ParseNode | None]] = [
            (ENDMARK, None),
            (self.grammar.start_symbol, root),
        ]
        position = 0
        steps: list[ParseStep] = []
        errors: list[ParseErrorInfo] = []
        step_index = 1

        while stack and step_index <= 10000:
            symbol, node = stack[-1]
            lookahead = terminals[min(position, len(terminals) - 1)]
            remaining = terminals[position:]
            snapshot = [item[0] for item in stack]

            if symbol == ENDMARK and lookahead == ENDMARK:
                stack.pop()
                steps.append(ParseStep(step_index, snapshot, remaining, "accept"))
                break

            if symbol in self.grammar.terminals or symbol == ENDMARK:
                if symbol == lookahead:
                    stack.pop()
                    if node is not None and position < len(normalized):
                        node.token = normalized[position]["lexeme"]
                    position += 1
                    steps.append(
                        ParseStep(step_index, snapshot, remaining, f"match {symbol}")
                    )
                else:
                    error = self._terminal_error(
                        normalized, position, symbol, lookahead, snapshot, eof_item
                    )
                    errors.append(error)
                    steps.append(
                        ParseStep(
                            step_index,
                            snapshot,
                            remaining,
                            f"recover: insert missing {symbol}",
                        )
                    )
                    if not recover or len(errors) >= max_errors:
                        return ParseResult(False, bool(errors), False, steps, errors, root)
                    stack.pop()
                step_index += 1
                continue

            production = self.analysis.table.lookup(symbol, lookahead)
            if production is not None:
                stack.pop()
                children = [ParseNode(rhs_symbol) for rhs_symbol in production.rhs]
                if node is not None:
                    node.children = children
                for rhs_symbol, child in reversed(list(zip(production.rhs, children))):
                    stack.append((rhs_symbol, child))
                action = f"expand {production.text()}"
                steps.append(
                    ParseStep(step_index, snapshot, remaining, action, production.id)
                )
                step_index += 1
                continue

            expected = sorted(self.analysis.table.allowed_tokens(symbol))
            follow = self.analysis.sets.follow[symbol]
            error_position = position
            original_item = (
                normalized[position]
                if position < len(normalized)
                else eof_item
            )
            if lookahead in follow or lookahead == ENDMARK:
                stack.pop()
                action = f"sync-pop {symbol}"
                sync_symbol = lookahead
                skipped: list[str] = []
            else:
                skipped = []
                sync_set = set(expected) | set(follow) | {";", "}", ")", ENDMARK}
                while terminals[position] not in sync_set:
                    skipped.append(terminals[position])
                    position += 1
                if not skipped and terminals[position] != ENDMARK:
                    skipped.append(terminals[position])
                    position += 1
                action = "skip input token(s)"
                sync_symbol = terminals[min(position, len(terminals) - 1)]

            errors.append(
                ParseErrorInfo(
                    position=error_position,
                    line=int(original_item["line"]),
                    column=int(original_item["column"]),
                    actual_token=lookahead,
                    actual_lexeme=str(original_item["lexeme"]),
                    expected_tokens=expected,
                    parser_context=symbol,
                    stack_snapshot=snapshot,
                    sync_symbol=sync_symbol,
                    skipped_tokens=skipped,
                    recovery_action=action,
                    message=f"在 {symbol} 处遇到 {lookahead}，期望 {', '.join(expected) or '可同步符号'}",
                )
            )
            steps.append(
                ParseStep(step_index, snapshot, remaining, f"recover: {action}")
            )
            if not recover or len(errors) >= max_errors:
                return ParseResult(False, bool(errors), False, steps, errors, root)
            step_index += 1

        completed = not stack and position == len(terminals) - 1
        accepted = completed and not errors
        return ParseResult(accepted, bool(errors), completed, steps, errors, root)

    def _terminal_error(
        self,
        tokens: list[dict[str, Any]],
        position: int,
        expected: str,
        actual: str,
        stack: list[str],
        eof_item: dict[str, Any],
    ) -> ParseErrorInfo:
        item = tokens[position] if position < len(tokens) else eof_item
        return ParseErrorInfo(
            position=position,
            line=int(item["line"]),
            column=int(item["column"]),
            actual_token=actual,
            actual_lexeme=str(item["lexeme"]),
            expected_tokens=[expected],
            parser_context=expected,
            stack_snapshot=stack,
            sync_symbol=actual,
            skipped_tokens=[],
            recovery_action=f"insert missing {expected}",
            message=f"缺少终结符 {expected}，实际读到 {actual}",
        )


class LL1Machine:
    """Stateful LL(1) recognizer used by grammar-constrained generation."""

    def __init__(self, grammar: Grammar, analysis: LL1Analysis | None = None):
        self.grammar = grammar
        self.analysis = analysis or build_ll1_analysis(grammar)
        if self.analysis.conflicts:
            raise ValueError("文法存在LL(1)冲突")
        self.stack: list[str] = [ENDMARK, grammar.start_symbol]
        self.finished = False
        self.history: list[dict[str, Any]] = []

    def expected_tokens(self) -> set[str]:
        self._expand_epsilon_prefix()
        top = self.stack[-1]
        if top in self.grammar.terminals or top == ENDMARK:
            return {top}
        return self.analysis.table.allowed_tokens(top)

    def accept_token(self, terminal: str) -> bool:
        before = list(self.stack)
        while True:
            top = self.stack[-1]
            if top in self.grammar.terminals or top == ENDMARK:
                accepted = top == terminal
                if accepted:
                    self.stack.pop()
                    if terminal == ENDMARK:
                        self.finished = True
                self.history.append(
                    {
                        "stack_before": before,
                        "candidate": terminal,
                        "accepted": accepted,
                        "stack_after": list(self.stack),
                    }
                )
                return accepted
            production = self.analysis.table.lookup(top, terminal)
            if production is None:
                self.history.append(
                    {
                        "stack_before": before,
                        "candidate": terminal,
                        "accepted": False,
                        "stack_after": list(self.stack),
                    }
                )
                return False
            self.stack.pop()
            self.stack.extend(reversed(production.rhs))

    def _expand_epsilon_prefix(self) -> None:
        # Epsilon productions are selected using the end marker when no ordinary
        # terminal can continue. Actual selection still happens in accept_token.
        if not self.stack:
            self.finished = True


def _normalize_tokens(tokens: Iterable[Token | str]) -> list[dict[str, Any]]:
    output = []
    for position, token in enumerate(tokens):
        if isinstance(token, Token):
            if not token.valid:
                continue
            output.append(
                {
                    "terminal": token.terminal,
                    "lexeme": token.lexeme,
                    "line": token.line,
                    "column": token.column,
                }
            )
        else:
            output.append(
                {
                    "terminal": str(token),
                    "lexeme": str(token),
                    "line": 1,
                    "column": position + 1,
                }
            )
    return output


def _eof_item_from_tokens(tokens: list[dict[str, Any]]) -> dict[str, Any]:
    if not tokens:
        return {
            "terminal": ENDMARK,
            "lexeme": "",
            "line": 1,
            "column": 1,
        }
    last = tokens[-1]
    return {
        "terminal": ENDMARK,
        "lexeme": "",
        "line": int(last["line"]),
        "column": int(last["column"]) + max(len(str(last["lexeme"])), 1),
    }
