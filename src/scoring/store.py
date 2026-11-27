import sqlite3
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from src.schemas import Coordinates, Poi

SCHEMA = """
CREATE TABLE IF NOT EXISTS locations (
    id INTEGER PRIMARY KEY,
    query TEXT NOT NULL,
    formatted_address TEXT,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    diameter_m REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (lat, lon, diameter_m)
);
CREATE TABLE IF NOT EXISTS location_pois (
    id INTEGER PRIMARY KEY,
    location_id INTEGER NOT NULL REFERENCES locations (id) ON DELETE CASCADE,
    pillar TEXT NOT NULL,
    place_id TEXT NOT NULL,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    poi_lat REAL NOT NULL,
    poi_lon REAL NOT NULL,
    straight_m REAL NOT NULL,
    drive_m INTEGER NOT NULL,
    drive_s INTEGER NOT NULL,
    rating REAL,
    user_rating_count INTEGER,
    price_level TEXT,
    UNIQUE (location_id, place_id)
);
"""

COORD_DECIMALS = 6


def _open(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.executescript(SCHEMA)
    return conn


def save_location(
    path: Path,
    *,
    query: str,
    formatted_address: str | None,
    coords: Coordinates,
    diameter_m: float,
    pois: Sequence[Poi],
) -> int:
    lat = round(coords.lat, COORD_DECIMALS)
    lon = round(coords.lon, COORD_DECIMALS)
    with closing(_open(path)) as conn, conn:
        conn.execute(
            """
            INSERT INTO locations (query, formatted_address, lat, lon, diameter_m)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (lat, lon, diameter_m) DO UPDATE SET
                query = excluded.query,
                formatted_address = excluded.formatted_address
            """,
            (query, formatted_address, lat, lon, diameter_m),
        )
        (location_id,) = conn.execute(
            "SELECT id FROM locations WHERE lat = ? AND lon = ? AND diameter_m = ?",
            (lat, lon, diameter_m),
        ).fetchone()
        conn.execute("DELETE FROM location_pois WHERE location_id = ?", (location_id,))
        conn.executemany(
            """
            INSERT INTO location_pois (
                location_id, pillar, place_id, name, type,
                poi_lat, poi_lon, straight_m, drive_m, drive_s,
                rating, user_rating_count, price_level
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    location_id,
                    poi.pillar,
                    poi.place_id,
                    poi.name,
                    poi.type,
                    poi.lat,
                    poi.lon,
                    poi.straight_m,
                    poi.drive_m,
                    poi.drive_s,
                    poi.rating,
                    poi.user_rating_count,
                    poi.price_level,
                )
                for poi in pois
            ],
        )
    return int(location_id)
