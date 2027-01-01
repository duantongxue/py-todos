"""测试重试装饰器与 ABC 接口 —— 重点演示如何「不真的等待」地测试重试逻辑。"""

import unittest
from unittest.mock import patch

from weather_app.client import OpenMeteoClient, WeatherClient
from weather_app.models import WeatherFetchError
from weather_app.resilience import retry


class RetryDecoratorTest(unittest.TestCase):
    def test_success_first_try_no_retry(self):
        """第一次就成功时，函数只该被调用一次。"""
        calls = []

        @retry(times=3, delay=0)
        def flaky():
            calls.append(1)
            return "ok"

        self.assertEqual(flaky(), "ok")
        self.assertEqual(len(calls), 1)

    def test_retry_then_success(self):
        """前两次失败、第三次成功，应被调用 3 次并返回正确结果。"""
        calls = []

        @retry(times=3, delay=0, exceptions=(ValueError,))
        def flaky():
            calls.append(1)
            if len(calls) < 3:
                raise ValueError("临时故障")
            return "recovered"

        # patch 掉 time.sleep，让测试不必真的等待（也避免拖慢测试）
        with patch("weather_app.resilience.time.sleep"):
            self.assertEqual(flaky(), "recovered")
        self.assertEqual(len(calls), 3)

    def test_exhaust_retries_raises(self):
        """重试次数用尽后，应把最后的异常原样抛出。"""
        calls = []

        @retry(times=2, delay=0, exceptions=(ValueError,))
        def always_fail():
            calls.append(1)
            raise ValueError("一直失败")

        with patch("weather_app.resilience.time.sleep"):
            with self.assertRaises(ValueError):
                always_fail()
        self.assertEqual(len(calls), 2)  # 最多尝试 times 次

    def test_non_retryable_exception_passes_immediately(self):
        """不在 exceptions 列表里的异常应立即抛出，一次都不重试。"""
        calls = []

        @retry(times=3, delay=0, exceptions=(ValueError,))
        def raise_key_error():
            calls.append(1)
            raise KeyError("不该重试")

        with self.assertRaises(KeyError):
            raise_key_error()
        self.assertEqual(len(calls), 1)

    def test_wraps_preserves_metadata(self):
        """@functools.wraps 应保留原函数的名字和文档字符串。"""

        @retry(times=2, delay=0)
        def my_func():
            """这是原函数的文档。"""
            return 1

        self.assertEqual(my_func.__name__, "my_func")
        self.assertEqual(my_func.__doc__, "这是原函数的文档。")


class AbstractInterfaceTest(unittest.TestCase):
    def test_cannot_instantiate_abstract_base(self):
        """ABC 接口不能被直接实例化，否则应在创建时就报错。"""
        with self.assertRaises(TypeError):
            WeatherClient()

    def test_subclass_must_implement_fetch(self):
        """子类若没实现 fetch，同样无法实例化。"""
        class IncompleteClient(WeatherClient):
            pass

        with self.assertRaises(TypeError):
            IncompleteClient()

    def test_concrete_client_is_instance(self):
        """实现了 fetch 的子类可以正常创建。"""
        client = OpenMeteoClient()
        self.assertIsInstance(client, WeatherClient)


class HttpErrorNotRetriedTest(unittest.TestCase):
    """验证「HTTP 4xx 不重试」这条设计：用 mock 模拟 urlopen 抛出 HTTPError。"""

    def test_http_error_not_retried(self):
        import io
        import urllib.error

        # 用假响应对象模拟 HTTPError（需要构造 fp、code、msg、hdrs）
        err = urllib.error.HTTPError(
            url="http://fake",
            code=400,
            msg="Bad Request",
            hdrs={},
            fp=io.BytesIO(b""),
        )
        client = OpenMeteoClient()
        with patch("weather_app.client.urllib.request.urlopen", side_effect=err) as mock_get:
            with self.assertRaises(WeatherFetchError):
                client.fetch(39.9, 116.4)
        # 关键断言：只请求了 1 次，没有因为 URLError 继承关系而被重试
        self.assertEqual(mock_get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
