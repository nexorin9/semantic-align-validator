"""API 健康检查与鉴权中间件测试"""
import os
import pytest
import asyncio
from httpx import ASGITransport, AsyncClient
from starlette.applications import Starlette
from starlette.routing import Route, Router
from starlette.responses import JSONResponse
from starlette.middleware import Middleware

from src.api.main import app
from src.api.middleware import APIKeyAuthMiddleware


def make_test_app(api_keys: str = "", auth_enabled: str = "true", exclude_paths: list[str] | None = None):
    """创建配置了指定鉴权参数的独立测试 app"""
    os.environ["API_KEYS"] = api_keys
    os.environ["AUTH_ENABLED"] = auth_enabled

    async def dummy_handler(request):
        return JSONResponse({"ok": True})

    routes = [
        Route("/protected", dummy_handler),
        Route("/health", dummy_handler),
        Route("/ready", dummy_handler),
    ]
    middleware = []
    if exclude_paths is not None:
        middleware.append(Middleware(APIKeyAuthMiddleware, exclude_paths=exclude_paths))
    else:
        middleware.append(Middleware(APIKeyAuthMiddleware))

    return Starlette(routes=routes, middleware=middleware)


class TestHealthEndpoints:
    """健康检查端点（无需鉴权）"""

    @pytest.mark.asyncio
    async def test_health_ok(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/health")
            assert response.status_code == 200
            assert response.json()["status"] == "ok"

    @pytest.mark.asyncio
    async def test_ready_when_db_available(self):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/ready")
            assert response.status_code == 200
            data = response.json()
            assert "ready" in data


class TestAuthMiddleware:
    """API Key 鉴权中间件"""

    @pytest.mark.asyncio
    async def test_protected_route_without_key_returns_401(self):
        test_app = make_test_app(api_keys="valid-key-001", auth_enabled="true")
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/protected")
            assert response.status_code == 401
            assert "API Key" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_protected_route_with_invalid_key_returns_401(self):
        test_app = make_test_app(api_keys="valid-key-001", auth_enabled="true")
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/protected", headers={"X-API-Key": "wrong-key"})
            assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_protected_route_with_valid_key_succeeds(self):
        test_app = make_test_app(api_keys="test-key-001,test-key-002", auth_enabled="true")
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/protected", headers={"X-API-Key": "test-key-001"})
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_health_not_blocked_without_key(self):
        """health 端点在排除列表中，无需 API Key 即可访问"""
        test_app = make_test_app(api_keys="some-key", auth_enabled="true")
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/health")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_ready_not_blocked_without_key(self):
        """ready 端点在排除列表中，无需 API Key 即可访问"""
        test_app = make_test_app(api_keys="some-key", auth_enabled="true")
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/ready")
            assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_auth_disabled_allows_access(self):
        """AUTH_ENABLED=false 时所有请求均无需鉴权"""
        test_app = make_test_app(api_keys="some-key", auth_enabled="false")
        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/protected")
            assert response.status_code == 200
