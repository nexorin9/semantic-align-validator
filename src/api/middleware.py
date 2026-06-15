"""API 鉴权中间件（stub）"""
import os
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """
    API Key 鉴权 stub。

    当前实现：检查 X-API-Key header，若未提供或值不匹配则返回 401。
    生产环境可替换为 JWT 验签、OAuth2 token 验证或数据库/Redis 中的 key 校验。

    配置方式（环境变量）：
        API_KEYS=key1,key2,key3   # 逗号分隔的允许列表
        AUTH_ENABLED=true         # 设为 false 可临时关闭鉴权（仅用于开发/测试）
    """

    def __init__(self, app, exclude_paths: list[str] | None = None, **kwargs):
        super().__init__(app, **kwargs)
        self._exclude_paths = exclude_paths or [
            "/", "/health", "/ready", "/docs", "/openapi.json",
            "/api/v1/health", "/api/v1/ready", "/api/v1/docs", "/api/v1/openapi.json",
            "/static",
        ]
        self._enabled = os.environ.get("AUTH_ENABLED", "true").lower() == "true"
        self._valid_keys: set[str] = set(
            k.strip() for k in os.environ.get("API_KEYS", "").split(",") if k.strip()
        )

    async def dispatch(self, request: Request, call_next):
        # 不在排除列表中的路径才需要鉴权
        if request.url.path == "/" or any(request.url.path.startswith(p) for p in self._exclude_paths if p != "/"):
            return await call_next(request)

        if not self._enabled:
            return await call_next(request)

        # 检查 X-API-Key header
        api_key = request.headers.get("X-API-Key", "")
        if not api_key or api_key not in self._valid_keys:
            return JSONResponse(
                status_code=401,
                content={"detail": "未提供有效的 API Key（X-API-Key header）"}
            )

        return await call_next(request)
