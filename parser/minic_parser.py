from __future__ import annotations

from lexer.dfa import analyze
from lexer.models import Token

from .ast import ASTNode


class MiniCParseError(ValueError):
    def __init__(self, token: Token | None, expected: str):
        self.token = token
        self.expected = expected
        if token is None:
            message = f"文件末尾缺少 {expected}"
        else:
            message = (
                f"第{token.line}行第{token.column}列：期望 {expected}，"
                f"实际为 {token.lexeme!r}"
            )
        super().__init__(message)


class MiniCParser:
    def __init__(self, tokens: list[Token]):
        self.tokens = [token for token in tokens if token.valid]
        self.position = 0

    @classmethod
    def parse_source(cls, source: str) -> ASTNode:
        result = analyze(source)
        if result.errors:
            raise MiniCParseError(result.errors[0], "合法Token")
        return cls(result.tokens).parse()

    def parse(self) -> ASTNode:
        statements = []
        while self.peek() is not None:
            statements.append(self.parse_statement())
        return ASTNode("Program", children=statements)

    def parse_statement(self) -> ASTNode:
        token = self.peek()
        if token is None:
            raise MiniCParseError(None, "语句")
        if token.lexeme in {"int", "float"}:
            return self.parse_declaration()
        if token.lexeme == "if":
            return self.parse_if()
        if token.lexeme == "while":
            return self.parse_while()
        if token.lexeme == "return":
            return self.parse_return()
        if token.lexeme == "{":
            return self.parse_block()
        if token.type == "ID":
            return self.parse_assignment()
        raise MiniCParseError(token, "声明、赋值或控制语句")

    def parse_declaration(self) -> ASTNode:
        type_token = self.consume_lexeme({"int", "float"})
        name = self.consume_type("ID")
        self.consume_lexeme({";"})
        return ASTNode(
            "Declaration",
            {"type": type_token.lexeme, "name": name.lexeme},
            line=type_token.line,
            column=type_token.column,
        )

    def parse_assignment(self) -> ASTNode:
        name = self.consume_type("ID")
        self.consume_lexeme({"="})
        expression = self.parse_expression()
        self.consume_lexeme({";"})
        return ASTNode(
            "Assignment",
            name.lexeme,
            [expression],
            line=name.line,
            column=name.column,
        )

    def parse_if(self) -> ASTNode:
        keyword = self.consume_lexeme({"if"})
        self.consume_lexeme({"("})
        condition = self.parse_relational()
        self.consume_lexeme({")"})
        then_branch = self.parse_statement()
        children = [condition, then_branch]
        if self.match("else"):
            self.advance()
            children.append(self.parse_statement())
        return ASTNode("IfStatement", children=children, line=keyword.line, column=keyword.column)

    def parse_while(self) -> ASTNode:
        keyword = self.consume_lexeme({"while"})
        self.consume_lexeme({"("})
        condition = self.parse_relational()
        self.consume_lexeme({")"})
        body = self.parse_statement()
        return ASTNode("WhileStatement", children=[condition, body], line=keyword.line, column=keyword.column)

    def parse_return(self) -> ASTNode:
        keyword = self.consume_lexeme({"return"})
        value = self.parse_expression()
        self.consume_lexeme({";"})
        return ASTNode("ReturnStatement", children=[value], line=keyword.line, column=keyword.column)

    def parse_block(self) -> ASTNode:
        opening = self.consume_lexeme({"{"})
        children = []
        while not self.match("}"):
            if self.peek() is None:
                raise MiniCParseError(None, "}")
            children.append(self.parse_statement())
        self.advance()
        return ASTNode("Block", children=children, line=opening.line, column=opening.column)

    def parse_relational(self) -> ASTNode:
        left = self.parse_expression()
        if self.peek() and self.peek().lexeme in {"==", "!=", "<", ">", "<=", ">="}:
            operator = self.advance()
            right = self.parse_expression()
            return ASTNode("BinaryExpression", operator.lexeme, [left, right], line=operator.line, column=operator.column)
        return left

    def parse_expression(self) -> ASTNode:
        node = self.parse_term()
        while self.peek() and self.peek().lexeme in {"+", "-"}:
            operator = self.advance()
            node = ASTNode("BinaryExpression", operator.lexeme, [node, self.parse_term()], line=operator.line, column=operator.column)
        return node

    def parse_term(self) -> ASTNode:
        node = self.parse_factor()
        while self.peek() and self.peek().lexeme in {"*", "/"}:
            operator = self.advance()
            node = ASTNode("BinaryExpression", operator.lexeme, [node, self.parse_factor()], line=operator.line, column=operator.column)
        return node

    def parse_factor(self) -> ASTNode:
        token = self.peek()
        if token is None:
            raise MiniCParseError(None, "表达式")
        if token.type == "ID":
            self.advance()
            return ASTNode("Identifier", token.lexeme, line=token.line, column=token.column)
        if token.type in {"INT", "FLOAT"}:
            self.advance()
            return ASTNode("NumberLiteral", token.lexeme, line=token.line, column=token.column)
        if token.lexeme == "(":
            self.advance()
            expression = self.parse_expression()
            self.consume_lexeme({")"})
            return expression
        raise MiniCParseError(token, "标识符、数字或左括号")

    def peek(self) -> Token | None:
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def match(self, lexeme: str) -> bool:
        return self.peek() is not None and self.peek().lexeme == lexeme

    def advance(self) -> Token:
        token = self.peek()
        if token is None:
            raise MiniCParseError(None, "Token")
        self.position += 1
        return token

    def consume_type(self, token_type: str) -> Token:
        token = self.peek()
        if token is None or token.type != token_type:
            raise MiniCParseError(token, token_type)
        return self.advance()

    def consume_lexeme(self, values: set[str]) -> Token:
        token = self.peek()
        if token is None or token.lexeme not in values:
            raise MiniCParseError(token, " 或 ".join(sorted(values)))
        return self.advance()
