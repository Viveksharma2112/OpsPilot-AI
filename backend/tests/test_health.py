import asyncio
from datetime import datetime

import httpx
from app.main import create_app


def get(path, **kwargs):
    async def request():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()), base_url="http://test"
        ) as client:
            return await client.get(path, **kwargs)

    return asyncio.run(request())


def test_health_contract():
    response = get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["mode"] == "simulated"
    assert data["version"] == "0.6.0"
    assert datetime.fromisoformat(data["timestamp"]).tzinfo is not None


def test_allowed_origin():
    response = get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_untrusted_origin():
    response = get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
    assert "access-control-allow-origin" not in response.headers


def test_unknown_route():
    assert get("/api/v1/missing").status_code == 404
