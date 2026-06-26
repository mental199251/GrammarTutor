from __future__ import annotations

from typing import Any

from .loader import load_grammar
from .models import Grammar, Production


def classify_grammar(grammar_or_text: Grammar | str) -> dict[str, Any]:
    grammar = load_grammar(grammar_or_text) if isinstance(grammar_or_text, str) else grammar_or_text
    start_on_rhs = any(
        grammar.start_symbol in production.rhs for production in grammar.productions
    )

    type0_errors: list[str] = []
    type1_errors: list[str] = []
    type2_errors: list[str] = []
    type3_errors: list[str] = []
    directions: set[str] = set()

    for production in grammar.productions:
        if not production.lhs or not any(
            symbol in grammar.nonterminals for symbol in production.lhs
        ):
            type0_errors.append(f"左部不含非终结符：{production.text()}")

        epsilon_exception = (
            production.lhs == (grammar.start_symbol,)
            and not production.rhs
            and not start_on_rhs
        )
        if len(production.rhs) < len(production.lhs) and not epsilon_exception:
            type1_errors.append(f"不满足非收缩条件：{production.text()}")

        if not (
            len(production.lhs) == 1
            and production.lhs[0] in grammar.nonterminals
        ):
            type2_errors.append(f"左部不是单个非终结符：{production.text()}")

    is_type0 = not type0_errors
    is_type1 = is_type0 and not type1_errors
    is_type2 = is_type0 and not type2_errors

    if is_type2:
        for production in grammar.productions:
            error = _regular_error(production, grammar, start_on_rhs, directions)
            if error:
                type3_errors.append(error)
        if len(directions) > 1:
            type3_errors.append("同时出现左线性和右线性产生式")
    else:
        type3_errors.append("不满足2型文法前提")

    is_type3 = is_type2 and not type3_errors
    if is_type3:
        grammar_type = "3型文法"
        reason = "所有产生式满足方向一致的正规文法形式。"
    elif is_type2:
        grammar_type = "2型文法"
        reason = "产生式左部均为单个非终结符，但不满足正规文法限制。"
    elif is_type1:
        grammar_type = "1型文法"
        reason = "满足非收缩条件，但不满足上下文无关文法限制。"
    elif is_type0:
        grammar_type = "0型文法"
        reason = "产生式左部至少包含一个非终结符。"
    else:
        grammar_type = "非乔姆斯基层次文法"
        reason = "存在左部不含非终结符的产生式。"

    direction = next(iter(directions), "none") if len(directions) <= 1 else "mixed"
    return {
        "type": grammar_type,
        "reason": reason,
        "details": {
            "start_symbol": grammar.start_symbol,
            "production_count": len(grammar.productions),
            "non_terminal_count": len(grammar.nonterminals),
            "terminal_count": len(grammar.terminals),
            "is_type_0": is_type0,
            "is_type_1": is_type1,
            "is_type_2": is_type2,
            "is_type_3": is_type3,
            "linear_direction": direction,
            "violations": {
                "type_0": type0_errors,
                "type_1": type1_errors,
                "type_2": type2_errors,
                "type_3": type3_errors,
            },
        },
    }


def _regular_error(
    production: Production,
    grammar: Grammar,
    start_on_rhs: bool,
    directions: set[str],
) -> str:
    rhs = production.rhs
    if not rhs:
        if production.lhs == (grammar.start_symbol,) and not start_on_rhs:
            return ""
        return f"非法ε产生式：{production.text()}"
    if len(rhs) == 1 and rhs[0] in grammar.terminals:
        return ""
    if len(rhs) == 2:
        if rhs[0] in grammar.terminals and rhs[1] in grammar.nonterminals:
            directions.add("right")
            return ""
        if rhs[0] in grammar.nonterminals and rhs[1] in grammar.terminals:
            directions.add("left")
            return ""
    return f"不满足线性形式：{production.text()}"


class GrammarClassifier:
    """Compatibility class for the assignment-four/five API."""

    def classify(self, quadruple: str) -> dict[str, Any]:
        return classify_grammar(quadruple)
