from __future__ import annotations

import unittest

from grammar.classifier import classify_grammar
from grammar.derivation import build_visualization_result
from grammar.loader import GrammarFormatError, load_grammar
from grammar.membership import analyze_form
from grammar.presets import (
    AMBIGUOUS_GRAMMAR,
    AMBIGUOUS_SENTENCE,
    FEEDBACK_GRAMMAR,
    MINI_C_GRAMMAR,
)
from lexer.dfa import analyze
from llm.client import Candidate
from llm.constrained_generator import (
    GrammarConstrainedGenerator,
    ScriptedCandidateProvider,
)
from llm.repair import AutoRepairService
from parser.feedback_parser import feedback_ast_to_dict, parse_feedback
from parser.ast_normalizer import normalize_ast
from parser.ll1_table import build_ll1_analysis
from parser.minic_parser import MiniCParseError, MiniCParser
from parser.predictive_parser import PredictiveParser
from parser.semantic import analyze_semantics
from parser.tree_distance import compare_ast


VALID_FEEDBACK = """FEEDBACK {
  SCORE: 85;
  LEVEL: medium;
  COMMENT {
    TEXT: "结构清晰";
    SUGGESTION: "补充边界测试";
  }
  ERRORS [
    ERROR(line:2, type:logic, msg:"边界遗漏");
  ]
}"""


class GrammarTests(unittest.TestCase):
    def test_legacy_compact_symbols_are_split(self):
        grammar = load_grammar("Vn={S,A,B};Vt={a,b};P={S->AB,A->a,B->b};S=S")
        self.assertEqual(grammar.productions[0].rhs, ("A", "B"))

    def test_modern_grammar_supports_punctuation_terminals(self):
        grammar = load_grammar(MINI_C_GRAMMAR)
        self.assertIn(";", grammar.terminals)
        self.assertIn("{", grammar.terminals)

    def test_invalid_start_symbol_is_rejected(self):
        with self.assertRaises(GrammarFormatError):
            load_grammar("Vn={S};Vt={a};P={S->a};S=X")

    def test_undeclared_symbol_is_rejected(self):
        with self.assertRaises(GrammarFormatError):
            load_grammar("Vn={S};Vt={a};P={S->x};S=S")

    def test_classifier_detects_regular_grammar(self):
        result = classify_grammar("Vn={S};Vt={a};P={S->aS|a};S=S")
        self.assertEqual(result["type"], "3型文法")

    def test_earley_detects_ambiguity(self):
        result = build_visualization_result(AMBIGUOUS_GRAMMAR, AMBIGUOUS_SENTENCE)
        self.assertTrue(result["is_ambiguous"])
        self.assertGreaterEqual(result["parse_tree_count"], 2)

    def test_sentence_and_sentential_form_are_distinguished(self):
        grammar = load_grammar("Vn={S,A,B};Vt={a,b};P={S->AB,A->a,B->b};S=S")
        sentence = analyze_form(grammar, ["a", "b"])
        self.assertEqual(sentence["kind"], "sentence")
        self.assertTrue(sentence["is_sentence"])
        self.assertTrue(sentence["is_sentential_form"])
        form = analyze_form(grammar, ["A", "B"])
        self.assertTrue(form["accepted"])
        self.assertEqual(form["kind"], "sentential-form")
        self.assertFalse(form["is_sentence"])
        self.assertTrue(form["is_sentential_form"])


class LexerTests(unittest.TestCase):
    def test_dfa_recognizes_five_token_classes(self):
        result = analyze("int x = 3 + y;")
        types = {token.type for token in result.tokens}
        self.assertTrue({"KEYWORD", "ID", "ASSIGN", "INT", "OPERATOR", "DELIMITER"} <= types)

    def test_dfa_tracks_line_and_column(self):
        result = analyze("int x;\nreturn x;")
        return_token = next(token for token in result.tokens if token.lexeme == "return")
        self.assertEqual((return_token.line, return_token.column), (2, 1))

    def test_dfa_reports_malformed_float(self):
        result = analyze("float x = 3..14;")
        self.assertEqual(result.error_count if hasattr(result, "error_count") else len(result.errors), 1)
        self.assertIn("多个小数点", result.errors[0].message)

    def test_dfa_reports_illegal_character(self):
        self.assertEqual(len(analyze("int@x;").errors), 1)


class LL1Tests(unittest.TestCase):
    def setUp(self):
        self.grammar = load_grammar(MINI_C_GRAMMAR)
        self.analysis = build_ll1_analysis(self.grammar)

    def test_mini_c_is_ll1(self):
        self.assertTrue(self.analysis.is_ll1)

    def test_first_follow_are_computed(self):
        self.assertEqual(self.analysis.sets.first["Factor"], {"id", "num", "("})
        self.assertIn("ε", self.analysis.sets.first["ExprTail"])
        self.assertIn(";", self.analysis.sets.follow["Expr"])

    def test_ambiguous_grammar_has_conflict(self):
        analysis = build_ll1_analysis(load_grammar(AMBIGUOUS_GRAMMAR))
        self.assertFalse(analysis.is_ll1)
        self.assertGreaterEqual(len(analysis.conflicts), 1)

    def test_indirect_nullable_conflict_is_first_follow(self):
        grammar = load_grammar(
            """
%start S
%nonterm S A B
%term a
S -> A a
A -> B | a
B -> ε
"""
        )
        analysis = build_ll1_analysis(grammar)
        self.assertEqual(analysis.conflicts[0].conflict_type, "FIRST/FOLLOW")

    def test_predictive_parser_accepts_valid_program(self):
        tokens = analyze("int x; x = 1 + 2 * 3; return x;").tokens
        result = PredictiveParser(self.grammar, self.analysis).parse(tokens)
        self.assertTrue(result.accepted)
        self.assertFalse(result.errors)

    def test_panic_mode_collects_multiple_errors(self):
        tokens = analyze("int x\nx = 1 + ;\nreturn x;").tokens
        result = PredictiveParser(self.grammar, self.analysis).parse(tokens, recover=True)
        self.assertFalse(result.accepted)
        self.assertTrue(result.completed)
        self.assertGreaterEqual(len(result.errors), 2)
        self.assertEqual(result.errors[0].expected_tokens, [";"])


class FeedbackTests(unittest.TestCase):
    def test_feedback_parser_builds_structure(self):
        result = feedback_ast_to_dict(parse_feedback(VALID_FEEDBACK))
        self.assertEqual(result["score"], 85)
        self.assertEqual(result["errors"][0]["type"], "logic")

    def test_feedback_semantic_constraints_reject_score(self):
        with self.assertRaises(ValueError):
            parse_feedback(VALID_FEEDBACK.replace("SCORE: 85", "SCORE: 999"))

    def test_feedback_semantic_constraints_reject_level(self):
        with self.assertRaises(ValueError):
            parse_feedback(VALID_FEEDBACK.replace("LEVEL: medium", "LEVEL: impossible"))

    def test_auto_repair_adds_missing_semicolon(self):
        broken = VALID_FEEDBACK.replace('TEXT: "结构清晰";', 'TEXT: "结构清晰"')
        result = AutoRepairService().repair(broken)
        self.assertTrue(result.success)
        self.assertGreaterEqual(len(result.attempts), 1)

    def test_constrained_generation_rejects_illegal_candidate(self):
        provider = ScriptedCandidateProvider(
            VALID_FEEDBACK,
            invalid_first={4: Candidate("number", "not-a-number")},
        )
        result = GrammarConstrainedGenerator(
            load_grammar(FEEDBACK_GRAMMAR), provider
        ).generate("生成反馈")
        self.assertTrue(result.accepted)
        self.assertEqual(result.rejected_count, 1)
        parse_feedback(result.text)

    def test_feedback_ll1_grammar_enforces_fixed_values(self):
        analysis = build_ll1_analysis(load_grammar(FEEDBACK_GRAMMAR))
        self.assertTrue(analysis.is_ll1)
        self.assertIn("medium", analysis.table.allowed_tokens("LevelValue"))
        self.assertNotIn("impossible", analysis.table.allowed_tokens("LevelValue"))

    def test_constrained_generation_rejects_out_of_range_score(self):
        provider = ScriptedCandidateProvider(
            VALID_FEEDBACK,
            invalid_first={4: Candidate("number", "999")},
        )
        result = GrammarConstrainedGenerator(
            load_grammar(FEEDBACK_GRAMMAR), provider
        ).generate("生成反馈")
        self.assertTrue(result.accepted)
        self.assertEqual(result.rejected_count, 1)


class ASTTests(unittest.TestCase):
    def test_ast_similarity_is_one_for_identical_programs(self):
        source = "int x; x = 1 + 2; return x;"
        ast = MiniCParser.parse_source(source)
        result = compare_ast(ast, MiniCParser.parse_source(source))
        self.assertEqual(result.similarity, 1.0)

    def test_ast_similarity_highlights_difference(self):
        student = MiniCParser.parse_source("int x; x = 1 + 2; return x;")
        reference = MiniCParser.parse_source("int x; x = 1 * 2; return x;")
        result = compare_ast(student, reference)
        self.assertLess(result.similarity, 1.0)
        self.assertTrue(result.operations)

    def test_ast_normalizer_can_canonicalize_identifiers(self):
        left = normalize_ast(
            MiniCParser.parse_source("int x; x = 1; return x;"),
            normalize_identifiers=True,
        )
        right = normalize_ast(
            MiniCParser.parse_source("int value; value = 1; return value;"),
            normalize_identifiers=True,
        )
        self.assertEqual(compare_ast(left, right).similarity, 1.0)

    def test_semantic_analysis_detects_redefinition_and_undeclared(self):
        ast = MiniCParser.parse_source("int x; int x; y = 1; return x;")
        errors = analyze_semantics(ast)["errors"]
        kinds = {error["error_type"] for error in errors}
        self.assertEqual(kinds, {"redefinition", "undeclared-reference"})

    def test_minic_parser_rejects_missing_operand(self):
        with self.assertRaises(MiniCParseError):
            MiniCParser.parse_source("int x; x = 1 + ;")


if __name__ == "__main__":
    unittest.main()
