from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from grammar.models import ENDMARK, EPSILON, Grammar


@dataclass
class SetCalculationStep:
    iteration: int
    target: str
    added: list[str]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FirstFollowResult:
    nullable: set[str]
    first: dict[str, set[str]]
    follow: dict[str, set[str]]
    select: dict[int, set[str]]
    steps: list[SetCalculationStep] = field(default_factory=list)

    def first_of_sequence(self, symbols: tuple[str, ...] | list[str]) -> set[str]:
        return first_of_sequence(symbols, self.first, self.nullable)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nullable": sorted(self.nullable),
            "first": {key: sorted(value) for key, value in sorted(self.first.items())},
            "follow": {key: sorted(value) for key, value in sorted(self.follow.items())},
            "select": {
                str(key): sorted(value) for key, value in sorted(self.select.items())
            },
            "steps": [step.to_dict() for step in self.steps],
        }


def compute_first_follow(grammar: Grammar) -> FirstFollowResult:
    if not grammar.is_context_free:
        raise ValueError("FIRST/FOLLOW 仅适用于2型文法")

    nullable: set[str] = set()
    first: dict[str, set[str]] = {
        symbol: {symbol} for symbol in grammar.terminals
    }
    for symbol in grammar.nonterminals:
        first.setdefault(symbol, set())
    follow: dict[str, set[str]] = {
        symbol: set() for symbol in grammar.nonterminals
    }
    follow[grammar.start_symbol].add(ENDMARK)
    steps: list[SetCalculationStep] = []

    iteration = 0
    changed = True
    while changed:
        changed = False
        iteration += 1
        for production in grammar.productions:
            lhs = production.lhs[0]
            if not production.rhs or all(
                symbol in nullable for symbol in production.rhs
            ):
                if lhs not in nullable:
                    nullable.add(lhs)
                    changed = True
                    steps.append(
                        SetCalculationStep(
                            iteration,
                            f"nullable({lhs})",
                            [EPSILON],
                            production.text(),
                        )
                    )

            sequence_first = first_of_sequence(production.rhs, first, nullable)
            additions = (sequence_first - {EPSILON}) - first[lhs]
            if additions:
                first[lhs].update(additions)
                changed = True
                steps.append(
                    SetCalculationStep(
                        iteration,
                        f"FIRST({lhs})",
                        sorted(additions),
                        production.text(),
                    )
                )

    # FIRST(A) formally contains ε for every nullable nonterminal.  The
    # separate nullable set is still retained because it makes sequence
    # calculations and explanations explicit.
    for symbol in nullable:
        first[symbol].add(EPSILON)

    iteration = 0
    changed = True
    while changed:
        changed = False
        iteration += 1
        for production in grammar.productions:
            lhs = production.lhs[0]
            rhs = production.rhs
            for index, symbol in enumerate(rhs):
                if symbol not in grammar.nonterminals:
                    continue
                suffix = rhs[index + 1 :]
                suffix_first = first_of_sequence(suffix, first, nullable)
                additions = (suffix_first - {EPSILON}) - follow[symbol]
                reasons: list[str] = []
                if additions:
                    follow[symbol].update(additions)
                    changed = True
                    reasons.append(f"FIRST({' '.join(suffix) or EPSILON})")
                if not suffix or EPSILON in suffix_first:
                    inherited = follow[lhs] - follow[symbol]
                    if inherited:
                        follow[symbol].update(inherited)
                        additions |= inherited
                        changed = True
                        reasons.append(f"FOLLOW({lhs})")
                if additions:
                    steps.append(
                        SetCalculationStep(
                            iteration,
                            f"FOLLOW({symbol})",
                            sorted(additions),
                            f"{production.text()}；来自 {' 和 '.join(reasons)}",
                        )
                    )

    select: dict[int, set[str]] = {}
    for production in grammar.productions:
        lhs = production.lhs[0]
        sequence_first = first_of_sequence(production.rhs, first, nullable)
        values = sequence_first - {EPSILON}
        if EPSILON in sequence_first:
            values |= follow[lhs]
        select[production.id] = values

    return FirstFollowResult(nullable, first, follow, select, steps)


def first_of_sequence(
    symbols: tuple[str, ...] | list[str],
    first: dict[str, set[str]],
    nullable: set[str],
) -> set[str]:
    if not symbols:
        return {EPSILON}
    output: set[str] = set()
    for symbol in symbols:
        output.update(first.get(symbol, {symbol}) - {EPSILON})
        if symbol not in nullable:
            return output
    output.add(EPSILON)
    return output
