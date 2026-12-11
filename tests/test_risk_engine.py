from app.schemas.trading import AccountSnapshot, OrderCandidate
from app.services.risk_engine import RiskEngine


def test_order_allowed_under_limits():
    account = AccountSnapshot(cash=100000.0, equity=100000.0, daily_loss_pct=0.01, data_verified=True, market_data_verified=True)
    candidate = OrderCandidate(symbol="AAPL", side="buy", quantity=10, price=100.0)
    decision = RiskEngine(max_position_value=100000.0, max_daily_loss_pct=0.05, max_order_value_pct=0.20).evaluate_order(
        candidate, account
    )

    assert decision.allowed is True
    assert decision.reasons == []


def test_order_blocked_when_emergency_stop_is_active():
    account = AccountSnapshot(cash=100000.0, equity=100000.0, emergency_stop=True, data_verified=True, market_data_verified=True)
    candidate = OrderCandidate(symbol="AAPL", side="buy", quantity=10, price=100.0)
    decision = RiskEngine().evaluate_order(candidate, account)

    assert decision.allowed is False
    assert "emergency stop is active" in decision.reasons


def test_order_blocked_when_daily_loss_exceeded():
    account = AccountSnapshot(cash=100000.0, equity=100000.0, daily_loss_pct=0.10, data_verified=True, market_data_verified=True)
    candidate = OrderCandidate(symbol="AAPL", side="buy", quantity=10, price=100.0)
    decision = RiskEngine().evaluate_order(candidate, account)

    assert decision.allowed is False
    assert "daily loss threshold exceeded" in decision.reasons


def test_sell_quantity_cannot_exceed_available_position():
    account = AccountSnapshot(cash=100000, equity=100000, current_positions={"AAPL": 1000}, current_quantities={"AAPL": 10}, data_verified=True, market_data_verified=True)
    candidate = OrderCandidate(symbol="AAPL", side="sell", quantity=11, price=100)
    decision = RiskEngine().evaluate_order(candidate, account)
    assert decision.allowed is False
    assert "sell quantity exceeds available position" in decision.reasons


def test_unverified_account_or_market_data_blocks_order():
    account = AccountSnapshot(cash=100000, equity=100000)
    candidate = OrderCandidate(symbol="AAPL", side="buy", quantity=1, price=100)
    decision = RiskEngine().evaluate_order(candidate, account)
    assert decision.allowed is False
