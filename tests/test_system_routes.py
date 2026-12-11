from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_system_status_and_overview_endpoints(monkeypatch):
    class HealthySession:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, statement): pass

    monkeypatch.setattr("app.services.system_monitor.SessionLocal", HealthySession)
    response = client.get("/api/v1/system/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["mode"] == "paper_trading_only"
    assert payload["risk_engine"] == "enabled"
    assert "scheduler" in payload
    assert "features" in payload

    overview = client.get("/api/v1/system/overview")
    assert overview.status_code == 200
    assert overview.json()["status"] == "ready"


def test_dashboard_page_is_available():
    response = client.get("/dashboard")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "전략 성과 대시보드" in response.text


def test_scheduler_start_and_stop_routes():
    response = client.post("/api/v1/system/scheduler/start", json={"symbol": "AAPL", "interval_seconds": 30})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] in {"started", "already_running"}

    stop = client.post("/api/v1/system/scheduler/stop")
    assert stop.status_code == 200
    assert stop.json()["status"] == "stopped"


def test_health_reports_database_failure_as_unhealthy(monkeypatch):
    def unavailable():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr("app.api.routes.health.SessionLocal", unavailable)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_liveness_remains_healthy_when_database_is_down(monkeypatch):
    def unavailable():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr("app.api.routes.health.SessionLocal", unavailable)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"
