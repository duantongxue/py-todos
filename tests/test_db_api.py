"""数据库版 API 测试 —— 覆盖 get_db 依赖，指向临时 SQLite 文件。"""

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from db.orm import create_db_engine, create_session_factory, init_db
from web_api.app import app
from web_api.db_router import get_db


class DbApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        engine = create_db_engine(Path(self.tmp.name) / "api_test.db")
        init_db(engine)
        self.SessionLocal = create_session_factory(engine)
        self.engine = engine

        def override_get_db():
            session = self.SessionLocal()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmp.cleanup()

    def test_crud_via_db_router(self):
        # 新增
        r = self.client.post("/db/todos", json={"task": "数据库任务"})
        self.assertEqual(r.status_code, 201)
        todo_id = r.json()["id"]

        # 查询
        r = self.client.get("/db/todos")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 1)
        self.assertEqual(r.json()[0]["task"], "数据库任务")

        # 完成
        r = self.client.post(f"/db/todos/{todo_id}/done")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["done"])

        # 删除 + 404
        r = self.client.delete(f"/db/todos/{todo_id}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/db/todos").json(), [])
        self.assertEqual(self.client.delete(f"/db/todos/{todo_id}").status_code, 404)

    def test_empty_task_rejected(self):
        self.assertEqual(self.client.post("/db/todos", json={"task": ""}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
