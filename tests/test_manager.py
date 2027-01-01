"""单元测试 —— 验证业务逻辑，用 InMemoryStorage 隔离测试，不碰真实文件。"""

import unittest

from todo_app.manager import TodoManager
from todo_app.models import TodoNotFoundError
from todo_app.storage import InMemoryStorage


class TodoManagerTest(unittest.TestCase):
    def setUp(self):
        # 每个测试前都拿到一个全新的管理器，互不干扰
        self.manager = TodoManager(InMemoryStorage())

    def test_add_and_list(self):
        todo = self.manager.add("买菜")
        self.assertEqual(todo.id, 1)
        self.assertEqual(todo.task, "买菜")
        self.assertFalse(todo.done)
        self.assertEqual(len(self.manager.list()), 1)

    def test_id_auto_increment(self):
        first = self.manager.add("第一件")
        second = self.manager.add("第二件")
        self.assertEqual(second.id, first.id + 1)

    def test_done(self):
        todo = self.manager.add("写报告")
        self.manager.done(todo.id)
        self.assertTrue(self.manager.list()[0].done)

    def test_done_not_found_raises(self):
        with self.assertRaises(TodoNotFoundError):
            self.manager.done(999)

    def test_remove(self):
        todo = self.manager.add("临时任务")
        self.manager.remove(todo.id)
        self.assertEqual(self.manager.list(), [])

    def test_persistence_via_shared_storage(self):
        storage = InMemoryStorage()
        m1 = TodoManager(storage)
        m1.add("持久化测试")
        # 用一个共享同一存储的新管理器模拟"重启程序后重新加载"
        m2 = TodoManager(storage)
        self.assertEqual(m2.list()[0].task, "持久化测试")


if __name__ == "__main__":
    unittest.main()
