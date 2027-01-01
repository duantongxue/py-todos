"""数据模型、异常与天气代码映射。"""

from dataclasses import dataclass


class WeatherError(Exception):
    """天气业务异常基类。"""


class CityNotFoundError(WeatherError):
    """输入了不支持的城市时抛出。"""


class WeatherFetchError(WeatherError):
    """请求天气 API 失败时抛出。"""


# WMO 天气代码 -> 中文描述，参考 https://open-meteo.com/en/docs
WMO_CODES = {
    0: "晴",
    1: "大部晴朗",
    2: "局部多云",
    3: "阴",
    45: "雾",
    48: "冻雾",
    51: "小毛毛雨",
    53: "毛毛雨",
    55: "大毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    80: "小阵雨",
    81: "阵雨",
    82: "强阵雨",
    95: "雷阵雨",
    96: "雷阵雨伴冰雹",
    99: "强雷暴伴冰雹",
}


@dataclass
class Weather:
    """一条天气数据。"""

    city: str
    temperature: float
    weather_code: int
    description: str
    time: str
