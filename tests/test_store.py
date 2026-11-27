import sqlite3
from contextlib import closing
from pathlib import Path

from src.schemas import Coordinates, Poi
from src.scoring.store import save_location

COORDS = Coordinates(lat=-23.5613, lon=-46.6559)


def _poi(place_id: str, drive_s: int = 240) -> Poi:
    return Poi(
        pillar="mobilidade",
        place_id=place_id,
        name=f"Lugar {place_id}",
        type="subway_station",
        lat=-23.5613,
        lon=-46.6549,
        straight_m=100.0,
        drive_m=1000,
        drive_s=drive_s,
    )


_COUNT_SQL = {
    "locations": "SELECT COUNT(*) FROM locations",
    "location_pois": "SELECT COUNT(*) FROM location_pois",
}


def _count(db: Path, table: str) -> int:
    with closing(sqlite3.connect(db)) as conn:
        (total,) = conn.execute(_COUNT_SQL[table]).fetchone()
    return int(total)


def test_saves_location_and_child_pois(tmp_path: Path) -> None:
    db = tmp_path / "locations.db"

    location_id = save_location(
        db,
        query="Av. Paulista, 1578",
        formatted_address="Av. Paulista, 1578 - SP",
        coords=COORDS,
        diameter_m=10_000,
        pois=[_poi("A"), _poi("B")],
    )

    assert location_id == 1
    assert _count(db, "locations") == 1
    assert _count(db, "location_pois") == 2


def test_same_coordinates_and_diameter_upsert_without_duplicates(
    tmp_path: Path,
) -> None:
    db = tmp_path / "locations.db"
    save_location(
        db,
        query="old",
        formatted_address=None,
        coords=COORDS,
        diameter_m=10_000,
        pois=[_poi("A"), _poi("B")],
    )

    save_location(
        db,
        query="new",
        formatted_address=None,
        coords=COORDS,
        diameter_m=10_000,
        pois=[_poi("A", drive_s=300)],
    )

    assert _count(db, "locations") == 1
    assert _count(db, "location_pois") == 1
    with closing(sqlite3.connect(db)) as conn:
        (query, drive_s) = conn.execute(
            "SELECT l.query, p.drive_s FROM locations l "
            "JOIN location_pois p ON p.location_id = l.id"
        ).fetchone()
    assert (query, drive_s) == ("new", 300)


def test_different_diameter_creates_new_location(tmp_path: Path) -> None:
    db = tmp_path / "locations.db"
    for diameter in (5_000, 10_000):
        save_location(
            db,
            query="q",
            formatted_address=None,
            coords=COORDS,
            diameter_m=diameter,
            pois=[],
        )

    assert _count(db, "locations") == 2


def test_coordinates_are_rounded_to_six_decimals(tmp_path: Path) -> None:
    db = tmp_path / "locations.db"
    save_location(
        db, query="q", formatted_address=None, coords=COORDS, diameter_m=1, pois=[]
    )
    nearly_equal = Coordinates(lat=COORDS.lat + 1e-9, lon=COORDS.lon)

    save_location(
        db,
        query="q",
        formatted_address=None,
        coords=nearly_equal,
        diameter_m=1,
        pois=[],
    )

    assert _count(db, "locations") == 1
