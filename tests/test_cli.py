import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import httpx
import pytest

from src import cli
from tests.fakes import GEOCODE_OK, make_handler

REAL_CLIENT = httpx.Client


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test-key")
    monkeypatch.setenv("GMAPS_CACHE_DB", str(tmp_path / "cache.db"))
    monkeypatch.setenv("LOCATIONS_DB", str(tmp_path / "locations.db"))
    yield tmp_path


def _use_handler(monkeypatch: pytest.MonkeyPatch, handler: httpx.MockTransport) -> None:
    def factory(timeout: float) -> httpx.Client:
        return REAL_CLIENT(transport=handler, timeout=timeout)

    monkeypatch.setattr(cli.httpx, "Client", factory)


def test_rejects_missing_input() -> None:
    with pytest.raises(SystemExit):
        cli.main([])


def test_rejects_address_and_coordinates_together() -> None:
    with pytest.raises(SystemExit):
        cli.main(["Av. Paulista", "--lat", "-23.5", "--lon", "-46.6"])


def test_fails_without_api_key(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "")

    assert cli.main(["Av. Paulista, 1578"]) == 1


def test_address_flow_saves_location_and_pois(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _use_handler(monkeypatch, httpx.MockTransport(make_handler([])))

    assert cli.main(["Av. Paulista, 1578"]) == 0

    out = capsys.readouterr().out
    assert "[mobilidade] Lugar A" in out
    assert "POIs gravados: 2" in out
    assert "Sem POI dentro do tempo máximo: abastecimento" in out
    with closing(sqlite3.connect(env / "locations.db")) as conn:
        (total,) = conn.execute("SELECT COUNT(*) FROM location_pois").fetchone()
    assert total == 2


def test_partial_match_warns_and_continues(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    geocode = {
        "status": "OK",
        "results": [{**GEOCODE_OK["results"][0], "partial_match": True}],
    }
    _use_handler(monkeypatch, httpx.MockTransport(make_handler([], geocode=geocode)))

    assert cli.main(["Paulista"]) == 0

    assert "correspondência parcial" in capsys.readouterr().err


def test_geocode_error_returns_one(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = {"status": "ZERO_RESULTS", "results": []}
    _use_handler(monkeypatch, httpx.MockTransport(make_handler([], geocode=empty)))

    assert cli.main(["endereço inexistente"]) == 1

    assert "não encontrado" in capsys.readouterr().err


def test_coordinates_flow_skips_geocoding(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []
    _use_handler(monkeypatch, httpx.MockTransport(make_handler(calls)))

    assert cli.main(["--lat", "-23.5613", "--lon", "-46.6559"]) == 0

    assert "maps.googleapis.com" not in calls
    assert "Localização: -23.5613, -46.6559" in capsys.readouterr().out


def test_out_of_range_coordinates_return_one(
    env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _use_handler(monkeypatch, httpx.MockTransport(make_handler([])))

    assert cli.main(["--lat", "-10", "--lon", "-46.6"]) == 1

    assert "Erro" in capsys.readouterr().err
