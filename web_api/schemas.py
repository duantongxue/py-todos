"""请求/响应数据模型（Pydantic Schema）—— 定义 HTTP 接口的「数据契约」。

Pydantic v2 会在请求进入时自动做：
  1. 类型校验（如 id 必须是 int，否则返回 422）
  2. 数据转换（如 "123" -> 123）
  3. 序列化响应为 JSON
  4. 自动生成 OpenAPI 文档和交互式 Swagger UI

这就是 FastAPI 相比手写 Flask 视图更省心的核心：一份模型，校验、文档、序列化全包。
"""

from pydantic import BaseModel, Field


class TodoCreate(BaseModel):
    """POST /todos 的请求体：只需提供待办内容。"""

    # Field 可加约束：min_length=1 表示不允许空字符串，否则 422
    task: str = Field(min_length=1, description="待办内容")


class TodoOut(BaseModel):
    """待办的响应体。注意 id 由服务端生成，客户端不提供。"""

    id: int
    task: str
    done: bool


class WeatherOut(BaseModel):
    """天气查询的响应体。"""

    city: str
    temperature: float
    weather_code: int
    description: str
    time: str


class MessageOut(BaseModel):
    """通用消息响应（如删除成功）。"""

    message: str
