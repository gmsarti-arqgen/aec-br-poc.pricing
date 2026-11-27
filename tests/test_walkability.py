from pathlib import Path

import httpx
import pytest

from src.schemas import Coordinates
from src.scoring.gmaps_client import GmapsClient
from src.scoring.walkability import haversine_m, collect_pois
from tests.fakes import SP_LAT, SP_LON, make_handler

ORIGIN = Coordinates(lat=SP_LAT, lon=SP_LON)


def _client(tmp_path: Path, empty_nearby: bool = False) -> GmapsClient:
    handler = make_handler([], empty_nearby=empty_nearby)
    return GmapsClient(
        api_key="test-key",
        cache_db=tmp_path / "cache.db",
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_haversine_matches_known_distance() -> None:
    # 0,001 grau de longitude em SP (lat -23,56) ≈ 102 m
    assert haversine_m(ORIGIN, SP_LAT, SP_LON + 0.001) == pytest.approx(102, abs=1)


def test_keeps_only_pois_within_max_drive_time(tmp_path: Path) -> None:
    pois = collect_pois(_client(tmp_path), ORIGIN, 10_000, max_minutes=15)

    assert [p.name for p in pois] == ["Lugar A", "Lugar B"]
    assert pois[0].drive_s == 240
    assert pois[0].drive_m == 1000
    assert pois[0].pillar == "mobilidade"
    assert pois[0].type == "subway_station"
    assert pois[0].rating == 4.5
    assert pois[0].user_rating_count == 120
    assert pois[0].price_level == "PRICE_LEVEL_MODERATE"


def test_routes_only_the_six_nearest_per_pillar(tmp_path: Path) -> None:
    pois = collect_pois(_client(tmp_path), ORIGIN, 10_000, max_minutes=60)

    assert [p.name for p in pois] == [f"Lugar {c}" for c in "ABCDEF"]


def test_same_place_in_two_pillars_is_counted_once(tmp_path: Path) -> None:
    pois = collect_pois(_client(tmp_path), ORIGIN, 10_000, max_minutes=15)

    assert len({p.place_id for p in pois}) == len(pois)
    assert [p.place_id for p in pois].count("A") == 1


def test_no_places_returns_empty(tmp_path: Path) -> None:
    pois = collect_pois(_client(tmp_path, empty_nearby=True), ORIGIN, 10_000, 15)

    assert pois == []
