"""工具层 —— 用 @tool 把普通 Python 函数变成 Agent 可调用的「工具」。

@tool 装饰器的作用：
    读取函数名、类型注解、docstring，自动生成工具的 name / description /
    args_schema（一个 Pydantic 模型）。模型（或离线规则）据此决定何时、
    用什么参数调用它。

好工具的设计原则：
    1. 名字和 docstring 写清楚「什么时候用它」——这是给模型看的说明书
    2. 参数带类型注解，便于参数校验
    3. 结果返回简洁的字符串，避免把超长内容塞进上下文
    4. 纯函数、无副作用、可测试
"""

import ast
import operator

from langchain_core.tools import tool

# 安全算术：只允许这几种二元运算，绝不用 eval（eval 可执行任意代码，有注入风险）
_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def _safe_eval(node: ast.AST) -> float:
    """递归求值 AST，只处理数字与四则运算。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left = _safe_eval(node.left)
        right = _safe_eval(node.right)
        return _OPS[type(node.op)](left, right)
    raise ValueError("只支持数字与 + - * / 四则运算")


@tool
def calculator(expression: str) -> str:
    """计算一个简单算术表达式，例如 '12 * 5' 或 '3.5 + 2'。

    当用户需要做加减乘除计算时使用这个工具。
    """
    try:
        result = _safe_eval(ast.parse(expression.strip(), mode="eval").body)
    except (ValueError, SyntaxError, ZeroDivisionError) as e:
        return f"计算失败：{e}"
    return f"{expression} = {result:g}"


@tool
def get_weather(city: str) -> str:
    """查询某个城市的天气情况，例如 '北京'。

    当用户询问天气时使用这个工具。
    """
    from .llm import OFFLINE_WEATHER  # 局部导入，避免与 llm 模块循环引用

    return OFFLINE_WEATHER.get(city, f"暂无 {city} 的天气数据")


TOOLS = [calculator, get_weather]
