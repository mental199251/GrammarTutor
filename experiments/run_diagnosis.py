from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from grammar.loader import load_grammar
from grammar.presets import MINI_C_GRAMMAR
from lexer.dfa import analyze
from llm.client import LLMClient
from llm.diagnosis import TeachingDiagnosisService
from parser.ll1_table import build_ll1_analysis
from parser.predictive_parser import PredictiveParser


DEFAULT_DATASET = ROOT / "experiments" / "datasets" / "diagnosis_cases.json"


def contains_any(text: str, values: list[str]) -> bool:
    return any(value and value in text for value in values)


def main() -> None:
    cli = argparse.ArgumentParser(description="Compare direct LLM diagnosis with parser-structured diagnosis.")
    cli.add_argument("--mode", choices=["mock", "real"], default="mock")
    cli.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    cli.add_argument("--limit", type=int, default=0)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()

    cases: list[dict[str, Any]] = json.loads(args.dataset.read_text(encoding="utf-8"))
    if args.limit > 0:
        cases = cases[: args.limit]

    client = LLMClient(mock=args.mode == "mock")
    if args.mode == "real" and client.mock:
        raise SystemExit("真实实验需要在 llm/config.py 中填写 LLM_API_KEY，并确保 LLM_MOCK=False")
    service = TeachingDiagnosisService(client)
    grammar = load_grammar(MINI_C_GRAMMAR)
    analysis = build_ll1_analysis(grammar)
    predictive = PredictiveParser(grammar, analysis)

    records = []
    for case in cases:
        source = str(case["source"])
        parse_result = predictive.parse(analyze(source).tokens, recover=True)
        if not parse_result.errors:
            records.append({"id": case["id"], "error": "Parser未检测到错误"})
            continue
        error = parse_result.errors[0]

        direct_started = time.perf_counter()
        direct = client.complete(
            [
                {"role": "system", "content": "你是编译原理助教。"},
                {"role": "user", "content": "请诊断下面代码的语法错误，给出位置、原因和修正示例：\n" + source},
            ]
        )
        direct_seconds = time.perf_counter() - direct_started

        structured_started = time.perf_counter()
        structured = service.diagnose(source, error, use_llm=True)
        structured_seconds = time.perf_counter() - structured_started
        expected_tokens = [str(item) for item in case["expected_tokens"]]
        expected_line = int(case["expected_line"])

        records.append(
            {
                "id": case["id"],
                "source": source,
                "parser_error": error.to_dict(),
                "direct_llm": direct,
                "structured_diagnosis": structured.to_dict(),
                "direct_line_hit": str(expected_line) in direct,
                "direct_expected_token_hit": contains_any(direct, expected_tokens),
                "structured_line_hit": error.line == expected_line,
                "structured_expected_token_hit": contains_any(
                    " ".join(error.expected_tokens), expected_tokens
                ),
                "direct_seconds": round(direct_seconds, 4),
                "structured_seconds": round(structured_seconds, 4),
                "human_scores": {
                    "direct_cause_accuracy_0_2": None,
                    "direct_repair_quality_0_2": None,
                    "structured_cause_accuracy_0_2": None,
                    "structured_repair_quality_0_2": None,
                },
            }
        )

    valid = [record for record in records if "parser_error" in record]
    total = max(len(valid), 1)
    result = {
        "mode": args.mode,
        "total": len(valid),
        "direct_line_accuracy": sum(record["direct_line_hit"] for record in valid) / total,
        "direct_expected_token_accuracy": sum(
            record["direct_expected_token_hit"] for record in valid
        ) / total,
        "structured_line_accuracy": sum(
            record["structured_line_hit"] for record in valid
        ) / total,
        "structured_expected_token_accuracy": sum(
            record["structured_expected_token_hit"] for record in valid
        ) / total,
        "records": records,
    }
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
