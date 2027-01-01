# ============================================================================
# deploy.ps1 —— 本机一键部署脚本（模拟生产服务器上 CD 的执行流程）
#
# 用法：
#   .\deploy.ps1                                  本地构建并部署（开发调试用）
#   .\deploy.ps1 -Image "ghcr.io/user/repo:main"  拉取 CI 推送的镜像部署（生产 CD 用）
#   .\deploy.ps1 -Rollback                        回滚到上一次成功部署的镜像
#
# 关于 -Image（一次构建，到处部署）：
#   CI 已经把测试通过的镜像推送到 GHCR，部署时直接拉同一个镜像，
#   而不是在本机重新 build，保证「测的就是上的」。
#   前提：GHCR 包设为 Public（方案 A），这样 docker pull 免登录。
#
# 一份规范的部署流水线通常包含：
#   1. 部署前备份当前版本（用于失败回滚）
#   2. 配置校验
#   3. 构建/拉取新镜像
#   4. 滚动启动容器
#   5. 健康检查门禁（等所有服务 healthy 才算部署成功）
#   6. 冒烟测试（发真实请求验证核心接口）
#   7. 任一步失败 -> 自动回滚到旧版本
# ============================================================================

param(
    [switch]$Rollback,      # 回滚开关
    [string]$Image = ""     # 可选：从仓库拉取的镜像地址，如 ghcr.io/user/repo:main
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot   # 无论从哪个目录调用，都切到脚本所在项目根目录

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "    [OK] $msg" -ForegroundColor Green }
function Write-Fail($msg) { Write-Host "    [FAIL] $msg" -ForegroundColor Red }

# 执行外部命令并检查退出码，非零则抛异常（PowerShell 默认不会因外部命令失败而中断）
function Invoke-Checked {
    param([string]$Command)
    Invoke-Expression $Command
    if ($LASTEXITCODE -ne 0) {
        throw "命令执行失败 (exit $LASTEXITCODE): $Command"
    }
}

# ---------- 回滚模式 ----------
if ($Rollback) {
    Write-Step "回滚到上一次成功部署的版本"
    if (-not (docker image inspect py-stu-web:prev 2>$null)) {
        throw "找不到 py-stu-web:prev 镜像，无法回滚"
    }
    # 把备份镜像重新标记为 latest，再用 --no-build 启动（不重新构建）
    docker tag py-stu-web:prev py-stu-web:latest
    Invoke-Checked "docker compose up -d --no-build"
    Write-Ok "已切回旧版本"
    exit 0
}

# ---------- 正常部署流程 ----------
try {
    # 1. 备份当前版本：若旧镜像存在，打一个 :prev 标签
    Write-Step "1/6 备份当前版本用于回滚"
    if (docker image inspect py-stu-web:latest 2>$null) {
        docker tag py-stu-web:latest py-stu-web:prev
        Write-Ok "已备份 py-stu-web:latest -> py-stu-web:prev"
    } else {
        Write-Ok "首次部署，无需备份"
    }

    # 2. 配置校验：先检查 compose 文件语法，避免构建到一半才发现配置错
    Write-Step "2/6 校验 compose 配置"
    Invoke-Checked "docker compose config --quiet"
    Write-Ok "配置合法"

    # 3. 获取镜像：
    #    - 传了 -Image：拉取 CI 推送到 GHCR 的镜像，标记为 compose 使用的 py-stu-web:latest
    #    - 未传 -Image：本地构建（开发调试用）
    if ($Image) {
        Write-Step "3/6 拉取 CI 推送的镜像：$Image"
        Invoke-Checked "docker pull $Image"
        Invoke-Checked "docker tag $Image py-stu-web:latest"
        Write-Ok "已拉取并标记为 py-stu-web:latest"
    } else {
        Write-Step "3/6 本地构建应用镜像"
        Invoke-Checked "docker compose build"
    }

    # 4. 启动/重建容器
    #    --no-build 确保 up 不再重新构建，直接用第 3 步准备好的 py-stu-web:latest
    Write-Step "4/6 启动服务"
    Invoke-Checked "docker compose up -d --no-build"

    # 5. 健康检查门禁：轮询等待所有服务 healthy，最多等 60 秒
    Write-Step "5/6 等待服务健康"
    $ready = $false
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Seconds 3
        $status = docker compose ps --format json | ConvertFrom-Json
        $allHealthy = ($status.Count -ge 2) -and
                      (($status | Where-Object { $_.State -ne "running" }).Count -eq 0) -and
                      (($status | Where-Object { $_.Health -ne "healthy" }).Count -eq 0)
        if ($allHealthy) { $ready = $true; break }
        Write-Host "    等待中... ($((($i+1)*3))s)"
    }
    if (-not $ready) { throw "服务未能在 60 秒内全部达到 healthy" }
    Write-Ok "所有服务 healthy"

    # 6. 冒烟测试：请求核心接口，验证部署后真的可用
    Write-Step "6/6 冒烟测试"
    $nginx = Invoke-RestMethod "http://localhost/nginx-health"
    if ($nginx -notmatch "nginx ok") { throw "Nginx 健康检查异常" }
    $health = Invoke-RestMethod "http://localhost/health"
    if ($health.status -ne "ok") { throw "后端健康检查异常" }
    $null = Invoke-RestMethod "http://localhost/db/todos"
    Write-Ok "Nginx / 后端 / 数据库接口均正常"

    Write-Host "`n部署成功！访问 http://localhost/docs 查看 API 文档" -ForegroundColor Green
    docker compose ps
}
catch {
    Write-Fail "部署失败：$($_.Exception.Message)"
    Write-Host "正在自动回滚到上一版本..." -ForegroundColor Yellow
    try {
        if (docker image inspect py-stu-web:prev 2>$null) {
            docker tag py-stu-web:prev py-stu-web:latest
            Invoke-Checked "docker compose up -d --no-build"
            Write-Ok "已回滚到旧版本"
        } else {
            Write-Host "无历史版本可回滚，请检查日志：docker compose logs" -ForegroundColor Yellow
        }
    } catch {
        Write-Fail "回滚也失败：$($_.Exception.Message)"
    }
    exit 1
}
