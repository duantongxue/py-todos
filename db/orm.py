"""ORM 模型与数据库连接管理（SQLAlchemy 2.0 风格）。

ORM = Object-Relational Mapping（对象关系映射）：
    把数据库表映射成 Python 类，把表中的一行映射成一个对象，
    于是可以像操作普通对象一样增删改查，而不用手写 SQL 字符串。

本模块负责三件事：
    1. 定义「表 -> 类」的映射（TodoRow）
    2. 创建引擎（Engine）—— 管理连接池与数据库方言
    3. 创建 Session 工厂 —— 每个 Session 代表一次「会话/事务单元」
"""

from pathlib import Path

from sqlalchemy import Boolean, Engine, Integer, String, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。

    DeclarativeBase 会维护一张注册表，记录所有继承它的类对应的表。
    create_all() 就是根据这张表把不存在的表建出来。
    """


class TodoRow(Base):
    """待办表映射。类名 TodoRow 对应表名 "todos"。"""

    __tablename__ = "todos"

    # Mapped[类型] + mapped_column(...) 是 SQLAlchemy 2.0 的推荐写法：
    # 既给类型检查器看，也告诉 SQLAlchemy 列的数据库类型与约束。
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # autoincrement=True：主键由数据库自动分配，
    # 彻底消灭了之前 TodoManager 里「self._next_id += 1」的并发竞态。
    task: Mapped[str] = mapped_column(String(255), nullable=False)
    done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


def create_db_engine(db_path: str | Path) -> Engine:
    """创建一个 SQLite 引擎。

    参数说明：
      - sqlite:///{db_path}：SQLite 的连接串，文件不存在会自动创建
      - check_same_thread=False：SQLite 默认禁止跨线程使用同一连接，
        FastAPI 的线程池会跨线程，故必须关掉这个限制（并发安全由 Session 保证）
      - timeout=30：写锁被占用时最多等待 30 秒再报错（busy_timeout），
        多个 worker 进程同时写时，让后来者排队而不是立刻失败
    """
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_pre_ping=True,  # 取连接前先探活，避免使用已失效连接
    )

    # 开启 WAL（Write-Ahead Logging）模式：
    # 读写可以并发进行，读者不会阻塞写者、写者也不会阻塞读者，
    # 比 SQLite 默认的 rollback journal 模式更适合 Web 应用。
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """根据引擎创建 Session 工厂。

    sessionmaker 返回的不是 Session 实例，而是一个「调用即产生新 Session」的工厂。
    事务边界由 repository 里的 session_factory.begin() 上下文管理器统一控制。
    """
    return sessionmaker(bind=engine)


def init_db(engine: Engine) -> None:
    """建表（如果尚未存在）。checkfirst=True 避免重复建表报错。"""
    Base.metadata.create_all(bind=engine, checkfirst=True)
