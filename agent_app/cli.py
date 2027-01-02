"""Agent 学习包的命令行入口。

用法：
    python -m agent_app.cli "12 * 5 + 3"        # 走 Agent（默认）
    python -m agent_app.cli "你好" --chain       # 走简单 LCEL 链
    python -m agent_app.cli "北京天气" -q        # 安静模式，只打印最终答案
"""

# 兼容直接运行脚本（PyCharm 右键 Run）与 -m 包方式，同 chain.py
if __package__ in (None, ""):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "agent_app"

import argparse

from . import agent, chain


def main():
    parser = argparse.ArgumentParser(description="LangChain / LangGraph 学习示例")
    parser.add_argument("question", help="要提问的内容")
    parser.add_argument("--chain", action="store_true", help="使用简单 LCEL 链而非 Agent")
    parser.add_argument("-q", "--quiet", action="store_true", help="不打印推理轨迹")
    args = parser.parse_args()

    if args.chain:
        print(chain.ask(args.question))
    else:
        answer = agent.run(args.question, verbose=not args.quiet)
        if args.quiet:
            print(answer)


if __name__ == "__main__":
    main()
