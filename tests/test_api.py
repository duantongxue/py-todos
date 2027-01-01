"""Web API 测试 —— 用 FastAPI 的 TestClient + 依赖覆盖，完全离线、不碰真实文件或网络。

核心技巧 app.dependency_overrides：
    把 deps.py 里返回真实对象的依赖函数，替换成返回假对象的函数。
    这就是前面几轮一直强调的「依赖注入」在 Web 框架里的落地形态。
"""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from todo_app.manager import TodoManager
from todo_app.storage import InMemoryStorage
from weather_app.client import WeatherClient
from weather_app.service import WeatherService

from web_api.app import app
from web_api.deps import get_todo_manager, get_weather_service


class FakeWeatherClient(WeatherClient):
    """不联网的假天气客户端。"""

    def fetch(self, lat, lon):
        return {"temperature_2m": 25.0, "weather_code": 0, "time": "2026-12-25T10:00"}


class ApiTest(unittest.TestCase):
    def setUp(self):
        # 每个测试用全新的内存待办管理器和假天气服务
        self.fake_manager = TodoManager(InMemoryStorage())
        self.fake_service = WeatherService(FakeWeatherClient())

        # 覆盖依赖：凡是需要 get_todo_manager / get_weather_service 的路由，
        # 都会拿到我们的假对象，而不是真实的 JSON 文件或 Open-Meteo 网络请求
        app.dependency_overrides[get_todo_manager] = lambda: self.fake_manager
        app.dependency_overrides[get_weather_service] = lambda: self.fake_service
        self.client = TestClient(app)

    def tearDown(self):
        # 清理覆盖，避免影响其他测试模块
        app.dependency_overrides.clear()

    def test_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok"})

    def test_create_and_list_todos(self):
        r = self.client.post("/todos", json={"task": "买菜"})
        self.assertEqual(r.status_code, 201)  # 创建成功应返回 201
        self.assertEqual(r.json(), {"id": 1, "task": "买菜", "done": False})

        r = self.client.get("/todos")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 1)

    def test_create_empty_task_rejected_by_pydantic(self):
        """空字符串违反 min_length=1，Pydantic 自动返回 422，业务层根本不会被调用。"""
        r = self.client.post("/todos", json={"task": ""})
        self.assertEqual(r.status_code, 422)

    def test_done_and_404(self):
        self.client.post("/todos", json={"task": "写报告"})
        r = self.client.post("/todos/1/done")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["done"])

        # 不存在的编号应返回 404
        r = self.client.post("/todos/999/done")
        self.assertEqual(r.status_code, 404)

    def test_delete_and_404(self):
        self.client.post("/todos", json={"task": "临时"})
        r = self.client.delete("/todos/1")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["message"], "已删除 #1")

        r = self.client.delete("/todos/999")
        self.assertEqual(r.status_code, 404)

    def test_weather_endpoint(self):
        r = self.client.get("/weather/北京")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["city"], "北京")
        self.assertEqual(data["description"], "晴")
        self.assertEqual(data["temperature"], 25.0)

    def test_weather_unknown_city_returns_400(self):
        r = self.client.get("/weather/火星")
        self.assertEqual(r.status_code, 400)

    def test_openapi_docs_available(self):
        """FastAPI 自动生成 OpenAPI 规范，可用它核对接口契约。"""
        r = self.client.get("/openapi.json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("/todos", r.json()["paths"])


if __name__ == "__main__":
    unittest.main()
