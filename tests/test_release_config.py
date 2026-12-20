import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import app


@pytest.mark.parametrize("origin", [
    "*", "https://*.example.test", "https://user@example.test",
    "https://example.test/panel", "https://example.test?x=1",
    "https://example.test:70000", "http://example.test",
])
def test_cors_origins_must_be_exact_secure_origins(origin):
    with pytest.raises(ValueError, match="origins|port|Port"):
        Settings(_env_file=None, cors_origins=[origin])


def test_cors_accepts_same_origin_only_and_normalizes_duplicates():
    assert Settings(_env_file=None, cors_origins=[]).cors_origins == []
    config = Settings(_env_file=None, cors_origins=["https://FogGuard.example/", "https://fogguard.example"])
    assert config.cors_origins == ["https://fogguard.example"]


def test_authorized_and_untrusted_browser_preflight():
    with TestClient(app) as client:
        headers = {
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,x-fogguard-identity,content-type",
        }
        accepted = client.options("/api/monitoring/journeys", headers={
            **headers, "Origin": "http://localhost:5173",
        })
        rejected = client.options("/api/monitoring/journeys", headers={
            **headers, "Origin": "https://other.example",
        })
    assert accepted.status_code == 200
    assert accepted.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers
