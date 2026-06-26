from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Token:
    type: str
    lexeme: str
    terminal: str
    start: int
    end: int
    line: int
    column: int
    valid: bool = True
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        # Preserve the field used by the old assignment-five UI.
        data["value"] = self.lexeme
        data["error"] = self.message
        return data


@dataclass(frozen=True)
class LexerStep:
    index: int
    state: str
    char: str
    char_class: str
    next_state: str
    action: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LexerResult:
    source: str
    tokens: list[Token] = field(default_factory=list)
    errors: list[Token] = field(default_factory=list)
    steps: list[LexerStep] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "expression": self.source,
            "tokens": [token.to_dict() for token in self.tokens],
            "errors": [token.to_dict() for token in self.errors],
            "error_count": len(self.errors),
            "steps": [step.to_dict() for step in self.steps],
        }
