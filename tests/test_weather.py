"""单元测试 —— 用假客户端替代真实网络，测试完全离线、稳定、快速。"""

import unittest

from weather_app.client import WeatherClient
from weather_app.models import CityNotFoundError, Weather, WeatherFetchError
from weather_app.service import WeatherService


class FakeClient(WeatherClient):
    """测试替身：不联网，直接返回预设数据，并记录被调用次数。"""

    def __init__(self, data=None, error=None):
        self.data = data or {"temperature_2m": 21.5, "weather_code": 0, "time": "2026-12-24T12:00"}
        self.error = error
        self.call_count = 0

    def fetch(self, lat, lon):
        self.call_count += 1
        if self.error:
            raise self.error
        return self.data


class WeatherServiceTest(unittest.TestCase):
    def test_get_weather(self):
        service = WeatherService(FakeClient())
        w = service.get_weather("北京")
        self.assertIsInstance(w, Weather)
        self.assertEqual(w.city, "北京")
        self.assertEqual(w.temperature, 21.5)
        self.assertEqual(w.description, "晴")

    def test_cache_avoids_second_request(self):
        fake = FakeClient()
        service = WeatherService(fake)
        service.get_weather("上海")
        service.get_weather("上海")
        self.assertEqual(fake.call_count, 1)  # 只发了一次网络请求

    def test_refresh_after_clear_cache(self):
        fake = FakeClient()
        service = WeatherService(fake)
        service.get_weather("上海")
        service.clear_cache()
        service.get_weather("上海")
        self.assertEqual(fake.call_count, 2)

    def test_unknown_city_raises(self):
        service = WeatherService(FakeClient())
        with self.assertRaises(CityNotFoundError):
            service.get_weather("火星")

    def test_network_error_propagates(self):
        fake = FakeClient(error=WeatherFetchError("网络连接失败"))
        service = WeatherService(fake)
        with self.assertRaises(WeatherFetchError):
            service.get_weather("北京")

    def test_unknown_code_falls_back(self):
        fake = FakeClient(data={"temperature_2m": 10, "weather_code": 999, "time": "t"})
        w = WeatherService(fake).get_weather("广州")
        self.assertEqual(w.description, "未知天气")


if __name__ == "__main__":
    unittest.main()
