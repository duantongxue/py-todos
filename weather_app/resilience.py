"""容错工具：带指数退避（exponential backoff）的重试装饰器。

实际开发中，网络请求、数据库访问等「外部依赖」经常出现瞬时故障
（连接超时、短暂抖动）。重试机制能让程序自动恢复，而不是一失败就崩。
"""

import functools
import logging
import time
from typing import Callable, Tuple, Type, TypeVar

# 每个模块用自己的 logger，而不是直接用 logging.warning(...)。
# 这样日志会带上模块名，方便定位问题，也便于在入口统一配置输出格式。
logger = logging.getLogger(__name__)

# TypeVar 是一个「类型变量」：表示「传入函数返回什么类型，装饰器返回的
# 新函数就还是什么类型」。配合 Callable[..., T] 使用，能让类型检查器
# （如 mypy / PyCharm）保留原函数的返回类型信息，而不是退化成 Any。
T = TypeVar("T")


def retry(
    times: int = 3,
    delay: float = 0.5,
    exceptions: Tuple[Type[BaseException], ...] = (Exception,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """返回一个「带重试能力」的装饰器。

    这是一个「带参数的装饰器」，所以有三层嵌套函数，各层职责不同：

    第 1 层 retry(times, delay, exceptions)
        —— 在「装饰时」执行一次，负责接收配置参数，返回真正的装饰器。
    第 2 层 decorator(func)
        —— 在「装饰时」执行一次，接收被装饰的函数，返回替代它的新函数 wrapper。
    第 3 层 wrapper(*args, **kwargs)
        —— 在「每次调用被装饰函数时」执行，里面才是重试逻辑。

    参数:
        times:      最多尝试几次（含第一次），例如 3 表示「1 次正常 + 2 次重试」
        delay:      第一次重试前的等待秒数，之后按 2 倍递增（指数退避）
        exceptions: 只对哪些异常重试；其他异常会直接向外抛出，不做重试
    """
    # ---------- 第 2 层：接收要装饰的函数 ----------
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        # @functools.wraps(func) 的作用：
        # 把原函数的 __name__、__doc__、__annotations__ 等元信息复制到 wrapper 上。
        # 否则 func 被 wrapper 替换后，函数名会变成 "wrapper"，
        # 帮助文档、调试信息、部分框架（如 FastAPI）都会受影响。
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            # 从第 1 次到第 times 次循环尝试
            for attempt in range(1, times + 1):
                try:
                    # 调用原函数；一旦成功就直接返回结果，循环结束
                    return func(*args, **kwargs)
                except exceptions as exc:
                    # 已经用完所有次数：不再等待，把异常原样抛给调用方。
                    # 注意这里用裸 raise（而不是 raise exc），
                    # 能保留原始 traceback，方便排查根因。
                    if attempt == times:
                        logger.error(
                            "%s 失败 %d 次后放弃：%s",
                            func.__name__,
                            times,
                            exc,
                        )
                        raise

                    # 指数退避：第 1 次失败等 delay，第 2 次等 2*delay，第 3 次等 4*delay...
                    # 为什么要递增等待？给外部系统恢复的时间，避免「重试风暴」
                    # 在短时间内反复冲击已经过载的服务器。
                    wait = delay * (2 ** (attempt - 1))
                    logger.warning(
                        "%s 第 %d 次失败（%s），%.2f 秒后重试",
                        func.__name__,
                        attempt,
                        exc,
                        wait,
                    )
                    time.sleep(wait)

            # 理论上走不到这里：因为最后一次要么 return，要么 raise。
            # 但加上这行能让类型检查器确认所有分支都有返回值。
            raise RuntimeError("unreachable")

        return wrapper

    return decorator
