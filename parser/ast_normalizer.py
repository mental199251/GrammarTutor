from __future__ import annotations

from .ast import ASTNode


def normalize_ast(
    root: ASTNode,
    *,
    normalize_identifiers: bool = False,
    normalize_numbers: bool = False,
) -> ASTNode:
    """Copy an AST while removing positions and optionally canonicalizing leaves."""
    identifier_map: dict[str, str] = {}

    def normalize(node: ASTNode) -> ASTNode:
        value = node.value
        if node.node_type == "Identifier" and normalize_identifiers:
            raw = str(value)
            if raw not in identifier_map:
                identifier_map[raw] = f"var{len(identifier_map) + 1}"
            value = identifier_map[raw]
        elif node.node_type == "Assignment" and normalize_identifiers:
            raw = str(value)
            if raw not in identifier_map:
                identifier_map[raw] = f"var{len(identifier_map) + 1}"
            value = identifier_map[raw]
        elif node.node_type == "Declaration" and normalize_identifiers:
            raw = str(value["name"])
            if raw not in identifier_map:
                identifier_map[raw] = f"var{len(identifier_map) + 1}"
            value = {**value, "name": identifier_map[raw]}
        elif node.node_type == "NumberLiteral" and normalize_numbers:
            value = "<num>"

        return ASTNode(
            node_type=node.node_type,
            value=value,
            children=[normalize(child) for child in node.children],
        )

    return normalize(root)
