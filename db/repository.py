"""数据仓库（Repository）—— 封装所有数据库 CRUD 与事务。

Repository 模式：把「数据访问逻辑」集中到一个类里，业务层/接口层只调用它，
不直接写 session.query(...)。这样切换存储实现时，上层无感知。

与之前 JsonStorage 的本质区别：
    JsonStorage 每次改写都要「读整个文件 -> 改内存 -> 覆盖写整个文件」，
    并发下会互相覆盖；
    SqliteTodoRepository 每次操作都是一条独立的 INSERT / UPDATE / DELETE 语句，
    由数据库事务保证原子性，多个进程共享同一个文件也安全。
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from todo_app.models import Todo, TodoNotFoundError

from .orm import TodoRow, create_db_engine, create_session_factory, init_db


class SqliteTodoRepository:
    """基于 SQLAlchemy + SQLite 的待办仓库。"""

    def __init__(self, engine: Engine):
        self.engine = engine
        self.session_factory = create_session_factory(engine)
        init_db(engine)

    @classmethod
    def from_path(cls, db_path: str | Path) -> "SqliteTodoRepository":
        """便捷构造：给一个文件路径，内部创建引擎。"""
        return cls(create_db_engine(db_path))

    @contextmanager
    def _session(self) -> Iterator[Session]:
        """统一管理 Session 生命周期与事务。

        session_factory.begin() 是 SQLAlchemy 2.0 的「事务上下文」：
        进入时自动开启事务；正常退出时 commit()；出错时 rollback()；
        无论成败都在结束时 close() 归还连接，避免泄漏。
        """
        with self.session_factory.begin() as session:
            yield session

    # ---------- CRUD ----------

    def add(self, task: str) -> Todo:
        with self._session() as session:
            row = TodoRow(task=task, done=False)
            session.add(row)
            # flush 让 INSERT 立刻执行，从而拿到数据库分配的自增主键 row.id
            session.flush()
            return self._to_model(row)

    def list(self) -> list[Todo]:
        with self._session() as session:
            # SQLAlchemy 2.0 用 select() 构建查询，session.scalars() 取对象列表
            rows = session.scalars(select(TodoRow).order_by(TodoRow.id)).all()
            return [self._to_model(row) for row in rows]

    def done(self, todo_id: int) -> Todo:
        with self._session() as session:
            row = self._get_or_raise(session, todo_id)
            row.done = True  # 只更新这一行的 done 字段（UPDATE ... WHERE id = ?）
            session.flush()
            return self._to_model(row)

    def remove(self, todo_id: int) -> None:
        with self._session() as session:
            row = self._get_or_raise(session, todo_id)
            session.delete(row)  # DELETE ... WHERE id = ?

    @staticmethod
    def _get_or_raise(session: Session, todo_id: int) -> TodoRow:
        """按主键查一行，找不到抛业务异常（复用 todo_app 定义的异常类型）。"""
        row = session.get(TodoRow, todo_id)
        if row is None:
            raise TodoNotFoundError(f"找不到编号为 {todo_id} 的待办")
        return row

    @staticmethod
    def _to_model(row: TodoRow) -> Todo:
        """把 ORM 行对象转换成纯粹的领域模型 Todo。

        为什么要转？让上层仍然只依赖 todo_app.models.Todo，
        不把 SQLAlchemy 的对象泄露到业务层/接口层（保持分层解耦）。
        """
        return Todo(id=row.id, task=row.task, done=row.done)
