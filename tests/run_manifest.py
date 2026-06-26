from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from grammar.derivation import build_visualization_result
from grammar.loader import load_grammar
from grammar.presets import MINI_C_GRAMMAR
from lexer.dfa import analyze
from parser.feedback_parser import parse_feedback
from parser.ll1_table import build_ll1_analysis
from parser.minic_parser import MiniCParser
from parser.predictive_parser import PredictiveParser
from parser.semantic import analyze_semantics
from parser.tree_distance import compare_ast


MANIFEST = ROOT / "test_cases" / "manifest.json"


def execute(case: dict[str, Any]) -> dict[str, Any]:
    kind = case["kind"]
    if kind == "lexer":
        result = analyze(case["input"])
        return {"error_count": len(result.errors)}
    if kind == "parser":
        grammar = load_grammar(MINI_C_GRAMMAR)
        result = PredictiveParser(grammar).parse(analyze(case["input"]).tokens, recover=True)
        return {
            "accepted": result.accepted,
            "error_count": len(result.errors),
            "first_expected": result.errors[0].expected_tokens[0] if result.errors else None,
        }
    if kind == "grammar":
        result = build_visualization_result(case["grammar"], case["input"])
        return {
            "ambiguous": result["is_ambiguous"],
            "tree_count": result["parse_tree_count"],
        }
    if kind == "ll1":
        result = build_ll1_analysis(load_grammar(case["grammar"]))
        return {"is_ll1": result.is_ll1, "conflict_count": len(result.conflicts)}
    if kind == "feedback":
        try:
            parse_feedback(case["input"])
            accepted = True
        except ValueError:
            accepted = False
        return {"accepted": accepted}
    if kind == "semantic":
        result = analyze_semantics(MiniCParser.parse_source(case["input"]))
        return {"error_types": sorted({item["error_type"] for item in result["errors"]})}
    if kind == "ast":
        comparison = compare_ast(
            MiniCParser.parse_source(case["student"]),
            MiniCParser.parse_source(case["reference"]),
        )
        return {"similarity": comparison.similarity}
    raise ValueError(f"unknown case kind: {kind}")


def check(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    for key, value in expected.items():
        if key == "minimum_error_count" and actual.get("error_count", 0) < value:
            return False
        if key == "minimum_tree_count" and actual.get("tree_count", 0) < value:
            return False
        if key == "minimum_conflict_count" and actual.get("conflict_count", 0) < value:
            return False
        if key == "maximum_similarity" and actual.get("similarity", 1.0) > value:
            return False
        if key not in {
            "minimum_error_count",
            "minimum_tree_count",
            "minimum_conflict_count",
            "maximum_similarity",
        } and actual.get(key) != value:
            return False
    return True


def main() -> None:
    cases = json.loads(MANIFEST.read_text(encoding="utf-8"))
    records = []
    for case in cases:
        actual = execute(case)
        passed = check(actual, case["expected"])
        records.append(
            {
                "id": case["id"],
                "category": case["category"],
                "passed": passed,
                "actual": actual,
                "expected": case["expected"],
            }
        )
    result = {
        "total": len(records),
        "passed": sum(item["passed"] for item in records),
        "records": records,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["passed"] != result["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
