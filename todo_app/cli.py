"""命令行入口 —— 只负责解析参数、调用业务层、展示结果。"""

import argparse
from pathlib import Path

from .manager import TodoManager
from .models import TodoError
from .storage import JsonStorage

DB_FILE = Path(__file__).resolve().parent / "todos.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="分层版待办管理器")
    sub = parser.add_subparsers(dest="cmd")

    p_add = sub.add_parser("add", help="添加待办")
    p_add.add_argument("task", help="待办内容")

    sub.add_parser("list", help="列出待办")

    p_done = sub.add_parser("done", help="完成待办")
    p_done.add_argument("id", type=int, help="待办编号")

    p_rm = sub.add_parser("rm", help="删除待办")
    p_rm.add_argument("id", type=int, help="待办编号")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    manager = TodoManager(JsonStorage(DB_FILE))

    try:
        if args.cmd == "add":
            todo = manager.add(args.task)
            print(f"已添加 #{todo.id}: {todo.task}")
        elif args.cmd == "list":
            todos = manager.list()
            if not todos:
                print("暂无待办事项。")
            for t in todos:
                status = "x" if t.done else " "
                print(f"{t.id}. [{status}] {t.task}")
        elif args.cmd == "done":
            manager.done(args.id)
            print("已标记完成。")
        elif args.cmd == "rm":
            manager.remove(args.id)
            print("已删除。")
        else:
            parser.print_help()
    except TodoError as e:
        print(f"错误：{e}")


if __name__ == "__main__":
    main()
