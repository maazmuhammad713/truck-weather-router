import pytest

from apps.trips.domain.models import RouteScore
from apps.trips.domain.ranking import format_duration, format_miles, rank_routes, recommend
from tests.unit.trips.builders import option, score


def ranked_ids(*scores: RouteScore) -> list[str]:
    options = [option(route_id, s) for route_id, s in zip("ABC", scores, strict=False)]
    return [o.id for o in rank_routes(options)]


class TestOrdering:
    def test_no_travel_miles_come_first(self) -> None:
        assert ranked_ids(score(no_travel=5), score(severe=200, duration=99_999)) == ["B", "A"]

    def test_then_severe_miles(self) -> None:
        assert ranked_ids(score(severe=20), score(severe=5, high=300)) == ["B", "A"]

    def test_then_high_miles(self) -> None:
        assert ranked_ids(score(high=40), score(high=10, average=3.0)) == ["B", "A"]

    def test_then_average_risk(self) -> None:
        assert ranked_ids(score(average=1.4), score(average=0.9, duration=99_999)) == ["B", "A"]

    def test_then_travel_time(self) -> None:
        assert ranked_ids(score(duration=7200), score(duration=3600)) == ["B", "A"]

    def test_ignores_rounding_noise_in_earlier_criteria(self) -> None:
        # 0.02 miles of extra Severe exposure is noise; the hour saved is not.
        assert ranked_ids(score(severe=5.02, duration=3600), score(severe=5.0, duration=7200)) == [
            "A",
            "B",
        ]

    def test_full_ties_keep_original_order(self) -> None:
        assert ranked_ids(score(), score(), score()) == ["A", "B", "C"]


class TestRecommendation:
    @pytest.mark.parametrize(
        ("best", "other", "expected"),
        [
            (score(), score(no_travel=12), "Fewest miles in No Travel conditions: 0.0 mi vs 12 mi"),
            (
                score(severe=3),
                score(severe=30),
                "Fewest miles in Severe conditions: 3.0 mi vs 30 mi",
            ),
            (score(high=1), score(high=8.5), "Fewest miles in High conditions: 1.0 mi vs 8.5 mi"),
            (score(average=0.4), score(average=0.75), "lower average risk: 0.40 vs 0.75"),
            (score(duration=3600), score(duration=9000), "1 h 30 min quicker than route B"),
        ],
        ids=["no-travel", "severe", "high", "average", "duration"],
    )
    def test_reason_names_the_deciding_criterion(
        self, best: RouteScore, other: RouteScore, expected: str
    ) -> None:
        result = recommend([option("A", best), option("B", other)])

        assert result.route_id == "A"
        assert expected in result.reason

    def test_single_route(self) -> None:
        assert "only route" in recommend([option("A", score())]).reason

    def test_identical_routes(self) -> None:
        assert recommend([option("A", score()), option("B", score())]).reason == (
            "Equal to route B on weather risk and travel time."
        )

    @pytest.mark.parametrize(
        ("best", "expected"),
        [
            (score(), ()),
            (score(no_travel=3), ("Every route crosses No Travel conditions.",)),
            (score(severe=3), ("still includes Severe conditions",)),
            (score(unrated=12), ("unavailable for 12 mi",)),
        ],
        ids=["clear", "no-travel", "severe", "unrated"],
    )
    def test_advisories(self, best: RouteScore, expected: tuple[str, ...]) -> None:
        advisories = recommend([option("A", best)]).advisories

        assert len(advisories) == len(expected)
        for advisory, fragment in zip(advisories, expected, strict=True):
            assert fragment in advisory

    def test_requires_at_least_one_route(self) -> None:
        with pytest.raises(ValueError, match="empty"):
            recommend([])


@pytest.mark.parametrize(
    ("seconds", "expected"), [(240, "4 min"), (3600, "1 h 0 min"), (5430, "1 h 30 min")]
)
def test_format_duration(seconds: float, expected: str) -> None:
    assert format_duration(seconds) == expected


@pytest.mark.parametrize(
    ("miles", "expected"), [(0.0, "0.0 mi"), (9.94, "9.9 mi"), (12.4, "12 mi")]
)
def test_format_miles(miles: float, expected: str) -> None:
    assert format_miles(miles) == expected
