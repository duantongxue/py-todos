"""命令行入口 —— 只负责解析参数、配置日志、调用业务层、展示结果。"""

import argparse
import logging

from .client import OpenMeteoClient
from .models import WeatherError
from .service import WeatherService


def setup_logging(verbose: bool = False) -> None:
    """统一配置日志输出。

    logging.basicConfig 只在根 logger 还没配置过时生效，所以放在程序入口调用一次。
    - level: 低于该级别的日志不显示。DEBUG < INFO < WARNING < ERROR < CRITICAL
      默认 WARNING（只显示重试警告和错误），加 -v 时降到 INFO（连每次请求都打印）。
    - format: 日志格式，包含时间、级别、logger 名（%(name)s）、消息。
    """
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        format="%(levelname)s [%(name)s] %(message)s",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="查询城市实时天气")
    parser.add_argument("city", help="城市名，如 北京、上海、东京")
    parser.add_argument("--refresh", action="store_true", help="跳过缓存重新请求")
    parser.add_argument("-v", "--verbose", action="store_true", help="显示详细请求日志")
    args = parser.parse_args()

    setup_logging(verbose=args.verbose)

    # 组装依赖：把具体实现注入业务层。要换成假客户端做测试，只需改这一行。
    service = WeatherService(OpenMeteoClient())
    if args.refresh:
        service.clear_cache()

    try:
        w = service.get_weather(args.city)
    except WeatherError as e:
        # 业务异常统一在这里转成友好提示，不把 traceback 暴露给普通用户
        print(f"查询失败：{e}")
        return

    print(f"{w.city}  {w.time}")
    print(f"温度：{w.temperature:.1f} °C")
    print(f"天气：{w.description}（代码 {w.weather_code}）")


if __name__ == "__main__":
    main()
