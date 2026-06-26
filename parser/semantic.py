from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .ast import ASTNode


@dataclass
class SemanticError:
    error_type: str
    name: str
    line: int | None
    column: int | None
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def analyze_semantics(ast: ASTNode) -> dict[str, Any]:
    scopes: list[dict[str, str]] = [{}]
    errors: list[SemanticError] = []

    def declare(node: ASTNode) -> None:
        name = str(node.value["name"])
        data_type = str(node.value["type"])
        if name in scopes[-1]:
            errors.append(
                SemanticError(
                    "redefinition",
                    name,
                    node.line,
                    node.column,
                    f"变量 {name} 在当前作用域中重复定义",
                )
            )
        else:
            scopes[-1][name] = data_type

    def resolve(node: ASTNode) -> None:
        name = str(node.value)
        if not any(name in scope for scope in reversed(scopes)):
            errors.append(
                SemanticError(
                    "undeclared-reference",
                    name,
                    node.line,
                    node.column,
                    f"变量 {name} 在使用前未声明",
                )
            )

    def visit(node: ASTNode) -> None:
        if node.node_type == "Block":
            scopes.append({})
            for child in node.children:
                visit(child)
            scopes.pop()
            return
        if node.node_type == "Declaration":
            declare(node)
            return
        if node.node_type == "Assignment":
            resolve(ASTNode("Identifier", node.value, line=node.line, column=node.column))
        elif node.node_type == "Identifier":
            resolve(node)
        for child in node.children:
            visit(child)

    visit(ast)
    return {
        "ok": not errors,
        "errors": [error.to_dict() for error in errors],
    }
