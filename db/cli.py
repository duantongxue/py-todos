"""命令行演示：直接使用 SqliteTodoRepository 操作数据库。

运行：python -m db.cli
"""

from pathlib import Path

from todo_app.models import TodoNotFoundError

from .repository import SqliteTodoRepository

DB_FILE = Path(__file__).resolve().parent / "todos.db"


def main() -> None:
    repo = SqliteTodoRepository.from_path(DB_FILE)

    # 清掉旧数据方便反复演示（真实项目不会这么做）
    for t in repo.list():
        repo.remove(t.id)

    a = repo.add("学习 SQLAlchemy")
    b = repo.add("理解事务与并发")
    print(f"新增：#{a.id} {a.task}，#{b.id} {b.task}")

    repo.done(a.id)
    print("\n当前列表：")
    for t in repo.list():
        print(f"  {t.id}. [{'x' if t.done else ' '}] {t.task}")

    try:
        repo.done(999)
    except TodoNotFoundError as e:
        print(f"\n预期的异常：{e}")

    repo.remove(b.id)
    print(f"\n删除 #{b.id} 后剩余 {len(repo.list())} 条")


if __name__ == "__main__":
    main()
