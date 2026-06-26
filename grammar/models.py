from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


EPSILON = "ε"
ENDMARK = "$"


@dataclass(frozen=True)
class Production:
    id: int
    lhs: tuple[str, ...]
    rhs: tuple[str, ...]

    @property
    def left(self) -> str:
        return " ".join(self.lhs)

    def text(self) -> str:
        right = " ".join(self.rhs) if self.rhs else EPSILON
        return f"{self.left} -> {right}"

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "lhs": list(self.lhs), "rhs": list(self.rhs), "text": self.text()}


@dataclass
class Grammar:
    nonterminals: set[str]
    terminals: set[str]
    productions: list[Production]
    start_symbol: str
    source: str = ""
    format_name: str = "modern"

    @property
    def is_context_free(self) -> bool:
        return all(len(production.lhs) == 1 and production.lhs[0] in self.nonterminals for production in self.productions)

    def productions_for(self, nonterminal: str) -> list[Production]:
        return [
            production
            for production in self.productions
            if production.lhs == (nonterminal,)
        ]

    def symbol_type(self, symbol: str) -> str:
        if symbol in self.nonterminals:
            return "NON_TERMINAL"
        if symbol in self.terminals:
            return "TERMINAL"
        if symbol == EPSILON:
            return "EPSILON"
        return "UNKNOWN"

    def to_dict(self) -> dict[str, Any]:
        return {
            "start_symbol": self.start_symbol,
            "nonterminals": sorted(self.nonterminals),
            "terminals": sorted(self.terminals),
            "productions": [production.to_dict() for production in self.productions],
            "format": self.format_name,
        }


@dataclass
class ParseNode:
    symbol: str
    children: list["ParseNode"] = field(default_factory=list)
    token: str | None = None
    node_id: str = ""

    def __post_init__(self) -> None:
        if not self.node_id:
            self.node_id = f"node-{id(self)}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.node_id,
            "symbol": self.symbol,
            "token": self.token,
            "children": [child.to_dict() for child in self.children],
        }

    def signature(self) -> tuple[Any, ...]:
        return (
            self.symbol,
            self.token,
            tuple(child.signature() for child in self.children),
        )
