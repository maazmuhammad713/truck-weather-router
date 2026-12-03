import pytest

from apps.risk.levels import Hazard, RiskLevel
from apps.risk.scales import RAIN, SNOW, WIND, HazardScale, Threshold

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = RiskLevel


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0, LOW),
        (24.99, LOW),
        (25, MODERATE),
        (34.99, MODERATE),
        (35, HIGH),
        (44.99, HIGH),
        (45, SEVERE),
        (54.99, SEVERE),
        (55, NO_TRAVEL),
        (90, NO_TRAVEL),
    ],
)
def test_wind_bands(mph: float, expected: RiskLevel) -> None:
    assert WIND.classify(mph) is expected


@pytest.mark.parametrize(
    ("in_per_hr", "expected"),
    [
        (0, LOW),
        (0.0999, LOW),
        (0.10, MODERATE),
        (0.2499, MODERATE),
        (0.25, HIGH),
        (0.4999, HIGH),
        (0.50, SEVERE),
        (1.00, SEVERE),
        (1.0001, NO_TRAVEL),
    ],
)
def test_rain_bands(in_per_hr: float, expected: RiskLevel) -> None:
    assert RAIN.classify(in_per_hr) is expected


@pytest.mark.parametrize(
    ("in_per_hr", "expected"),
    [
        (0, LOW),
        (0.499, LOW),
        (0.5, MODERATE),
        (0.999, MODERATE),
        (1.0, HIGH),
        (1.999, HIGH),
        (2.0, SEVERE),
        (3.0, SEVERE),
        (3.001, NO_TRAVEL),
    ],
)
def test_snow_bands(in_per_hr: float, expected: RiskLevel) -> None:
    assert SNOW.classify(in_per_hr) is expected


class TestScaleDefinition:
    def test_requires_thresholds(self) -> None:
        with pytest.raises(ValueError, match="at least one"):
            HazardScale(hazard=Hazard.WIND, unit="mph", thresholds=())

    def test_low_is_implicit(self) -> None:
        with pytest.raises(ValueError, match="Low is implied"):
            HazardScale(hazard=Hazard.WIND, unit="mph", thresholds=(Threshold(LOW, 0),))

    @pytest.mark.parametrize(
        "thresholds",
        [
            (Threshold(HIGH, 10), Threshold(MODERATE, 20)),
            (Threshold(MODERATE, 20), Threshold(HIGH, 10)),
        ],
        ids=["levels-descend", "values-descend"],
    )
    def test_thresholds_must_ascend(self, thresholds: tuple[Threshold, ...]) -> None:
        with pytest.raises(ValueError, match="ascend"):
            HazardScale(hazard=Hazard.WIND, unit="mph", thresholds=thresholds)


def test_level_display_names() -> None:
    assert NO_TRAVEL.slug == "no_travel"
    assert NO_TRAVEL.label == "No Travel"
    assert max(MODERATE, SEVERE, LOW) is SEVERE
