"""API smoke tests that do not require FastF1 or OpenF1 network access."""


def test_root(client):
    res = client.get("/")
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Lapline API"
    assert body["health"] == "/api/health"


def test_health_ok(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] in {"ok", "degraded"}
    assert body["cache_writable"] is True
    assert body["response_cache_backend"] == "disk"
    assert body["prewarm_enabled"] is False
    assert "version" in body


def test_cors_reflects_configured_origin(client):
    res = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.status_code in {200, 204}
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
