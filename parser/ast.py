from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ASTNode:
    node_type: str
    value: Any = None
    children: list["ASTNode"] = field(default_factory=list)
    node_id: str = ""
    line: int | None = None
    column: int | None = None

    def __post_init__(self) -> None:
        if not self.node_id:
            self.node_id = f"ast-{id(self)}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.node_id,
            "type": self.node_type,
            "value": self.value,
            "line": self.line,
            "column": self.column,
            "children": [child.to_dict() for child in self.children],
        }

    def size(self) -> int:
        return 1 + sum(child.size() for child in self.children)

    def pretty(self, indent: int = 0) -> str:
        suffix = "" if self.value is None else f"({self.value})"
        lines = ["  " * indent + self.node_type + suffix]
        for child in self.children:
            lines.append(child.pretty(indent + 1))
        return "\n".join(lines)
