from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from grammar.models import Grammar, Production

from .first_follow import FirstFollowResult, compute_first_follow


@dataclass
class LL1Conflict:
    nonterminal: str
    terminal: str
    production_ids: list[int]
    conflict_type: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LL1Table:
    cells: dict[tuple[str, str], list[Production]]

    def lookup(self, nonterminal: str, terminal: str) -> Production | None:
        values = self.cells.get((nonterminal, terminal), [])
        return values[0] if len(values) == 1 else None

    def candidates(self, nonterminal: str, terminal: str) -> list[Production]:
        return list(self.cells.get((nonterminal, terminal), []))

    def allowed_tokens(self, nonterminal: str) -> set[str]:
        return {
            terminal
            for (row, terminal), productions in self.cells.items()
            if row == nonterminal and productions
        }

    def to_dict(self) -> dict[str, list[int]]:
        return {
            f"{nonterminal}::{terminal}": [item.id for item in productions]
            for (nonterminal, terminal), productions in sorted(self.cells.items())
        }


@dataclass
class LL1Analysis:
    grammar: Grammar
    sets: FirstFollowResult
    table: LL1Table
    conflicts: list[LL1Conflict]

    @property
    def is_ll1(self) -> bool:
        return not self.conflicts

    def to_dict(self) -> dict[str, Any]:
        terminals = sorted(self.grammar.terminals | {"$"})
        matrix = []
        for nonterminal in sorted(self.grammar.nonterminals):
            row = {"nonterminal": nonterminal, "cells": {}}
            for terminal in terminals:
                values = self.table.candidates(nonterminal, terminal)
                row["cells"][terminal] = [
                    {"id": production.id, "text": production.text()}
                    for production in values
                ]
            matrix.append(row)
        return {
            "is_ll1": self.is_ll1,
            "sets": self.sets.to_dict(),
            "table": self.table.to_dict(),
            "matrix": matrix,
            "conflicts": [conflict.to_dict() for conflict in self.conflicts],
        }


def build_ll1_analysis(grammar: Grammar) -> LL1Analysis:
    sets = compute_first_follow(grammar)
    cells: dict[tuple[str, str], list[Production]] = {}
    by_id = {production.id: production for production in grammar.productions}
    for production_id, terminals in sets.select.items():
        production = by_id[production_id]
        nonterminal = production.lhs[0]
        for terminal in terminals:
            cells.setdefault((nonterminal, terminal), []).append(production)

    conflicts: list[LL1Conflict] = []
    for (nonterminal, terminal), productions in cells.items():
        if len(productions) < 2:
            continue
        sources: list[str] = []
        for production in productions:
            sequence_first = sets.first_of_sequence(production.rhs)
            if terminal in sequence_first - {"ε"}:
                sources.append("FIRST")
            elif "ε" in sequence_first and terminal in sets.follow[nonterminal]:
                sources.append("FOLLOW")
            else:
                sources.append("UNKNOWN")
        has_first_follow = "FIRST" in sources and "FOLLOW" in sources
        has_follow_follow = sources.count("FOLLOW") >= 2
        if has_first_follow:
            conflict_type = "FIRST/FOLLOW"
        elif has_follow_follow:
            conflict_type = "FOLLOW/FOLLOW"
        else:
            conflict_type = "FIRST/FIRST"
        conflicts.append(
            LL1Conflict(
                nonterminal,
                terminal,
                [production.id for production in productions],
                conflict_type,
            )
        )
    return LL1Analysis(grammar, sets, LL1Table(cells), conflicts)
