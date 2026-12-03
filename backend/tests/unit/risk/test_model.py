import math

import pytest

from apps.risk.levels import Hazard, RiskLevel
from apps.risk.load_rules import WindLoadRule
from apps.risk.model import DEFAULT_RISK_MODEL, RiskModel, WeatherConditions

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = RiskLevel


def wind_only(mph: float) -> WeatherConditions:
    return WeatherConditions(wind_mph=mph, rain_in_per_hr=0, snow_in_per_hr=0)


def assess_wind(mph: float, load_lbs: float) -> RiskLevel:
    return DEFAULT_RISK_MODEL.assess(wind_only(mph), load_lbs=load_lbs).level


class TestWindLoadRules:
    @pytest.mark.parametrize(
        ("mph", "load_lbs", "expected"),
        [
            # 55 mph and above stops every truck, loaded or not.
            (55, 0, NO_TRAVEL),
            (70, 10_000, NO_TRAVEL),
            # 45-54 mph: Severe, or No Travel above 30,000 lb.
            (45, 30_000, SEVERE),
            (45, 30_001, NO_TRAVEL),
            (54.99, 30_001, NO_TRAVEL),
            (50, 80_000, NO_TRAVEL),
            # 35-44 mph: High, or Severe above 40,000 lb.
            (35, 40_000, HIGH),
            (35, 40_001, SEVERE),
            (44.99, 40_001, SEVERE),
            (40, 35_000, HIGH),
            # Outside the rule ranges the load changes nothing.
            (34.99, 80_000, MODERATE),
            (10, 80_000, LOW),
        ],
    )
    def test_load_adjusted_wind_level(
        self, mph: float, load_lbs: float, expected: RiskLevel
    ) -> None:
        assert assess_wind(mph, load_lbs) is expected

    def test_marks_wind_raised_by_load(self) -> None:
        wind = DEFAULT_RISK_MODEL.assess(wind_only(40), load_lbs=45_000).hazards[0]

        assert wind.hazard is Hazard.WIND
        assert wind.level is SEVERE
        assert wind.raised_by_load

    def test_does_not_mark_wind_when_scale_alone_decides(self) -> None:
        wind = DEFAULT_RISK_MODEL.assess(wind_only(60), load_lbs=45_000).hazards[0]

        assert wind.level is NO_TRAVEL
        assert not wind.raised_by_load

    def test_rules_never_lower_a_level(self) -> None:
        lenient = RiskModel(
            wind_load_rules=(
                WindLoadRule(
                    min_wind_mph=55, below_wind_mph=math.inf, load_above_lbs=None, level=LOW
                ),
            )
        )

        assert lenient.assess(wind_only(60), load_lbs=0).level is NO_TRAVEL

    def test_rule_wind_range_cannot_be_empty(self) -> None:
        with pytest.raises(ValueError, match="must not be empty"):
            WindLoadRule(min_wind_mph=45, below_wind_mph=45, load_above_lbs=None, level=SEVERE)


class TestCombinedAssessment:
    def test_worst_hazard_sets_the_level(self) -> None:
        conditions = WeatherConditions(wind_mph=30, rain_in_per_hr=0.6, snow_in_per_hr=1.2)

        assessment = DEFAULT_RISK_MODEL.assess(conditions, load_lbs=20_000)

        assert assessment.level is SEVERE
        assert [(h.hazard, h.level) for h in assessment.hazards] == [
            (Hazard.WIND, MODERATE),
            (Hazard.RAIN, SEVERE),
            (Hazard.SNOW, HIGH),
        ]
        assert [h.hazard for h in assessment.drivers] == [Hazard.RAIN]

    def test_lists_every_hazard_tied_for_worst(self) -> None:
        conditions = WeatherConditions(wind_mph=38, rain_in_per_hr=0.3, snow_in_per_hr=0)

        drivers = DEFAULT_RISK_MODEL.assess(conditions, load_lbs=0).drivers

        assert [h.hazard for h in drivers] == [Hazard.WIND, Hazard.RAIN]

    def test_calm_weather_has_no_drivers(self) -> None:
        conditions = WeatherConditions(wind_mph=5, rain_in_per_hr=0, snow_in_per_hr=0)

        assessment = DEFAULT_RISK_MODEL.assess(conditions, load_lbs=0)

        assert assessment.level is LOW
        assert assessment.drivers == ()

    def test_load_can_outrank_precipitation(self) -> None:
        conditions = WeatherConditions(wind_mph=48, rain_in_per_hr=0.3, snow_in_per_hr=0)

        assessment = DEFAULT_RISK_MODEL.assess(conditions, load_lbs=35_000)

        assert assessment.level is NO_TRAVEL
        assert [h.hazard for h in assessment.drivers] == [Hazard.WIND]


class TestValidation:
    @pytest.mark.parametrize(
        "fields",
        [
            {"wind_mph": -1, "rain_in_per_hr": 0, "snow_in_per_hr": 0},
            {"wind_mph": 0, "rain_in_per_hr": math.nan, "snow_in_per_hr": 0},
            {"wind_mph": 0, "rain_in_per_hr": 0, "snow_in_per_hr": math.inf},
        ],
        ids=["negative", "nan", "infinite"],
    )
    def test_rejects_invalid_measurements(self, fields: dict[str, float]) -> None:
        with pytest.raises(ValueError, match="finite, non-negative"):
            WeatherConditions(**fields)

    def test_rejects_negative_load(self) -> None:
        with pytest.raises(ValueError, match="load_lbs"):
            DEFAULT_RISK_MODEL.assess(wind_only(10), load_lbs=-5)
