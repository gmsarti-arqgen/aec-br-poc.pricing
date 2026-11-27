from pathlib import Path
from typing import Any

import httpx
import pytest

from src.schemas import Coordinates
from src.scoring.gmaps_client import GmapsClient, GoogleMapsError
from tests.fakes import SP_LAT, SP_LON, make_handler


def _client(tmp_path: Path, handler: Any) -> GmapsClient:
    return GmapsClient(
        api_key="test-key",
        cache_db=tmp_path / "cache.db",
        http=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_geocode_returns_coordinates_and_flags_partial_match(tmp_path: Path) -> None:
    calls: list[str] = []
    client = _client(tmp_path, make_handler(calls))

    result = client.geocode("Av. Paulista, 1578")

    assert result.coordinates == Coordinates(lat=SP_LAT, lon=SP_LON)
    assert result.formatted_address.startswith("Av. Paulista, 1578")
    assert result.partial_match is False


def test_repeated_request_is_served_from_cache(tmp_path: Path) -> None:
    calls: list[str] = []
    client = _client(tmp_path, make_handler(calls))

    client.geocode("Av. Paulista, 1578")
    client.geocode("Av. Paulista, 1578")

    assert calls == ["maps.googleapis.com"]


def test_geocode_without_results_raises(tmp_path: Path) -> None:
    empty = {"status": "ZERO_RESULTS", "results": []}
    client = _client(tmp_path, make_handler([], geocode=empty))

    with pytest.raises(GoogleMapsError, match="não encontrado"):
        client.geocode("endereço inexistente")


def test_geocode_outside_sao_paulo_raises(tmp_path: Path) -> None:
    far = {
        "status": "OK",
        "results": [
            {
                "formatted_address": "Rio de Janeiro",
                "geometry": {"location": {"lat": -22.9, "lng": -43.2}},
            }
        ],
    }
    client = _client(tmp_path, make_handler([], geocode=far))

    with pytest.raises(GoogleMapsError, match="fora da área"):
        client.geocode("Rio de Janeiro")


def test_failed_geocode_status_is_not_cached(tmp_path: Path) -> None:
    calls: list[str] = []
    denied = {"status": "REQUEST_DENIED", "results": []}
    client = _client(tmp_path, make_handler(calls, geocode=denied))

    with pytest.raises(GoogleMapsError, match="REQUEST_DENIED"):
        client.geocode("Av. Paulista")
    with pytest.raises(GoogleMapsError, match="REQUEST_DENIED"):
        client.geocode("Av. Paulista")

    assert calls == ["maps.googleapis.com", "maps.googleapis.com"]


def test_nearby_search_without_places_returns_empty(tmp_path: Path) -> None:
    client = _client(tmp_path, make_handler([], empty_nearby=True))

    places = client.nearby_search(
        Coordinates(lat=SP_LAT, lon=SP_LON), 5000, ("subway_station",)
    )

    assert places == []


def test_drive_matrix_parses_duration_in_seconds(tmp_path: Path) -> None:
    client = _client(tmp_path, make_handler([]))
    destinations = [Coordinates(lat=SP_LAT, lon=SP_LON + 0.001)]

    routes = client.drive_matrix(Coordinates(lat=SP_LAT, lon=SP_LON), destinations)

    assert len(routes) == 1
    assert routes[0].duration_s == 240
    assert routes[0].distance_meters == 1000
    assert routes[0].condition == "ROUTE_EXISTS"

