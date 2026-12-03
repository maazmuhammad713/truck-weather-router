import pytest

from apps.core.geo import Coordinate, haversine_miles, resample
from apps.corridor.grid import GRID_STEPS_DEGREES, corridor_cells

SHORT = (Coordinate(lat=39.7, lng=-105.0), Coordinate(lat=40.2, lng=-105.0))
LONG = (Coordinate(lat=39.7, lng=-105.0), Coordinate(lat=40.8, lng=-111.9))


def test_cells_lie_within_the_corridor() -> None:
    step, cells = corridor_cells([SHORT], half_width_miles=20, max_cells=500)
    samples = resample(SHORT, 1.0)

    assert step == 0.1
    assert cells
    for cell in cells:
        assert min(haversine_miles(cell, sample) for sample in samples) <= 20


def test_skips_cells_beyond_the_poles() -> None:
    polar = (Coordinate(lat=89.9, lng=0.0), Coordinate(lat=89.9, lng=1.0))

    _, cells = corridor_cells([polar], half_width_miles=20, max_cells=500)

    assert cells
    assert all(cell.lat <= 90 for cell in cells)


def test_cells_snap_to_a_global_lattice() -> None:
    step, cells = corridor_cells([SHORT], half_width_miles=20, max_cells=500)

    for cell in cells:
        assert round(cell.lat / step, 6) == round(cell.lat / step)
        assert round(cell.lng / step, 6) == round(cell.lng / step)


def test_longer_corridors_use_coarser_cells_within_the_limit() -> None:
    short_step, _ = corridor_cells([SHORT], half_width_miles=40, max_cells=250)
    long_step, long_cells = corridor_cells([LONG], half_width_miles=40, max_cells=250)

    assert long_step > short_step
    assert len(long_cells) <= 250


def test_overlapping_paths_share_cells() -> None:
    _, single = corridor_cells([SHORT], half_width_miles=20, max_cells=500)
    _, doubled = corridor_cells([SHORT, SHORT], half_width_miles=20, max_cells=500)

    assert doubled == single


def test_truncates_when_even_the_coarsest_grid_is_too_large() -> None:
    step, cells = corridor_cells([LONG], half_width_miles=40, max_cells=5)

    assert step == GRID_STEPS_DEGREES[-1]
    assert len(cells) == 5


@pytest.mark.parametrize("paths", [[], [(SHORT[0],)]], ids=["no-paths", "single-point"])
def test_rejects_invalid_paths(paths: list[tuple[Coordinate, ...]]) -> None:
    with pytest.raises(ValueError, match="at least two points"):
        corridor_cells(paths, half_width_miles=20, max_cells=100)
