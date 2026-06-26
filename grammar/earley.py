from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .models import Grammar, ParseNode


@dataclass(frozen=True)
class EarleyKey:
    lhs: str
    rhs: tuple[str, ...]
    dot: int
    start: int


class EarleyParser:
    """General CFG parser with bounded parse-tree reconstruction."""

    def __init__(self, grammar: Grammar):
        if not grammar.is_context_free:
            raise ValueError("Earley Parser 仅支持2型文法")
        self.grammar = grammar

    def parse(self, tokens: list[str], max_trees: int = 20) -> list[ParseNode]:
        size = len(tokens)
        charts: list[dict[EarleyKey, list[tuple[ParseNode, ...]]]] = [
            {} for _ in range(size + 1)
        ]
        signatures: list[dict[EarleyKey, set[tuple]]] = [
            {} for _ in range(size + 1)
        ]
        queues: list[deque[EarleyKey]] = [deque() for _ in range(size + 1)]

        for production in self.grammar.productions_for(self.grammar.start_symbol):
            self._add(
                charts,
                signatures,
                queues,
                0,
                EarleyKey(self.grammar.start_symbol, production.rhs, 0, 0),
                [tuple()],
            )

        for position in range(size + 1):
            while queues[position]:
                key = queues[position].popleft()
                partials = list(charts[position].get(key, []))
                if key.dot < len(key.rhs):
                    symbol = key.rhs[key.dot]
                    if symbol in self.grammar.nonterminals:
                        for production in self.grammar.productions_for(symbol):
                            self._add(
                                charts,
                                signatures,
                                queues,
                                position,
                                EarleyKey(symbol, production.rhs, 0, position),
                                [tuple()],
                            )
                    elif position < size and tokens[position] == symbol:
                        node = ParseNode(symbol=symbol, token=tokens[position])
                        self._add(
                            charts,
                            signatures,
                            queues,
                            position + 1,
                            EarleyKey(key.lhs, key.rhs, key.dot + 1, key.start),
                            [partial + (node,) for partial in partials],
                        )
                else:
                    completed = [
                        ParseNode(symbol=key.lhs, children=list(partial))
                        for partial in partials
                    ]
                    for parent, parent_partials in list(charts[key.start].items()):
                        if parent.dot >= len(parent.rhs) or parent.rhs[parent.dot] != key.lhs:
                            continue
                        merged = [
                            partial + (node,)
                            for partial in parent_partials
                            for node in completed
                        ]
                        self._add(
                            charts,
                            signatures,
                            queues,
                            position,
                            EarleyKey(parent.lhs, parent.rhs, parent.dot + 1, parent.start),
                            merged,
                        )

        roots: list[ParseNode] = []
        root_signatures: set[tuple] = set()
        for key, partials in charts[size].items():
            if (
                key.lhs != self.grammar.start_symbol
                or key.start != 0
                or key.dot != len(key.rhs)
            ):
                continue
            for partial in partials:
                root = ParseNode(self.grammar.start_symbol, list(partial))
                signature = root.signature()
                if signature in root_signatures:
                    continue
                roots.append(root)
                root_signatures.add(signature)
                if len(roots) >= max_trees:
                    return roots
        return roots

    @staticmethod
    def _add(
        charts: list[dict[EarleyKey, list[tuple[ParseNode, ...]]]],
        signatures: list[dict[EarleyKey, set[tuple]]],
        queues: list[deque[EarleyKey]],
        position: int,
        key: EarleyKey,
        partials: list[tuple[ParseNode, ...]],
    ) -> None:
        if key not in charts[position]:
            charts[position][key] = []
            signatures[position][key] = set()
        changed = False
        for partial in partials:
            signature = tuple(node.signature() for node in partial)
            if signature in signatures[position][key]:
                continue
            charts[position][key].append(partial)
            signatures[position][key].add(signature)
            changed = True
        if changed:
            queues[position].append(key)
