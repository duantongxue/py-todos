"""数据模型与自定义异常 —— 只描述"数据是什么"，不关心怎么存、怎么显示。"""

from dataclasses import dataclass, asdict


class TodoError(Exception):
    """待办业务的异常基类。"""


class TodoNotFoundError(TodoError):
    """当指定编号的待办不存在时抛出。"""


@dataclass
class Todo:
    """一条待办：用 dataclass 省去手写 __init__ 等样板代码。"""

    id: int
    task: str
    done: bool = False

    def to_dict(self):
        """转成普通字典，方便 JSON 序列化。"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict):
        """从字典还原成 Todo 对象。"""
        return cls(**data)
