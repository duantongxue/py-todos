"""业务逻辑层 —— 只关心"业务规则"，不关心数据存在哪、怎么展示。"""

from .models import Todo, TodoNotFoundError
from .storage import Storage


class TodoManager:
    """通过构造函数接收一个 Storage，这叫"依赖注入"。"""

    def __init__(self, storage: Storage):
        self.storage = storage
        self.todos: list[Todo] = self.storage.load()
        self._next_id = max((t.id for t in self.todos), default=0) + 1

    def add(self, task: str) -> Todo:
        todo = Todo(id=self._next_id, task=task)
        self._next_id += 1
        self.todos.append(todo)
        self._save()
        return todo

    def list(self) -> list[Todo]:
        return list(self.todos)

    def done(self, todo_id: int) -> Todo:
        todo = self._find(todo_id)
        todo.done = True
        self._save()
        return todo

    def remove(self, todo_id: int) -> None:
        todo = self._find(todo_id)
        self.todos.remove(todo)
        self._save()

    def _find(self, todo_id: int) -> Todo:
        """内部辅助方法：按 id 查找，找不到就抛异常而不是 print。"""
        for todo in self.todos:
            if todo.id == todo_id:
                return todo
        raise TodoNotFoundError(f"找不到编号为 {todo_id} 的待办")

    def _save(self) -> None:
        self.storage.save(self.todos)
