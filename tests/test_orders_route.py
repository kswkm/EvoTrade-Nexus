from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_submit_route_is_validation_only():
    response = client.post("/api/v1/orders/submit", json={
        "symbol": "AAPL", "direction": "buy", "quantity": 1, "price": 100,
        "cash": 100000, "equity": 100000,
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "VALIDATION_PASSED"
    assert payload["allowed"] is True
    assert "no order was submitted" in payload["message"]
