"""网络层 —— 只负责和 Open-Meteo API 打交道，把网络细节封装起来。

这一版相比上一版的三处升级：
  1. 基类改用 ABC + @abstractmethod，在「创建对象时」就强制子类实现 fetch
  2. 底层请求接入 @retry，遇到瞬时网络故障自动重试
  3. 用 logging 记录重试过程，而不是把调试信息混进业务输出
"""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod

from .models import WeatherFetchError
from .resilience import retry

logger = logging.getLogger(__name__)

API_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 8  # 单次请求的超时秒数，防止网络卡住时程序永远等下去


class WeatherClient(ABC):
    """天气客户端的抽象接口。

    ABC = Abstract Base Class（抽象基类）。它和普通类的区别在于：
    被 @abstractmethod 标记的方法「必须由子类重写」，否则子类根本无法
    被实例化（在 WeatherClient() 或 SubClass() 时就会直接抛 TypeError）。

    好处是把「契约」固定下来：任何注入到 WeatherService 的客户端，都保证
    有 fetch(lat, lon) 这个方法，业务层可以放心调用，不必担心漏实现。
    """

    @abstractmethod
    def fetch(self, lat: float, lon: float) -> dict:
        """根据经纬度获取原始 current 数据字典。

        这里只写方法签名和文档字符串，不写实现（用 ... 占位即可）。
        具体的网络请求逻辑由子类 OpenMeteoClient 提供，
        而测试里的 FakeClient 则提供不联网的假实现。
        """
        ...


class OpenMeteoClient(WeatherClient):
    """通过标准库 urllib 调用 Open-Meteo，无需第三方依赖、无需 API Key。"""

    def __init__(self, timeout: float = TIMEOUT):
        # 超时时间做成可配置，测试时可调小，避免用例卡太久
        self.timeout = timeout

    def fetch(self, lat: float, lon: float) -> dict:
        """对外提供的统一入口：拿到 current 字典，并把所有异常归一为 WeatherFetchError。"""
        url = self._build_url(lat, lon)
        try:
            payload = self._request(url)
            return payload["current"]
        except WeatherFetchError:
            # _request 已经把 HTTP 错误包装过了，直接向上透传
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            # @retry 重试耗尽后，原始异常会冒泡到这里，统一转成业务异常。
            # 这样业务层只需认识 WeatherFetchError 一种异常，不必关心 urllib 的细节。
            raise WeatherFetchError(f"获取天气数据失败：{e}") from e
        except KeyError as e:
            # 响应 JSON 结构与预期不符（缺少 current 字段）
            raise WeatherFetchError(f"响应缺少 current 字段：{e}") from e

    @staticmethod
    def _build_url(lat: float, lon: float) -> str:
        """把参数编码成合法 URL。

        urlencode 会自动做百分号编码（例如空格变 %20、中文变 %E4...），
        绝不要手动用 f"{lat}&..." 拼字符串，否则遇到特殊字符就会出错。
        """
        params = urllib.parse.urlencode(
            {"latitude": lat, "longitude": lon, "current": "temperature_2m,weather_code"}
        )
        return f"{API_URL}?{params}"

    # 把「真正发请求」这一步单独拆出来加 @retry：
    # 只重试这个方法，而不是整个 fetch，这样 URL 构造等纯计算不会被重复执行。
    @retry(
        times=3,                     # 最多尝试 3 次（1 次正常 + 2 次重试）
        delay=0.5,                   # 第一次重试等 0.5 秒，第二次等 1 秒
        exceptions=(
            urllib.error.URLError,   # 网络不通、DNS 失败、超时都归这一类
            TimeoutError,            # 显式超时
            json.JSONDecodeError,    # 返回了损坏的 JSON（可能是临时性故障）
        ),
    )
    def _request(self, url: str) -> dict:
        """执行一次 HTTP GET 并解析 JSON，失败则交给 @retry 决定是否重试。

        关键设计：只有「想让 @retry 捕获」的异常才继续向外冒泡，
        这里只拦截「不想重试」的 HTTPError，把它转成 WeatherFetchError
        （不在 @retry 的 exceptions 列表里，因此不会被重试，直接结束）。

        一个容易踩的坑：HTTPError 是 URLError 的子类！
        如果不在这里单独拦住它，服务器返回 404/500 时也会被当成 URLError
        反复重试——但 4xx 是客户端错误，重试再多次也不会成功。
        其余 URLError / TimeoutError / JSONDecodeError 不捕获，冒泡给 @retry。
        """
        logger.info("请求天气数据：%s", url)
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            # from e 保留原始异常链：查看 traceback 时能看到「由哪个底层错误引起」
            raise WeatherFetchError(f"API 返回错误状态码：{e.code}") from e
