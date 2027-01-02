"""第 2 课：LangGraph Agent —— 用「状态图」描述带循环的动态流程。

为什么需要 LangGraph？
    Chain 是线性的（A -> B -> C），而 Agent 需要根据模型输出「动态决定下一步」：
    模型可能说「我要调工具」，也可能说「我已经知道答案了」；调完工具还要回到模型
    再判断。这种「条件分支 + 循环 + 状态累积」用图（Graph）表达最自然。

LangGraph 三大核心概念：
    1. State（状态）：贯穿全流程的数据，这里用 MessagesState（内含 messages 列表）
    2. Node（节点）：一个处理函数，接收 state、返回对 state 的更新
    3. Edge（边）：节点间的流转；支持普通边和「条件边」（按 state 决定走哪条）

本例的 ReAct（Reason + Act）循环图：

        START ──> agent ──(有 tool_calls?)──> tools ──> agent
                    │                              (循环)
                    └──(无 tool_calls)──> END

    - agent 节点：调用模型，把它的回复追加到 messages
    - tools 节点：执行消息里的 tool_calls，把 ToolMessage 追加到 messages
    - 条件边 tools_condition：检查最后一条 AIMessage 有没有 tool_calls，
      有则去 tools，没有则结束（END）
"""

# 兼容直接运行脚本（PyCharm 右键 Run）与 -m 包方式，同 chain.py
if __package__ in (None, ""):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "agent_app"

from typing import Annotated

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from .llm import get_chat_model
from .tools import TOOLS


class AgentState(dict):
    """Agent 的状态定义。

    Annotated[list, add_messages] 是 LangGraph 的「reducer」写法：
    节点返回 {"messages": [新消息]} 时，add_messages 会把新消息「追加」到
    原有列表，而不是覆盖。这样对话历史自然累积。
    """
    messages: Annotated[list, add_messages]


def build_agent():
    """编译并返回可执行的 Agent 图。"""
    model = get_chat_model().bind_tools(TOOLS)  # 让模型知道有哪些工具可用

    def call_model(state: AgentState):
        """agent 节点：把当前全部消息交给模型，返回其回复。"""
        response = model.invoke(state["messages"])
        return {"messages": [response]}

    # 构建状态图
    builder = StateGraph(AgentState)
    builder.add_node("agent", call_model)       # 推理节点
    builder.add_node("tools", ToolNode(TOOLS))  # 执行工具节点（LangGraph 内置）

    builder.add_edge(START, "agent")            # 入口 -> agent

    # 条件边：根据 agent 的输出决定去向（tools 或 END）
    builder.add_conditional_edges("agent", tools_condition)

    # 工具执行完回到 agent，形成循环；直到模型不再请求工具才走到 END
    builder.add_edge("tools", "agent")

    return builder.compile()


def run(question: str, verbose: bool = True) -> str:
    """运行一次 Agent 调用，返回最终答复。verbose 时打印每一步轨迹。"""
    graph = build_agent()
    # stream(mode="updates") 逐节点产出更新，便于观察 Agent 的推理过程
    final = ""
    for step in graph.stream({"messages": [("user", question)]}, stream_mode="updates"):
        for node, update in step.items():
            msgs = update.get("messages", [])
            if verbose:
                for m in msgs:
                    if isinstance(m, AIMessage) and m.tool_calls:
                        print(f"  [{node}] 决定调用工具：{[c['name'] for c in m.tool_calls]}")
                    elif hasattr(m, "type") and m.type == "tool":
                        print(f"  [{node}] 工具返回：{m.content}")
                    elif isinstance(m, AIMessage) and m.content:
                        print(f"  [{node}] 最终答复：{m.content}")
            if msgs:
                last = msgs[-1]
                if isinstance(last, AIMessage) and last.content and not last.tool_calls:
                    final = last.content
    return final


if __name__ == "__main__":
    for q in ["帮我算一下 12 * 5 + 3", "北京天气怎么样", "你好"]:
        print(f"\n用户：{q}")
        run(q)
