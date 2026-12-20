"""Risk envelope tests for the desk brain."""

from desk.risk import OrderPlan, RiskEnvelope, evaluate


def plan(**overrides) -> OrderPlan:
    values = {
        "pair": "BTC/USDC:USDC",
        "side": "long",
        "equity": 10_000.0,
        "open_positions": 0,
        "open_margin": 0.0,
        "leverage": 5.0,
        "stop_distance": 0.02,
        "requested_margin": None,
    }
    values.update(overrides)
    return OrderPlan(**values)


def test_sizes_within_envelope():
    decision = evaluate(plan())
    assert decision.approved
    assert decision.leverage == 5.0
    # 10% of 10k margin split across 4 slots.
    assert decision.margin == 250.0
    # 250 margin * 5x * 2% stop.
    assert decision.risk_amount == 25.0


def test_clamps_leverage_to_cap():
    decision = evaluate(plan(leverage=20.0))
    assert decision.approved
    assert decision.leverage == 5.0


def test_rejects_when_position_cap_reached():
    decision = evaluate(plan(open_positions=4))
    assert not decision.approved
    assert any("position cap" in item for item in decision.violations)


def test_rejects_when_margin_budget_used():
    decision = evaluate(plan(open_margin=1_000.0))
    assert not decision.approved
    assert any("margin budget" in item for item in decision.violations)


def test_risk_budget_caps_margin():
    wide = RiskEnvelope(max_equity_fraction=0.5)
    decision = evaluate(plan(stop_distance=0.10), wide)
    # risk budget 250 / (5x * 10% stop) = 500 margin, below the 1250 slot cap.
    assert decision.approved
    assert decision.margin == 500.0
    assert decision.risk_amount == 250.0


def test_rejects_stop_near_liquidation():
    decision = evaluate(plan(stop_distance=0.18))
    assert not decision.approved
    assert any("liquidation" in item for item in decision.violations)


def test_requested_margin_only_shrinks():
    smaller = evaluate(plan(requested_margin=100.0))
    assert smaller.margin == 100.0
    larger = evaluate(plan(requested_margin=10_000.0))
    assert larger.margin == 250.0


def test_rejects_bad_side_and_stop():
    decision = evaluate(plan(side="up", stop_distance=0.0))
    assert not decision.approved
    assert any("side" in item for item in decision.violations)
    assert any("stop_distance" in item for item in decision.violations)


def test_rejects_when_side_cap_reached():
    decision = evaluate(plan(side="long", open_positions=2, open_long=2, open_margin=500.0))
    assert not decision.approved
    assert any("long position cap" in item for item in decision.violations)


def test_opposite_side_allowed_at_side_cap():
    decision = evaluate(plan(side="short", open_positions=2, open_long=2, open_margin=500.0))
    assert decision.approved


def test_rejects_when_open_r_budget_used():
    decision = evaluate(plan(open_r=7.5))
    assert not decision.approved
    assert any("open R budget" in item for item in decision.violations)


def test_rejects_when_correlated_r_used():
    decision = evaluate(plan(side="long", side_r=3.5, open_r=3.5))
    assert not decision.approved
    assert any("correlated R" in item for item in decision.violations)


def test_rejects_when_daily_locked():
    decision = evaluate(plan(daily_locked=True))
    assert not decision.approved
    assert any("daily loss lock" in item for item in decision.violations)
