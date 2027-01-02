"""模型层 —— 默认使用「离线规则模型」，让 Agent 无 API Key 也能完整跑通。

设计意图：
    Agent 的核心不是「调哪个云厂商的模型」，而是「模型发出工具调用意图 →
    框架执行工具 → 把结果回灌给模型 → 循环」这套控制流。
    所以这里实现一个确定性的 OfflineRuleModel（继承 BaseChatModel），
    它能像真模型一样根据对话内容发出 AIMessage(tool_calls=[...])，
    从而完整演示 LangGraph 的 ReAct 循环，且完全离线、可写单元测试。

    等你拿到 OPENAI_API_KEY（或 DeepSeek 等兼容 OpenAI 接口的 Key），
    get_chat_model() 会自动切换成真实 ChatOpenAI，上层代码一行不用改。
"""

import os
import re
from typing import Any, List, Optional, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

# 供离线模型「查询」的固定天气数据（与 weather_app 解耦，保证离线确定性）
OFFLINE_WEATHER = {
    "北京": "晴，-3°C",
    "上海": "多云，8°C",
    "广州": "晴，18°C",
    "深圳": "多云，20°C",
    "成都": "阴，6°C",
}

# 算术表达式：可含括号与多个运算符，如 "(8 + 2) * 3"
_EXPR_RE = re.compile(r"\(?\d[\d\s.+\-*/()]*\d\)?")


class OfflineRuleModel(BaseChatModel):
    """规则驱动的假聊天模型：用确定性逻辑模拟「模型决定调用工具」。

    继承 BaseChatModel 只需实现：
      - _llm_type 属性：模型类型标识
      - _generate 方法：核心推理，接收消息列表，返回 ChatResult
    覆写 bind_tools 返回 self，让 LangGraph 里 bind_tools(tools) 的调用能兼容。
    """

    @property
    def _llm_type(self) -> str:
        return "offline-rule"

    def bind_tools(self, tools: Sequence, **kwargs: Any):
        """真模型会把工具 schema 传给 API；假模型忽略即可，直接返回自身。"""
        return self

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager=None,
        **kwargs: Any,
    ) -> ChatResult:
        # LangGraph 每轮把完整历史传入，最后一条消息决定这一步的动作：
        #   - HumanMessage：用户输入 -> 判断是否需要调用工具
        #   - ToolMessage：工具执行结果 -> 汇总成最终答复
        last = messages[-1]

        if isinstance(last, ToolMessage):
            # 已拿到工具观察结果，本轮结束，给出最终答案（不再发 tool_calls）
            reply = f"根据工具返回的结果：{last.content}"
            ai = AIMessage(content=reply)

        elif isinstance(last, HumanMessage):
            text = str(last.content)
            m = _EXPR_RE.search(text)
            if m:
                # 识别到算术表达式 -> 发出 calculator 工具调用
                ai = AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "calculator",
                        "args": {"expression": m.group(0).strip()},
                        "id": "call_calc_1",
                    }],
                )
            else:
                city = next((c for c in OFFLINE_WEATHER if c in text), None)
                if city and "天气" in text:
                    # 识别到查天气 -> 发出 get_weather 工具调用
                    ai = AIMessage(
                        content="",
                        tool_calls=[{
                            "name": "get_weather",
                            "args": {"city": city},
                            "id": "call_weather_1",
                        }],
                    )
                else:
                    # 无需工具，直接回答（LCEL 链和闲聊走这条分支）
                    ai = AIMessage(content=f"离线模型收到：「{text}」")
        else:
            ai = AIMessage(content="你好，请问需要什么帮助？")

        return ChatResult(generations=[ChatGeneration(message=ai)])


def get_chat_model() -> BaseChatModel:
    """工厂函数：有真实 API Key 返回 ChatOpenAI，否则返回离线模型。

    支持的 Key：
      - OPENAI_API_KEY（默认 OpenAI）
      - DEEPSEEK_API_KEY（自动用 DeepSeek 的 base_url）
    也支持手动设置 OPENAI_BASE_URL / OPENAI_MODEL 指向任意兼容接口。
    """
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY")
    api_key = os.environ.get("OPENAI_API_KEY") or deepseek_key

    if api_key:
        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            print("提示：未安装 langchain-openai，回退到离线模型（pip install langchain-openai）")
            return OfflineRuleModel()

        base_url = os.environ.get("OPENAI_BASE_URL")
        if deepseek_key and not base_url:
            base_url = "https://api.deepseek.com"
        model = os.environ.get("OPENAI_MODEL", "deepseek-chat" if deepseek_key else "gpt-4o-mini")
        return ChatOpenAI(model=model, api_key=api_key, base_url=base_url, temperature=0)

    return OfflineRuleModel()
