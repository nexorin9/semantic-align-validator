"""FastAPI 主入口"""
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.api.middleware import APIKeyAuthMiddleware


app = FastAPI(
    title="语义对齐验证 API",
    description="医技AI临床语义对齐验证框架接口",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Key 鉴权中间件（health/ready/docs 等公开路径在 middleware.py 中排除）
app.add_middleware(APIKeyAuthMiddleware)


# 全局异常处理器：返回结构化错误 JSON
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """捕获所有未处理异常，返回结构化错误 JSON，避免堆栈信息泄露。"""
    # 已知业务异常类型，提取友好消息
    if hasattr(exc, "args") and exc.args:
        detail = str(exc.args[0])
    else:
        detail = "内部服务器错误"

    return JSONResponse(
        status_code=500,
        content={
            "error": detail,
            "type": type(exc).__name__,
            "path": str(request.url.path),
        },
    )

# 挂载静态文件（前端构建产物）
frontend_dist = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/static", StaticFiles(directory=frontend_dist, html=True), name="static")

# 注册路由
app.include_router(router)

# SPA fallback: 所有非 API 路由（/、/reports、/report/:id 等）回退到 index.html
# 注意：此路由须在 API 路由注册之后，否则会拦截 /api/v1/* 路径
from fastapi.responses import FileResponse


@app.get("/{path:path}")
async def serve_frontend(path: str):
    """SPA fallback: 所有未匹配的路由返回 index.html，由前端 react-router 处理"""
    index_path = os.path.join(frontend_dist, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    from fastapi import HTTPException
    raise HTTPException(status_code=404, detail="Frontend not found")


@app.get("/")
async def root():
    return {"message": "语义对齐验证 API", "version": "1.0.0", "docs": "/docs"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)