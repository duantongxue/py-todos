"""FastAPI + SQLAlchemy 的标准集成范式：每请求一个 Session。

为什么用 yield 依赖而不是全局单例 Session？
    - Session 不是线程安全的，也不是跨请求安全的，不能全局共享
    - yield 依赖在「请求开始时」创建 Session，注入路由；
      「请求结束后」自动执行 yield 之后的清理代码（close），保证连接归还
    - 每个 worker 进程各自持有 Engine，但都指向同一个 SQLite 文件，
      靠数据库事务 + WAL + busy_timeout 协调，不再有 JSON 文件的覆盖问题

挂载后路由前缀为 /db/todos，与原来的 /todos（JSON 文件版）并存，方便对照。
"""

import os
from pathlib import Path
from typing import Iterator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.orm import TodoRow, create_db_engine, create_session_factory, init_db

from .schemas import MessageOut, TodoCreate, TodoOut

# 数据文件位置：优先读 DATA_DIR 环境变量（容器部署时指向挂载的 volume），
# 未设置时回退到代码目录，保证本地开发/测试行为不变。
# 这样容器重启或重建后，挂载卷里的数据库文件依然在，数据不丢。
DATA_DIR = os.environ.get("DATA_DIR")
DB_FILE = (
    Path(DATA_DIR) / "todos.db"
    if DATA_DIR
    else Path(__file__).resolve().parent / "todos.db"
)

# 进程级单例的是「Engine（连接池）」和「Session 工厂」，不是 Session 本身。
# Engine 本身是线程安全且设计为共享的，这跟之前共享 TodoManager 不是一回事。
engine = create_db_engine(DB_FILE)
init_db(engine)
SessionLocal = create_session_factory(engine)

router = APIRouter(prefix="/db/todos", tags=["数据库版待办"])


def get_db() -> Iterator[Session]:
    """FastAPI 的 yield 依赖：每个请求独立一个 Session，结束自动关闭。"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# ---------- 直接用 ORM + Session 的路由 ----------

@router.get("", response_model=list[TodoOut], summary="列出待办（数据库）")
def list_todos(session: Session = Depends(get_db)):
    rows = session.scalars(select(TodoRow).order_by(TodoRow.id)).all()
    return [TodoOut(id=r.id, task=r.task, done=r.done) for r in rows]


@router.post("", response_model=TodoOut, status_code=status.HTTP_201_CREATED, summary="新增待办（数据库）")
def create_todo(payload: TodoCreate, session: Session = Depends(get_db)):
    row = TodoRow(task=payload.task, done=False)
    session.add(row)
    session.commit()       # 提交事务，INSERT 落盘并拿到自增 id
    session.refresh(row)   # 刷新对象，读取数据库生成的 id
    return TodoOut(id=row.id, task=row.task, done=row.done)


@router.post("/{todo_id}/done", response_model=TodoOut, summary="标记完成（数据库）")
def done_todo(todo_id: int, session: Session = Depends(get_db)):
    row = session.get(TodoRow, todo_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"找不到编号为 {todo_id} 的待办")
    row.done = True
    session.commit()
    return TodoOut(id=row.id, task=row.task, done=row.done)


@router.delete("/{todo_id}", response_model=MessageOut, summary="删除待办（数据库）")
def delete_todo(todo_id: int, session: Session = Depends(get_db)):
    row = session.get(TodoRow, todo_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"找不到编号为 {todo_id} 的待办")
    session.delete(row)
    session.commit()
    return MessageOut(message=f"已删除 #{todo_id}")
