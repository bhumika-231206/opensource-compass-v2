import asyncio

from httpx import ASGITransport, AsyncClient

from app.main import app

async def get(path):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get(path)


def test_health():
    response = asyncio.run(get("/api/health"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_info():
    response = asyncio.run(get("/api/info"))
    assert response.status_code == 200
    assert response.json() == {
        "name": "OpenSource Compass",
        "tagline": "Discover smarter. Contribute confidently.",
        "version": "0.1.0",
    }
