from __future__ import annotations

from collections import deque
from typing import Any

from .earley import EarleyParser
from .models import Grammar


def analyze_form(
    grammar: Grammar,
    symbols: list[str],
    *,
    max_steps: int = 12,
    max_states: int = 5000,
) -> dict[str, Any]:
    """Determine whether input is a sentence or reachable sentential form."""
    unknown = set(symbols) - grammar.terminals - grammar.nonterminals
    if unknown:
        return {
            "accepted": False,
            "kind": "invalid",
            "is_sentential_form": False,
            "is_sentence": False,
            "reason": "含未声明符号：" + ", ".join(sorted(unknown)),
            "derivation": [],
        }

    if all(symbol in grammar.terminals for symbol in symbols):
        trees = EarleyParser(grammar).parse(symbols, max_trees=1)
        accepted = bool(trees)
        return {
            "accepted": accepted,
            "kind": "sentence",
            "is_sentential_form": accepted,
            "is_sentence": accepted,
            "reason": "可由开始符号推导且只含终结符" if trees else "不能由该文法推导",
            "derivation": [],
        }

    target = tuple(symbols)
    start = (grammar.start_symbol,)
    queue = deque([(start, [list(start)], [])])
    visited = {start}
    while queue and len(visited) <= max_states:
        current, forms, production_ids = queue.popleft()
        if current == target:
            return {
                "accepted": True,
                "kind": "sentential-form",
                "is_sentential_form": True,
                "is_sentence": False,
                "reason": "该符号串可由开始符号经过有限步推导得到",
                "derivation": forms,
                "production_ids": production_ids,
            }
        if len(production_ids) >= max_steps:
            continue
        for index, symbol in enumerate(current):
            if symbol not in grammar.nonterminals:
                continue
            for production in grammar.productions_for(symbol):
                next_form = current[:index] + production.rhs + current[index + 1 :]
                # A conservative bound keeps the teaching search predictable.
                if len(next_form) > max(len(target) + 4, 12):
                    continue
                if next_form in visited:
                    continue
                visited.add(next_form)
                queue.append(
                    (
                        next_form,
                        forms + [list(next_form)],
                        production_ids + [production.id],
                    )
                )
    return {
        "accepted": False,
        "kind": "sentential-form",
        "is_sentential_form": False,
        "is_sentence": False,
        "reason": f"在{max_steps}步、{max_states}个状态的搜索范围内未找到推导",
        "derivation": [],
    }
