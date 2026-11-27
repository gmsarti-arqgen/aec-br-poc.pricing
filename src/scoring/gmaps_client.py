import hashlib
import json
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from src.schemas import Coordinates, GeocodeResult

GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
NEARBY_URL = "https://places.googleapis.com/v1/places:searchNearby"
ROUTE_MATRIX_URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
NEARBY_FIELD_MASK = (
    "places.id,places.displayName,places.location,places.types,places.rating,"
    "places.userRatingCount,places.priceLevel"
)
ROUTE_FIELD_MASK = "originIndex,destinationIndex,distanceMeters,duration,condition"
NEARBY_MAX_RESULTS = 20
TIMEOUT_S = 30.0


class GoogleMapsError(Exception):
    pass


class _GeocodeLocation(BaseModel):
    lat: float
    lng: float


class _GeocodeGeometry(BaseModel):
    location: _GeocodeLocation


class _GeocodeItem(BaseModel):
    formatted_address: str
    geometry: _GeocodeGeometry
    partial_match: bool = False


class _GeocodeResponse(BaseModel):
    status: str
    results: list[_GeocodeItem] = Field(default_factory=list)


class _LatLng(BaseModel):
    latitude: float
    longitude: float


class _DisplayName(BaseModel):
    text: str


class NearbyPlace(BaseModel):
    id: str
    display_name: _DisplayName = Field(alias="displayName")
    location: _LatLng
    types: list[str] = Field(default_factory=list)
    rating: float | None = None
    user_rating_count: int | None = Field(default=None, alias="userRatingCount")
    price_level: str | None = Field(default=None, alias="priceLevel")


class _NearbyResponse(BaseModel):
    places: list[NearbyPlace] = Field(default_factory=list)


class RouteElement(BaseModel):
    origin_index: int = Field(alias="originIndex", default=0)
    destination_index: int = Field(alias="destinationIndex", default=0)
    distance_meters: int = Field(alias="distanceMeters", default=0)
    duration: str = "0s"
    condition: str

    @property
    def duration_s(self) -> int:
        return round(float(self.duration.removesuffix("s")))


_ROUTE_ELEMENTS = TypeAdapter(list[RouteElement])


def _open_cache(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS cache "
        "(key TEXT PRIMARY KEY, response TEXT NOT NULL)"
    )
    return conn


def _waypoint(point: Coordinates) -> dict[str, object]:
    return {
        "waypoint": {
            "location": {"latLng": {"latitude": point.lat, "longitude": point.lon}}
        }
    }


@dataclass(frozen=True)
class GmapsClient:
    api_key: str
    cache_db: Path
    http: httpx.Client

    def geocode(self, address: str) -> GeocodeResult:
        params = {"address": address, "region": "br"}

        def fetch() -> str:
            response = self.http.get(
                GEOCODE_URL, params={**params, "key": self.api_key}, timeout=TIMEOUT_S
            )
            response.raise_for_status()
            status = _GeocodeResponse.model_validate_json(response.text).status
            if status not in {"OK", "ZERO_RESULTS"}:
                raise GoogleMapsError(f"Geocoding falhou: {status}")
            return response.text

        text = self._cached({"endpoint": "geocode", "params": params}, fetch)
        results = _GeocodeResponse.model_validate_json(text).results
        if not results:
            raise GoogleMapsError(f"Endereço não encontrado: {address}")
        first = results[0]
        try:
            coords = Coordinates(
                lat=first.geometry.location.lat, lon=first.geometry.location.lng
            )
        except ValidationError as exc:
            raise GoogleMapsError("Endereço fora da área de São Paulo") from exc
        return GeocodeResult(
            coordinates=coords,
            formatted_address=first.formatted_address,
            partial_match=first.partial_match,
        )

    def nearby_search(
        self, origin: Coordinates, radius_m: float, types: tuple[str, ...]
    ) -> list[NearbyPlace]:
        body: dict[str, object] = {
            "includedTypes": list(types),
            "maxResultCount": NEARBY_MAX_RESULTS,
            "rankPreference": "DISTANCE",
            "locationRestriction": {
                "circle": {
                    "center": {"latitude": origin.lat, "longitude": origin.lon},
                    "radius": radius_m,
                }
            },
        }
        headers = {
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": NEARBY_FIELD_MASK,
        }

        def fetch() -> str:
            response = self.http.post(
                NEARBY_URL, json=body, headers=headers, timeout=TIMEOUT_S
            )
            response.raise_for_status()
            return response.text

        text = self._cached(
            {"endpoint": "nearby", "body": body, "mask": NEARBY_FIELD_MASK}, fetch
        )
        return _NearbyResponse.model_validate_json(text).places

    def drive_matrix(
        self, origin: Coordinates, destinations: list[Coordinates]
    ) -> list[RouteElement]:
        body: dict[str, object] = {
            "origins": [_waypoint(origin)],
            "destinations": [_waypoint(point) for point in destinations],
            "travelMode": "DRIVE",
            "routingPreference": "TRAFFIC_UNAWARE",
        }
        headers = {"X-Goog-Api-Key": self.api_key, "X-Goog-FieldMask": ROUTE_FIELD_MASK}

        def fetch() -> str:
            response = self.http.post(
                ROUTE_MATRIX_URL, json=body, headers=headers, timeout=TIMEOUT_S
            )
            response.raise_for_status()
            return response.text

        text = self._cached(
            {"endpoint": "drive_matrix", "body": body, "mask": ROUTE_FIELD_MASK}, fetch
        )
        return _ROUTE_ELEMENTS.validate_json(text)

    def _cached(self, key_parts: dict[str, object], fetch: Callable[[], str]) -> str:
        key = hashlib.sha256(json.dumps(key_parts, sort_keys=True).encode()).hexdigest()
        with closing(_open_cache(self.cache_db)) as conn:
            row = conn.execute(
                "SELECT response FROM cache WHERE key = ?", (key,)
            ).fetchone()
            if row is not None:
                return str(row[0])
            text = fetch()
            conn.execute("INSERT INTO cache (key, response) VALUES (?, ?)", (key, text))
            conn.commit()
        return text
