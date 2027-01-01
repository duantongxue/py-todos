"""示例4：待办事项管理器 —— 练习面向对象与命令行工具
知识点：类与对象、argparse 命令行解析、JSON 持久化、模块化思维
"""

import argparse
import json
from pathlib import Path

DB_FILE = Path("todos.json")


class TodoManager:
    def __init__(self, db=DB_FILE):
        self.db = db
        self.todos = self._load()

    def _load(self):
        if self.db.exists():
            try:
                return json.loads(self.db.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return []
        return []

    def _save(self):
        self.db.write_text(
            json.dumps(self.todos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add(self, task):
        self.todos.append({"task": task, "done": False})
        self._save()
        print(f"已添加：{task}")

    def list(self):
        if not self.todos:
            print("暂无待办事项。")
            return
        for i, t in enumerate(self.todos, 1):
            status = "x" if t["done"] else " "
            print(f"{i}. [{status}] {t['task']}")

    def done(self, index):
        if 1 <= index <= len(self.todos):
            self.todos[index - 1]["done"] = True
            self._save()
            print("已标记完成。")
        else:
            print("序号无效。")


def main():
    parser = argparse.ArgumentParser(description="简易待办管理器")
    sub = parser.add_subparsers(dest="cmd")

    p_add = sub.add_parser("add", help="添加待办")
    p_add.add_argument("task", help="待办内容")

    sub.add_parser("list", help="列出待办")

    p_done = sub.add_parser("done", help="完成待办")
    p_done.add_argument("index", type=int, help="待办序号")

    args = parser.parse_args()
    manager = TodoManager()

    if args.cmd == "add":
        manager.add(args.task)
    elif args.cmd == "list":
        manager.list()
    elif args.cmd == "done":
        manager.done(args.index)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
