"""Safe AST-based mathematical calculator tool (never calls eval or exec)."""

import ast
import math
import operator
from typing import Any

from pydantic import BaseModel, Field

from .registry import ToolContext, ToolOutcome, ToolSpec

_BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
}
_FUNCS: dict[str, Any] = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "pow": pow,
    "sqrt": math.sqrt,
    "ceil": math.ceil,
    "floor": math.floor,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
}


class CalculatorArgs(BaseModel):
    expression: str = Field(
        min_length=1,
        max_length=300,
        description="Arithmetic or math expression using +, -, *, /, **, %, sqrt(), round(), pi, e.",
    )


def _eval_node(node: ast.AST) -> float | int:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Only numeric constants are allowed.")
        return node.value
    if isinstance(node, ast.Name):
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        raise ValueError(f"Unknown symbol '{node.id}'.")
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 1000 or abs(left) > 1e6):
            raise ValueError("Exponentiation operands too large.")
        return _BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCS:
            raise ValueError("Only basic whitelisted math functions are allowed.")
        if node.keywords:
            raise ValueError("Keyword arguments are not supported.")
        args = [_eval_node(a) for a in node.args]
        if node.func.id == "pow" and len(args) >= 2 and abs(args[1]) > 1000:
            raise ValueError("Exponent too large (max |exponent| = 1000).")
        return _FUNCS[node.func.id](*args)
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def safe_calculate(expression: str) -> float | int:
    """Evaluate a pure mathematical expression safely using AST whitelisting."""
    expr = expression.strip().replace("^", "**")
    tree = ast.parse(expr, mode="eval")
    return _eval_node(tree)


def _handle_calculator(args: CalculatorArgs, _ctx: ToolContext) -> ToolOutcome:
    value = safe_calculate(args.expression)
    formatted = f"{value:g}" if isinstance(value, float) else str(value)
    return ToolOutcome(output=f"{args.expression.strip()} = {formatted}")


CALCULATOR_SPEC = ToolSpec(
    name="calculator",
    description="Evaluate mathematical expressions safely (arithmetic, sqrt, round, trig, log, pi, e).",
    args_schema=CalculatorArgs,
    handler=_handle_calculator,
)
