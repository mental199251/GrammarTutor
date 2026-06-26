from __future__ import annotations

from dataclasses import asdict, dataclass

from .earley import EarleyParser
from .loader import load_grammar
from .models import Grammar, ParseNode


@dataclass
class DerivationResult:
    mode: str
    steps: list[str]
    productions: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def generate_derivation(
    grammar: Grammar, tree: ParseNode, mode: str = "leftmost"
) -> DerivationResult:
    if mode not in {"leftmost", "rightmost"}:
        raise ValueError("mode must be leftmost or rightmost")
    current = [tree]
    steps = [_sentential_form(current)]
    productions: list[str] = []
    while True:
        indices = [
            index
            for index, node in enumerate(current)
            if node.symbol in grammar.nonterminals
        ]
        if not indices:
            break
        index = indices[0] if mode == "leftmost" else indices[-1]
        node = current[index]
        right = _sentential_form(node.children)
        productions.append(f"{node.symbol} -> {right}")
        current = current[:index] + node.children + current[index + 1 :]
        steps.append(_sentential_form(current))
    return DerivationResult(mode, steps, productions)


def render_tree(node: ParseNode, indent: int = 0) -> str:
    lines = ["  " * indent + node.symbol]
    for child in node.children:
        lines.append(render_tree(child, indent + 1))
    return "\n".join(lines)


def build_visualization_result(
    grammar_text: str, sentence: str, max_trees: int = 5
) -> dict:
    grammar = load_grammar(grammar_text)
    tokens = [token for token in sentence.strip().split() if token]
    trees = EarleyParser(grammar).parse(tokens, max_trees=max_trees)
    items = []
    for tree in trees:
        left = generate_derivation(grammar, tree, "leftmost")
        right = generate_derivation(grammar, tree, "rightmost")
        items.append(
            {
                "tree": tree.to_dict(),
                "tree_indented": render_tree(tree),
                "leftmost": left.to_dict(),
                "rightmost": right.to_dict(),
            }
        )
    return {
        "grammar": grammar_text,
        "sentence": sentence,
        "tokens": tokens,
        "is_ambiguous": len(trees) >= 2,
        "parse_tree_count": len(trees),
        "trees": items,
    }


def _sentential_form(nodes: list[ParseNode]) -> str:
    if not nodes:
        return "ε"
    return " ".join(node.token if node.token is not None else node.symbol for node in nodes)
