"""调用公开天气 API 的分层示例包。"""

from .client import OpenMeteoClient, WeatherClient
from .models import CityNotFoundError, Weather, WeatherError, WeatherFetchError
from .service import WeatherService

__all__ = [
    "Weather",
    "WeatherError",
    "CityNotFoundError",
    "WeatherFetchError",
    "WeatherClient",
    "OpenMeteoClient",
    "WeatherService",
]
