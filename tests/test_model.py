import pytest

from custom_components.snake_climate import model


@pytest.mark.parametrize(
    ("ramp", "expected"),
    [(180, 9.0), (120, 9.5), (0, 10.5)],
)
def test_setpoint_covers_the_hold_before_the_next_ramp(monkeypatch, ramp, expected):
    """With target = hour, the 09:00 setpoint is the mid-point of 09:00 to 12:00 less the ramp."""
    monkeypatch.setattr(model, "target_at", lambda site, settings, seed, d, hour: hour)
    settings = type("S", (), {"ramp_minutes": ramp})()
    assert model.period_setpoints(None, settings, "", None)[3] == expected
