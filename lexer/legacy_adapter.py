from __future__ import annotations

from .dfa import analyze


def tokenize_legacy(source: str) -> list[dict]:
    """Return the old simple-lexer schema while using the DFA implementation."""
    mapping = {"INT": "NUMBER", "FLOAT": "NUMBER", "ERROR": "UNKNOWN"}
    output: list[dict] = []
    for token in analyze(source).tokens:
        output.append(
            {
                "type": mapping.get(token.type, token.type),
                "value": token.lexeme,
                "start": token.start,
                "end": token.end,
            }
        )
    return output
