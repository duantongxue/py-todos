"""存储层 —— 只关心"怎么读写数据"，与业务逻辑解耦。"""

import json
from abc import ABC, abstractmethod
from pathlib import Path

from .models import Todo


class Storage(ABC):
    """存储抽象接口：定义必须实现的方法，不写具体实现。

    以后想换数据库（SQLite、MySQL），只需新增一个实现该接口的类的，
    业务层 manager.py 一行都不用改。
    """

    @abstractmethod
    def load(self) -> list[Todo]:
        """读取所有待办。"""

    @abstractmethod
    def save(self, todos: list[Todo]) -> None:
        """保存所有待办。"""


class JsonStorage(Storage):
    """基于 JSON 文件的存储实现。"""

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> list[Todo]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
        return [Todo.from_dict(item) for item in data]

    def save(self, todos: list[Todo]) -> None:
        data = [todo.to_dict() for todo in todos]
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class InMemoryStorage(Storage):
    """内存存储：主要用于单元测试，不产生真实文件。"""

    def __init__(self):
        self._data: list[Todo] = []

    def load(self) -> list[Todo]:
        return list(self._data)

    def save(self, todos: list[Todo]) -> None:
        self._data = list(todos)
