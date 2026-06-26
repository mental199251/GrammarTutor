from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Any

from .ast import ASTNode


@dataclass
class EditOperation:
    operation: str
    student_node: str | None
    reference_node: str | None
    detail: str
    cost: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SimilarityResult:
    distance: float
    similarity: float
    operations: list[EditOperation]
    student_highlights: list[str]
    reference_highlights: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "distance": self.distance,
            "similarity": self.similarity,
            "operations": [operation.to_dict() for operation in self.operations],
            "student_highlights": self.student_highlights,
            "reference_highlights": self.reference_highlights,
        }


def compare_ast(student: ASTNode, reference: ASTNode) -> SimilarityResult:
    student_nodes = _index_nodes(student)
    reference_nodes = _index_nodes(reference)

    @lru_cache(maxsize=None)
    def distance(student_id: str | None, reference_id: str | None) -> tuple[float, tuple[EditOperation, ...]]:
        if student_id is None and reference_id is None:
            return 0.0, tuple()
        if student_id is None:
            node = reference_nodes[reference_id]
            operation = EditOperation("insert", None, node.node_id, f"插入 {node.node_type}", 1.0)
            child_cost = 0.0
            operations: list[EditOperation] = [operation]
            for child in node.children:
                cost, child_operations = distance(None, child.node_id)
                child_cost += cost
                operations.extend(child_operations)
            return 1.0 + child_cost, tuple(operations)
        if reference_id is None:
            node = student_nodes[student_id]
            operation = EditOperation("delete", node.node_id, None, f"删除 {node.node_type}", 1.0)
            child_cost = 0.0
            operations = [operation]
            for child in node.children:
                cost, child_operations = distance(child.node_id, None)
                child_cost += cost
                operations.extend(child_operations)
            return 1.0 + child_cost, tuple(operations)

        left = student_nodes[student_id]
        right = reference_nodes[reference_id]
        rename_cost = 0.0
        operations: list[EditOperation] = []
        if left.node_type != right.node_type:
            rename_cost = 1.0
            operations.append(
                EditOperation(
                    "replace",
                    left.node_id,
                    right.node_id,
                    f"{left.node_type} → {right.node_type}",
                    1.0,
                )
            )
        elif left.value != right.value:
            rename_cost = 0.5
            operations.append(
                EditOperation(
                    "replace-value",
                    left.node_id,
                    right.node_id,
                    f"{left.value!r} → {right.value!r}",
                    0.5,
                )
            )

        child_cost, child_operations = _align_children(left.children, right.children, distance)
        operations.extend(child_operations)
        return rename_cost + child_cost, tuple(operations)

    total, operations_tuple = distance(student.node_id, reference.node_id)
    denominator = max(student.size(), reference.size(), 1)
    similarity = max(0.0, min(1.0, 1.0 - total / denominator))
    operations = list(operations_tuple)
    return SimilarityResult(
        distance=round(total, 4),
        similarity=round(similarity, 4),
        operations=operations,
        student_highlights=sorted(
            {operation.student_node for operation in operations if operation.student_node}
        ),
        reference_highlights=sorted(
            {operation.reference_node for operation in operations if operation.reference_node}
        ),
    )


def _align_children(left, right, distance_function):
    rows = len(left) + 1
    cols = len(right) + 1
    costs = [[0.0] * cols for _ in range(rows)]
    paths: list[list[tuple[EditOperation, ...]]] = [
        [tuple() for _ in range(cols)] for _ in range(rows)
    ]
    for i in range(1, rows):
        cost, operations = distance_function(left[i - 1].node_id, None)
        costs[i][0] = costs[i - 1][0] + cost
        paths[i][0] = paths[i - 1][0] + operations
    for j in range(1, cols):
        cost, operations = distance_function(None, right[j - 1].node_id)
        costs[0][j] = costs[0][j - 1] + cost
        paths[0][j] = paths[0][j - 1] + operations
    for i in range(1, rows):
        for j in range(1, cols):
            substitute_cost, substitute_ops = distance_function(
                left[i - 1].node_id, right[j - 1].node_id
            )
            delete_cost, delete_ops = distance_function(left[i - 1].node_id, None)
            insert_cost, insert_ops = distance_function(None, right[j - 1].node_id)
            choices = [
                (costs[i - 1][j - 1] + substitute_cost, paths[i - 1][j - 1] + substitute_ops),
                (costs[i - 1][j] + delete_cost, paths[i - 1][j] + delete_ops),
                (costs[i][j - 1] + insert_cost, paths[i][j - 1] + insert_ops),
            ]
            costs[i][j], paths[i][j] = min(choices, key=lambda item: item[0])
    return costs[-1][-1], paths[-1][-1]


def _index_nodes(root: ASTNode) -> dict[str, ASTNode]:
    output: dict[str, ASTNode] = {}
    stack = [root]
    while stack:
        node = stack.pop()
        output[node.node_id] = node
        stack.extend(node.children)
    return output
