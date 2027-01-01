"""FastAPI 应用 —— Web 适配层，只负责 HTTP 路由与状态码，业务逻辑全部委托给业务层。

启动方式：
    uvicorn web_api.app:app --reload
含义：web_api.app 模块里的 app 对象，--reload 表示改代码后自动重启（开发用）。

启动后访问：
    http://127.0.0.1:8000/docs      -> 自动生成的 Swagger 交互文档（可直接点按钮测试）
    http://127.0.0.1:8000/openapi.json -> OpenAPI 规范 JSON
"""

from fastapi import Depends, FastAPI, HTTPException, status

from todo_app.manager import TodoManager
from todo_app.models import TodoNotFoundError
from weather_app.models import WeatherError
from weather_app.service import WeatherService

from .db_router import router as db_todos_router
from .deps import get_todo_manager, get_weather_service
from .schemas import MessageOut, TodoCreate, TodoOut, WeatherOut

# 创建应用实例，title / description 会显示在 Swagger 文档顶部
app = FastAPI(title="学习用待办 + 天气 API", version="1.0.0")

# 挂载数据库版路由（/db/todos），与 JSON 文件版（/todos）并存供对照
app.include_router(db_todos_router)


# ---------- 待办相关路由 ----------

@app.get("/todos", response_model=list[TodoOut], summary="列出所有待办")
def list_todos(manager: TodoManager = Depends(get_todo_manager)):
    """GET /todos -> 返回待办列表。"""
    return manager.list()  # 返回 Todo 对象列表，Pydantic 会按 TodoOut 转成 JSON


@app.post(
    "/todos",
    response_model=TodoOut,
    status_code=status.HTTP_201_CREATED,  # 创建成功标准返回 201
    summary="新增待办",
)
def create_todo(payload: TodoCreate, manager: TodoManager = Depends(get_todo_manager)):
    """POST /todos，请求体 {"task": "买菜"} -> 返回新建的待办。"""
    # payload 已由 Pydantic 校验过，task 一定是非空字符串
    return manager.add(payload.task)


@app.post("/todos/{todo_id}/done", response_model=TodoOut, summary="标记完成")
def done_todo(todo_id: int, manager: TodoManager = Depends(get_todo_manager)):
    """路径参数 todo_id 会被 FastAPI 自动转成 int，传非数字会返回 422。"""
    try:
        return manager.done(todo_id)
    except TodoNotFoundError as e:
        # 把业务异常转成 HTTP 404，并带清晰的错误信息
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e


@app.delete("/todos/{todo_id}", response_model=MessageOut, summary="删除待办")
def delete_todo(todo_id: int, manager: TodoManager = Depends(get_todo_manager)):
    """DELETE /todos/1 -> 删除编号 1 的待办。"""
    try:
        manager.remove(todo_id)
    except TodoNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e
    return MessageOut(message=f"已删除 #{todo_id}")


# ---------- 天气相关路由 ----------

@app.get("/weather/{city}", response_model=WeatherOut, summary="查询城市天气")
def get_weather(city: str, service: WeatherService = Depends(get_weather_service)):
    """GET /weather/北京 -> 返回该城市实时天气。"""
    try:
        return service.get_weather(city)
    except WeatherError as e:
        # 城市不支持、网络失败都归为 WeatherError，这里统一转成 400/502 一类响应
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


@app.get("/health", summary="健康检查")
def health():
    """简单的存活探针，部署和监控常用。"""
    return {"status": "ok"}
