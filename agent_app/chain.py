"""第 1 课：LangChain LCEL 链 —— 把组件用管道符 | 串成流水线。

LCEL = LangChain Expression Language，核心是 Runnable 协议：
    任何实现了 invoke() 的组件（提示词模板、模型、输出解析器）都能用 | 连接，
    上一个组件的输出自动作为下一个组件的输入。

    prompt  |  model  |  parser
    字典    -> 消息列表 -> AIMessage -> 字符串

Chain 是「固定流程」：输入 -> 处理 -> 输出，一步到底，没有循环和分支。
而 Agent（下一课）是「动态流程」：模型自己决定要调几次工具、何时结束。
"""

# 兼容两种启动方式：
#   - python -m agent_app.chain        （包方式，__package__ = "agent_app"）
#   - python agent_app/chain.py        （PyCharm 右键 Run，__package__ 为空）
# 直接运行脚本时把项目根目录加入 sys.path 并显式指定 __package__，
# 后面的相对导入 from .llm 就能正常解析为 agent_app.llm。
if __package__ in (None, ""):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "agent_app"

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from .llm import get_chat_model


def build_chain():
    """组装一条 LCEL 链。"""
    # ChatPromptTemplate 把变量填入模板，产出可供聊天模型消费的消息列表
    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个简洁友好的助手，用中文回答。"),
        ("human", "{question}"),
    ])

    model = get_chat_model()          # 有 Key 用真模型，否则离线模型
    parser = StrOutputParser()        # 把 AIMessage 剥成纯文本字符串

    # | 运算符把三个 Runnable 组合成一个新的 Runnable，支持 invoke / batch / stream
    return prompt | model | parser


def ask(question: str) -> str:
    return build_chain().invoke({"question": question})


if __name__ == "__main__":
    print(ask("你好，介绍一下自己"))
