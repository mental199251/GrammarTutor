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
from grammar.presets import FEEDBACK_GRAMMAR
from llm.client import Candidate, LLMClient
from llm.constrained_generator import (
    GrammarConstrainedGenerator,
    ScriptedCandidateProvider,
)
from parser.feedback_parser import parse_feedback


DEFAULT_DATASET = ROOT / "experiments" / "datasets" / "constraint_cases.json"


def parser_accepts(text: str) -> bool:
    try:
        parse_feedback(text)
        return True
    except ValueError:
        return False


def unconstrained_prompt(task: str) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": (
                "你是编程课AI助教。只输出FEEDBACK结构，不要输出Markdown。"
                "字段必须包含SCORE、LEVEL、COMMENT和ERRORS。"
            ),
        },
        {"role": "user", "content": task},
    ]


def run_case(
    case: dict[str, Any],
    *,
    client: LLMClient,
    grammar,
    mode: str,
) -> dict[str, Any]:
    task = str(case["prompt"])
    started = time.perf_counter()
    if mode == "real":
        unconstrained = client.complete(unconstrained_prompt(task), temperature=0.2)
    else:
        unconstrained = str(case["unconstrained_mock"])
    unconstrained_seconds = time.perf_counter() - started

    started = time.perf_counter()
    try:
        if mode == "real":
            provider = client
        else:
            invalid = (
                {int(case["invalid_index"]): Candidate(**case["invalid_candidate"])}
                if case.get("invalid_candidate")
                else {}
            )
            provider = ScriptedCandidateProvider(str(case["target"]), invalid)
        constrained = GrammarConstrainedGenerator(grammar, provider).generate(task)
        constrained_text = constrained.text
        constrained_ok = constrained.accepted and parser_accepts(constrained_text)
        rejected_count = constrained.rejected_count
        generation_steps = len(constrained.steps)
        error = ""
    except Exception as exc:
        constrained_text = ""
        constrained_ok = False
        rejected_count = 0
        generation_steps = 0
        error = f"{type(exc).__name__}: {exc}"
    constrained_seconds = time.perf_counter() - started

    return {
        "id": case["id"],
        "prompt": task,
        "unconstrained_output": unconstrained,
        "unconstrained_parser_ok": parser_accepts(unconstrained),
        "unconstrained_seconds": round(unconstrained_seconds, 4),
        "constrained_output": constrained_text,
        "constrained_parser_ok": constrained_ok,
        "constrained_seconds": round(constrained_seconds, 4),
        "rejected_count": rejected_count,
        "generation_steps": generation_steps,
        "error": error,
    }


def summarize(records: list[dict[str, Any]], mode: str) -> dict[str, Any]:
    total = max(len(records), 1)
    baseline = sum(record["unconstrained_parser_ok"] for record in records) / total
    constrained = sum(record["constrained_parser_ok"] for record in records) / total
    return {
        "mode": mode,
        "total": len(records),
        "unconstrained_compliance_rate": baseline,
        "constrained_compliance_rate": constrained,
        "improvement": constrained - baseline,
        "average_unconstrained_seconds": round(
            sum(record["unconstrained_seconds"] for record in records) / total, 4
        ),
        "average_constrained_seconds": round(
            sum(record["constrained_seconds"] for record in records) / total, 4
        ),
        "total_rejected_candidates": sum(
            record["rejected_count"] for record in records
        ),
        "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run unconstrained vs LL(1)-constrained generation.")
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    cases = json.loads(args.dataset.read_text(encoding="utf-8"))
    if args.limit > 0:
        cases = cases[: args.limit]
    client = LLMClient(mock=args.mode == "mock")
    if args.mode == "real" and client.mock:
        raise SystemExit("真实实验需要在 llm/config.py 中填写 LLM_API_KEY，并确保 LLM_MOCK=False")

    grammar = load_grammar(FEEDBACK_GRAMMAR)
    records = [
        run_case(case, client=client, grammar=grammar, mode=args.mode)
        for case in cases
    ]
    result = summarize(records, args.mode)
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
