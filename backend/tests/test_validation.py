from app.strategy.validation import validate_strategy_lap_totals


def test_validate_accepts_matching_totals():
    errors = validate_strategy_lap_totals([("1-stop", 57), ("2-stop", 57)], 57)
    assert errors == []


def test_validate_rejects_mismatch():
    errors = validate_strategy_lap_totals([("bad", 50)], 57)
    assert len(errors) == 1
    assert errors[0].name == "bad"
    assert "50" in errors[0].message
    assert "57" in errors[0].message


def test_validate_skips_when_total_unknown():
    assert validate_strategy_lap_totals([("x", 10)], None) == []
    assert validate_strategy_lap_totals([("x", 10)], 0) == []
