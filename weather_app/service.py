"""业务层 —— 城市解析、结果组装、缓存，完全不碰网络细节。"""

from .client import WeatherClient
from .models import CityNotFoundError, Weather, WMO_CODES

# 常用城市 -> (纬度, 经度)。真实项目里这一般来自数据库或 geocoding API
CITIES = {
    "北京": (39.9042, 116.4074),
    "上海": (31.2304, 121.4737),
    "广州": (23.1291, 113.2644),
    "深圳": (22.5431, 114.0579),
    "成都": (30.5728, 104.0668),
    "杭州": (30.2741, 120.1551),
    "东京": (35.6762, 139.6503),
    "伦敦": (51.5074, -0.1278),
    "纽约": (40.7128, -74.0060),
}


class WeatherService:
    """通过构造函数注入 WeatherClient，测试时可换成假客户端。"""

    def __init__(self, client: WeatherClient):
        self.client = client
        self._cache: dict[str, Weather] = {}  # 简单内存缓存，避免重复请求

    def get_weather(self, city: str) -> Weather:
        # 命中缓存直接返回，不再发网络请求
        if city in self._cache:
            return self._cache[city]

        if city not in CITIES:
            raise CityNotFoundError(f"暂不支持城市「{city}」，可用：{', '.join(CITIES)}")

        lat, lon = CITIES[city]
        raw = self.client.fetch(lat, lon)
        code = raw["weather_code"]
        weather = Weather(
            city=city,
            temperature=raw["temperature_2m"],
            weather_code=code,
            description=WMO_CODES.get(code, "未知天气"),
            time=raw["time"],
        )
        self._cache[city] = weather
        return weather

    def clear_cache(self) -> None:
        self._cache.clear()
