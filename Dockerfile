# ============================================================================
# Dockerfile —— 描述如何把 Python 项目打包成一个可运行的镜像
#
# 镜像（Image）= 静态模板，层（Layer）叠加而成
# 容器（Container）= 镜像运行起来的实例
#
# 这里用「多阶段构建（multi-stage build）」：
#   构建阶段装编译工具，运行阶段只留精简的运行环境，
#   最终镜像更小、攻击面更小。
# ============================================================================

# ---------- 阶段 1：构建依赖 ----------
# AS builder 给这个阶段起名字，后面可以用 COPY --from=builder 引用
FROM python:3.12-slim AS builder

# 安装编译依赖（某些 Python 包需要 gcc 编译 C 扩展）
# && 串起来是为了减少镜像层数；rm -rf /var/lib/apt/lists/* 清理缓存缩小体积
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

# 在构建阶段创建虚拟环境，把依赖装进去
WORKDIR /build
RUN python -m venv /opt/venv
# 把 venv/bin 加到 PATH，后续 pip / python 都会用虚拟环境里的
ENV PATH="/opt/venv/bin:$PATH"

# 关键优化：先只复制 requirements.txt 并装依赖。
# Docker 按层缓存：只要 requirements.txt 没变，这一层就能命中缓存，
# 不用每次改代码都重装一遍依赖，构建速度快很多。
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---------- 阶段 2：运行环境 ----------
FROM python:3.12-slim AS runtime

# 只从构建阶段拷贝虚拟环境，不带 gcc 等编译工具
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# 设置环境变量：
# PYTHONDONTWRITEBYTECODE=1 不生成 __pycache__，减少镜像垃圾
# PYTHONUNBUFFERED=1        让 print/log 立刻输出，方便看容器日志
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 创建非 root 用户运行程序（安全最佳实践：容器被攻破也拿不到 root 权限）
RUN useradd --create-home --shell /bin/bash appuser

WORKDIR /app

# 先复制项目代码。.dockerignore 会排除 __pycache__、*.db、测试等无关文件
COPY --chown=appuser:appuser . .

# 数据目录：SQLite 数据库文件放这里，由 volume 持久化（见 docker-compose.yml）。
# 必须在切换到 appuser「之前」以 root 身份创建并授权：
# /app 目录属主是 root，若切到 appuser 后再 mkdir 会因无写权限而失败。
RUN mkdir -p /app/data && chown -R appuser:appuser /app/data
ENV DATA_DIR=/app/data

# 切换到普通用户
USER appuser

# 暴露端口：只是「声明」容器监听 8000，真正映射靠 -p 或 compose 的 ports
EXPOSE 8000

# 健康检查：Docker 定期执行这个命令，判断容器是否健康
# 比单纯依赖进程存活更可靠（进程在但接口卡死也能检测出来）
# --workers 2 在 WSL2 下启动可能耗时 30s+，start-period 给足 60s 宽限，
# 避免启动慢被误判 unhealthy（compose 里也同步放宽了健康检查参数）。
HEALTHCHECK --interval=15s --timeout=10s --start-period=60s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

# 容器启动命令。
# --host 0.0.0.0 必须写：默认只监听 127.0.0.1，容器外部访问不到
# --workers 2    启动两个工作进程；配合 SQLite 的 WAL + busy_timeout 可处理并发
#                （呼应前面数据库章节：多 worker 共享同一 DB 文件靠事务协调）
CMD ["uvicorn", "web_api.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
