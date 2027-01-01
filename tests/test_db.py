"""数据库层测试 —— 含多进程并发测试，验证数据库解决了 JSON 文件的覆盖问题。"""

import multiprocessing
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import text

from db.orm import create_db_engine
from db.repository import SqliteTodoRepository
from todo_app.models import TodoNotFoundError


def _db_worker(db_path, task_name, barrier):
    """供多进程测试的 worker：每个进程各自打开同一个数据库文件写一条。"""
    repo = SqliteTodoRepository.from_path(db_path)
    barrier.wait()  # 两个进程同时开始写，制造最大竞争
    repo.add(task_name)
    repo.engine.dispose()  # 释放连接，Windows 下才能删除文件


class SqliteTodoRepositoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.repo = SqliteTodoRepository.from_path(self.db_path)

    def tearDown(self):
        # Windows 上 SQLite 文件被连接占用时无法删除，需先 dispose 释放连接池
        self.repo.engine.dispose()
        self.tmp.cleanup()

    def test_add_and_list(self):
        todo = self.repo.add("买菜")
        self.assertEqual(todo.id, 1)
        self.assertFalse(todo.done)
        self.assertEqual(len(self.repo.list()), 1)

    def test_autoincrement_id(self):
        a = self.repo.add("第一")
        b = self.repo.add("第二")
        self.assertEqual(b.id, a.id + 1)

    def test_done_and_remove(self):
        todo = self.repo.add("任务")
        self.repo.done(todo.id)
        self.assertTrue(self.repo.list()[0].done)
        self.repo.remove(todo.id)
        self.assertEqual(self.repo.list(), [])

    def test_not_found_raises(self):
        with self.assertRaises(TodoNotFoundError):
            self.repo.done(999)
        with self.assertRaises(TodoNotFoundError):
            self.repo.remove(999)

    def test_persistence_across_instances(self):
        """新建仓库实例（模拟重启程序）仍能读到已存数据。"""
        self.repo.add("持久化")
        another = SqliteTodoRepository.from_path(self.db_path)
        try:
            self.assertEqual(another.list()[0].task, "持久化")
        finally:
            another.engine.dispose()

    def test_wal_mode_enabled(self):
        """确认 WAL 模式已开启（读写并发的关键）。"""
        with self.repo.engine.connect() as conn:
            mode = conn.execute(text("PRAGMA journal_mode")).scalar()
        self.assertEqual(mode.lower(), "wal")

    def test_transaction_rollback_on_error(self):
        """事务失败时自动回滚，不会留下半截数据。"""
        from db.orm import TodoRow

        # 直接演示 _session 上下文管理器在异常时回滚
        with self.assertRaises(RuntimeError):
            with self.repo._session() as session:
                session.add(TodoRow(task="会被回滚"))
                raise RuntimeError("模拟中途出错")
        self.assertEqual(self.repo.list(), [])

    def test_multiprocess_concurrent_writes_no_loss(self):
        """关键验证：两个进程同时写，数据库下两条都在（JSON 文件会丢一条）。"""
        barrier = multiprocessing.Barrier(2)
        p1 = multiprocessing.Process(target=_db_worker, args=(self.db_path, "进程A", barrier))
        p2 = multiprocessing.Process(target=_db_worker, args=(self.db_path, "进程B", barrier))
        p1.start()
        p2.start()
        p1.join(timeout=20)
        p2.join(timeout=20)
        self.assertEqual(p1.exitcode, 0)
        self.assertEqual(p2.exitcode, 0)

        tasks = {t.task for t in self.repo.list()}
        self.assertEqual(tasks, {"进程A", "进程B"})  # 两条都保住了


if __name__ == "__main__":
    unittest.main()
