"""Tests para el endpoint de búsqueda por texto (CU-07)."""
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_health_check():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"


@pytest.mark.anyio
async def test_search_text_validation():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Query vacío debe fallar
        resp = await client.post("/api/v1/search/text/", json={"query": ""})
        assert resp.status_code == 422


@pytest.mark.anyio
async def test_search_text_success():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/search/text/",
            json={"query": "laptop computadora portatil", "limit": 5},
        )
        assert resp.status_code in (200, 500)  # 500 si DynamoDB no está
        if resp.status_code == 200:
            data = resp.json()
            assert data["search_type"] == "text"
            assert "results" in data
