from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any, Protocol

from grammar.models import ENDMARK, Grammar
from parser.feedback_parser import tokenize_feedback
from parser.ll1_table import LL1Analysis, build_ll1_analysis
from parser.predictive_parser import LL1Machine

from .client import Candidate, LLMClient


class CandidateProvider(Protocol):
    def next_candidate(
        self,
        task_prompt: str,
        allowed_tokens: set[str],
        generated: list[Candidate],
    ) -> Candidate: ...


@dataclass
class GenerationStep:
    index: int
    stack_before: list[str]
    allowed_tokens: list[str]
    candidate_terminal: str
    candidate_lexeme: str
    accepted: bool
    retry: int
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ConstrainedGenerationResult:
    text: str
    accepted: bool
    candidates: list[Candidate]
    steps: list[GenerationStep]
    rejected_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "accepted": self.accepted,
            "tokens": [asdict(candidate) for candidate in self.candidates],
            "steps": [step.to_dict() for step in self.steps],
            "rejected_count": self.rejected_count,
        }


class GrammarConstrainedGenerator:
    def __init__(
        self,
        grammar: Grammar,
        client: CandidateProvider | None = None,
        analysis: LL1Analysis | None = None,
    ):
        self.grammar = grammar
        self.analysis = analysis or build_ll1_analysis(grammar)
        self.client = client or LLMClient()

    def generate(
        self,
        task_prompt: str,
        *,
        max_tokens: int = 256,
        max_retries_per_token: int = 4,
    ) -> ConstrainedGenerationResult:
        machine = LL1Machine(self.grammar, self.analysis)
        generated: list[Candidate] = []
        steps: list[GenerationStep] = []
        rejected = 0

        for _ in range(max_tokens):
            allowed = machine.expected_tokens()
            if machine.finished:
                break
            for retry in range(max_retries_per_token + 1):
                stack_before = list(machine.stack)
                try:
                    candidate = self.client.next_candidate(task_prompt, allowed, generated)
                except Exception as exc:
                    rejected += 1
                    steps.append(
                        GenerationStep(
                            len(steps) + 1,
                            stack_before,
                            sorted(allowed),
                            "<provider-error>",
                            "",
                            False,
                            retry,
                            f"{type(exc).__name__}: {exc}",
                        )
                    )
                    continue

                if candidate.terminal not in allowed:
                    accepted = False
                    reason = "terminal不在当前允许集合"
                elif not candidate_matches_terminal(candidate, self.grammar, generated):
                    accepted = False
                    reason = "词素与声明的terminal不一致"
                else:
                    accepted = machine.accept_token(candidate.terminal)
                    reason = "" if accepted else "LL(1)分析栈拒绝候选"
                steps.append(
                    GenerationStep(
                        len(steps) + 1,
                        stack_before,
                        sorted(allowed),
                        candidate.terminal,
                        candidate.lexeme,
                        accepted,
                        retry,
                        reason,
                    )
                )
                if accepted:
                    if candidate.terminal != ENDMARK:
                        generated.append(candidate)
                    break
                rejected += 1
            else:
                break
            if machine.finished:
                break

        text = render_candidates(generated)
        return ConstrainedGenerationResult(
            text=text,
            accepted=machine.finished,
            candidates=generated,
            steps=steps,
            rejected_count=rejected,
        )


class ScriptedCandidateProvider:
    """Deterministic provider used by tests and the offline demonstration."""

    def __init__(self, target_text: str, invalid_first: dict[int, Candidate] | None = None):
        self.tokens = [
            Candidate(token.terminal, _lexeme(token))
            for token in tokenize_feedback(target_text)
        ]
        self.index = 0
        self.invalid_first = invalid_first or {}
        self.calls: dict[int, int] = {}

    def next_candidate(
        self,
        task_prompt: str,
        allowed_tokens: set[str],
        generated: list[Candidate],
    ) -> Candidate:
        call_count = self.calls.get(self.index, 0)
        self.calls[self.index] = call_count + 1
        if self.index in self.invalid_first and call_count == 0:
            return self.invalid_first[self.index]
        candidate = self.tokens[self.index]
        self.index += 1
        return candidate


def render_candidates(candidates: list[Candidate]) -> str:
    rendered = []
    for candidate in candidates:
        if candidate.terminal == "string":
            escaped = candidate.lexeme.replace("\\", "\\\\").replace('"', '\\"')
            rendered.append(f'"{escaped}"')
        else:
            rendered.append(candidate.lexeme)
    return " ".join(rendered)


def _lexeme(token) -> str:
    if token.terminal == "$":
        return "$"
    return str(token.lexeme)


def candidate_matches_terminal(
    candidate: Candidate,
    grammar: Grammar,
    generated: list[Candidate] | None = None,
) -> bool:
    """Independently verify that the claimed terminal matches its lexeme."""
    terminal = candidate.terminal
    lexeme = candidate.lexeme
    if terminal == ENDMARK:
        return lexeme in {"", ENDMARK}
    if terminal == "number":
        if re.fullmatch(r"[0-9]+", lexeme) is None:
            return False
        context = [item.terminal for item in (generated or [])[-2:]]
        value = int(lexeme)
        if context == ["SCORE", ":"]:
            return 0 <= value <= 100
        if context == ["line", ":"]:
            return value >= 1
        return True
    if terminal == "string":
        return isinstance(lexeme, str) and '"' not in lexeme
    if terminal == "ident":
        return re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", lexeme) is not None
    if terminal in grammar.terminals:
        return terminal == lexeme
    return False
