"""依赖注入容器 —— 把「业务对象怎么创建」集中管理，方便复用与测试替换。

FastAPI 的依赖注入系统（Depends）和我们在 todo_app / weather_app 里手写的
「构造函数注入」是同一思想：业务层不自己 new 依赖，而是由外部提供。
这样在写接口测试时，只需覆盖这里的依赖，就能换成假实现，不碰真实文件或网络。
"""

import os
from pathlib import Path

from todo_app.manager import TodoManager
from todo_app.storage import JsonStorage
from weather_app.client import OpenMeteoClient
from weather_app.service import WeatherService

# Web 服务使用独立的数据文件，避免和 04_todo_cli.py 的演示数据混在一起。
# 与 db_router.py 一致：容器部署时从 DATA_DIR（挂载卷）读取，本地开发回退到代码目录。
DATA_DIR = os.environ.get("DATA_DIR")
WEB_DB_FILE = (
    Path(DATA_DIR) / "todos.json"
    if DATA_DIR
    else Path(__file__).resolve().parent / "todos.json"
)

# 单例：整个进程共享同一个 TodoManager，才能跨请求保留待办数据。
# 若每次请求都新建一个，数据会「读到旧文件 -> 覆盖写回」，导致互相覆盖。
_todo_manager = TodoManager(JsonStorage(WEB_DB_FILE))

# WeatherService 自带缓存且无状态副作用，也做成单例复用
_weather_service = WeatherService(OpenMeteoClient())


def get_todo_manager() -> TodoManager:
    """供 Depends 调用的工厂函数，返回共享的 TodoManager。"""
    return _todo_manager


def get_weather_service() -> WeatherService:
    """供 Depends 调用的工厂函数，返回共享的 WeatherService。"""
    return _weather_service
