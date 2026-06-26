from __future__ import annotations

from .derivation import generate_derivation, render_tree
from .earley import EarleyParser
from .loader import load_grammar
from .models import ParseNode


def get_reduction_steps(tree: ParseNode) -> list[dict]:
    leaves = _leaves(tree)
    if not leaves:
        return []
    parent_map: dict[int, ParseNode] = {}
    stack = [tree]
    while stack:
        node = stack.pop()
        for child in node.children:
            parent_map[id(child)] = node
            stack.append(child)

    frontier = list(leaves)
    steps: list[dict] = []
    while len(frontier) > 1 or frontier[0] is not tree:
        index_map = {id(node): index for index, node in enumerate(frontier)}
        candidates: list[tuple[int, int, ParseNode]] = []
        for parent in {id(parent): parent for parent in parent_map.values()}.values():
            indices = [index_map.get(id(child)) for child in parent.children]
            if not indices or any(index is None for index in indices):
                continue
            numeric = [int(index) for index in indices if index is not None]
            if numeric != list(range(numeric[0], numeric[0] + len(numeric))):
                continue
            candidates.append((numeric[0], numeric[-1], parent))
        if not candidates:
            break
        start, end, parent = min(candidates, key=lambda item: (item[0], item[1] - item[0]))
        current = _form(frontier)
        handle = _form(frontier[start : end + 1])
        reduced = frontier[:start] + [parent] + frontier[end + 1 :]
        steps.append(
            {
                "step": len(steps) + 1,
                "current_form": current,
                "handle": handle,
                "handle_span": [start, end],
                "production": f"{parent.symbol} -> {handle}",
                "reduced_form": _form(reduced),
            }
        )
        frontier = reduced
    return steps


def analyze_handle_process(
    grammar_text: str, sentence: str, max_trees: int = 5
) -> dict:
    grammar = load_grammar(grammar_text)
    tokens = [token for token in sentence.strip().split() if token]
    trees = EarleyParser(grammar).parse(tokens, max_trees=max_trees)
    return {
        "grammar": grammar_text,
        "sentence": sentence,
        "tokens": tokens,
        "parse_tree_count": len(trees),
        "trees": [
            {
                "tree": tree.to_dict(),
                "tree_indented": render_tree(tree),
                "leftmost": generate_derivation(grammar, tree, "leftmost").to_dict(),
                "reductions": get_reduction_steps(tree),
            }
            for tree in trees
        ],
    }


def _leaves(node: ParseNode) -> list[ParseNode]:
    if not node.children:
        return [node]
    output: list[ParseNode] = []
    for child in node.children:
        output.extend(_leaves(child))
    return output


def _form(nodes: list[ParseNode]) -> str:
    return " ".join(node.token if node.token is not None else node.symbol for node in nodes) or "ε"
