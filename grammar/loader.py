from __future__ import annotations

import re
import shlex

from .models import EPSILON, Grammar, Production


EPSILON_ALIASES = {EPSILON, "epsilon", "eps", "EPSILON", "EPS", "@"}


class GrammarFormatError(ValueError):
    pass


def load_grammar(text: str) -> Grammar:
    source = str(text).strip()
    if not source:
        raise GrammarFormatError("文法不能为空")
    if re.search(r"(?m)^\s*%start\b", source):
        grammar = _load_modern(source)
    else:
        grammar = _load_legacy(source)
    _validate(grammar)
    return grammar


def _load_modern(source: str) -> Grammar:
    nonterminals: set[str] = set()
    terminals: set[str] = set()
    start_symbol = ""
    raw_rules: list[tuple[list[str], list[str]]] = []

    lines = [line.strip() for line in source.splitlines()]
    current_rule = ""
    rule_lines: list[str] = []
    for line in lines:
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        if line.startswith("%start"):
            parts = _split_symbols(line)
            if len(parts) != 2:
                raise GrammarFormatError("%start 后必须有且仅有一个开始符号")
            start_symbol = parts[1]
            continue
        if line.startswith("%nonterm"):
            nonterminals.update(_split_symbols(line)[1:])
            continue
        if line.startswith("%term"):
            terminals.update(_split_symbols(line)[1:])
            continue
        if line.startswith("|"):
            if not current_rule:
                raise GrammarFormatError("产生式续行缺少左部")
            rule_lines[-1] += " " + line
        else:
            current_rule = line
            rule_lines.append(line)

    if not rule_lines:
        raise GrammarFormatError("至少需要一条产生式")

    lhs_names: set[str] = set()
    for raw_rule in rule_lines:
        if "->" not in raw_rule:
            raise GrammarFormatError(f"产生式缺少 ->：{raw_rule}")
        lhs_text, rhs_text = raw_rule.split("->", 1)
        lhs = _split_symbols(lhs_text)
        if not lhs:
            raise GrammarFormatError("产生式左部不能为空")
        if len(lhs) == 1:
            lhs_names.add(lhs[0])
        alternatives = _split_alternatives(rhs_text)
        for alternative in alternatives:
            rhs = _split_symbols(alternative)
            if len(rhs) == 1 and rhs[0] in EPSILON_ALIASES:
                rhs = []
            raw_rules.append((lhs, rhs))

    if not nonterminals:
        nonterminals = lhs_names
    if not start_symbol:
        start_symbol = next(iter(lhs_names), "")

    all_rhs = {symbol for _, rhs in raw_rules for symbol in rhs}
    if not terminals:
        terminals = all_rhs - nonterminals

    productions = [
        Production(index, tuple(lhs), tuple(rhs))
        for index, (lhs, rhs) in enumerate(raw_rules, start=1)
    ]
    return Grammar(nonterminals, terminals, productions, start_symbol, source, "modern")


def _load_legacy(source: str) -> Grammar:
    vn_text = _extract_assignment(source, "Vn")
    vt_text = _extract_assignment(source, "Vt")
    p_text = _extract_assignment(source, "P")
    start_symbol = _extract_assignment(source, "S")

    nonterminals = set(_split_set(vn_text))
    terminals = set(_split_set(vt_text))
    if not nonterminals:
        raise GrammarFormatError("Vn 不能为空")

    known_symbols = sorted(nonterminals | terminals, key=len, reverse=True)
    raw_rules: list[tuple[list[str], list[str]]] = []
    for rule in _split_top_level(_strip_braces(p_text), ","):
        if "->" not in rule:
            continue
        lhs_text, rhs_text = rule.split("->", 1)
        lhs = _tokenize_compact(lhs_text.strip(), known_symbols)
        for alternative in _split_top_level(rhs_text, "|"):
            stripped = alternative.strip()
            rhs = [] if stripped in EPSILON_ALIASES else _tokenize_compact(stripped, known_symbols)
            raw_rules.append((lhs, rhs))

    productions = [
        Production(index, tuple(lhs), tuple(rhs))
        for index, (lhs, rhs) in enumerate(raw_rules, start=1)
    ]
    return Grammar(
        nonterminals=nonterminals,
        terminals=terminals,
        productions=productions,
        start_symbol=_strip_braces(start_symbol).strip(),
        source=source,
        format_name="legacy",
    )


def _extract_assignment(source: str, key: str) -> str:
    match = re.search(rf"(?<!\w){re.escape(key)}\s*=", source)
    if not match:
        raise GrammarFormatError(f"缺少 {key}=...")
    index = match.end()
    while index < len(source) and source[index].isspace():
        index += 1
    if index < len(source) and source[index] == "{":
        depth = 0
        quote = ""
        escaped = False
        for end in range(index, len(source)):
            ch = source[end]
            if escaped:
                escaped = False
                continue
            if ch == "\\":
                escaped = True
                continue
            if quote:
                if ch == quote:
                    quote = ""
                continue
            if ch in {'"', "'"}:
                quote = ch
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return source[index : end + 1]
        raise GrammarFormatError(f"{key} 的花括号未闭合")

    end = source.find(";", index)
    if end < 0:
        end = len(source)
    return source[index:end].strip()


def _strip_braces(text: str) -> str:
    value = text.strip()
    if value.startswith("{") and value.endswith("}"):
        return value[1:-1]
    return value


def _split_set(text: str) -> list[str]:
    core = _strip_braces(text)
    return [_unquote(item.strip()) for item in _split_top_level(core, ",") if item.strip()]


def _split_symbols(text: str) -> list[str]:
    try:
        return [_unquote(item) for item in shlex.split(text, posix=True)]
    except ValueError as exc:
        raise GrammarFormatError(f"符号引号不匹配：{text}") from exc


def _split_alternatives(text: str) -> list[str]:
    return _split_top_level(text, "|")


def _split_top_level(text: str, separator: str) -> list[str]:
    result: list[str] = []
    buffer: list[str] = []
    quote = ""
    escaped = False
    for ch in text:
        if escaped:
            buffer.append(ch)
            escaped = False
            continue
        if ch == "\\":
            buffer.append(ch)
            escaped = True
            continue
        if quote:
            buffer.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in {'"', "'"}:
            quote = ch
            buffer.append(ch)
            continue
        if ch == separator:
            result.append("".join(buffer).strip())
            buffer = []
        else:
            buffer.append(ch)
    result.append("".join(buffer).strip())
    return result


def _tokenize_compact(text: str, symbols: list[str]) -> list[str]:
    raw = text.strip()
    if not raw:
        return []
    if any(ch.isspace() for ch in raw):
        return _split_symbols(raw)

    output: list[str] = []
    index = 0
    while index < len(raw):
        matched = next((symbol for symbol in symbols if raw.startswith(symbol, index)), None)
        if matched is not None:
            output.append(matched)
            index += len(matched)
            continue
        # Undeclared text is retained as one symbol so validation can report it.
        end = index + 1
        while end < len(raw) and not any(raw.startswith(symbol, end) for symbol in symbols):
            end += 1
        output.append(_unquote(raw[index:end]))
        index = end
    return output


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value


def _validate(grammar: Grammar) -> None:
    errors: list[str] = []
    if not grammar.nonterminals:
        errors.append("非终结符集合不能为空")
    if not grammar.start_symbol:
        errors.append("开始符号不能为空")
    elif grammar.start_symbol not in grammar.nonterminals:
        errors.append(f"开始符号 {grammar.start_symbol} 不属于非终结符集合")
    overlap = grammar.nonterminals & grammar.terminals
    if overlap:
        errors.append("终结符和非终结符集合相交：" + ", ".join(sorted(overlap)))
    if not grammar.productions:
        errors.append("产生式集合不能为空")

    declared = grammar.nonterminals | grammar.terminals
    for production in grammar.productions:
        unknown = (set(production.lhs) | set(production.rhs)) - declared
        if unknown:
            errors.append(
                f"产生式 {production.text()} 含未声明符号：" + ", ".join(sorted(unknown))
            )
    lhs_nonterminals = {
        symbol
        for production in grammar.productions
        for symbol in production.lhs
        if symbol in grammar.nonterminals
    }
    missing = grammar.nonterminals - lhs_nonterminals
    if missing:
        errors.append("以下非终结符没有产生式：" + ", ".join(sorted(missing)))
    if errors:
        raise GrammarFormatError("；".join(errors))
