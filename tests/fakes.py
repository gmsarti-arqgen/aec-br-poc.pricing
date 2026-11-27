import json
from collections.abc import Callable
from typing import Any

import httpx

SP_LAT = -23.5613
SP_LON = -46.6559
ROUTE_DURATIONS_S = [240, 600, 1200, 1800, 2100, 2400, 2700, 3000]

GEOCODE_OK: dict[str, Any] = {
    "status": "OK",
    "results": [
        {
            "formatted_address": "Av. Paulista, 1578 - Bela Vista, São Paulo - SP",
            "geometry": {"location": {"lat": SP_LAT, "lng": SP_LON}},
            "partial_match": False,
        }
    ],
}


def _place(place_id: str, lon_offset: float, types: list[str]) -> dict[str, Any]:
    return {
        "id": place_id,
        "rating": 4.5,
        "userRatingCount": 120,
        "priceLevel": "PRICE_LEVEL_MODERATE",
        "displayName": {"text": f"Lugar {place_id}"},
        "location": {"latitude": SP_LAT, "longitude": SP_LON + lon_offset},
        "types": types,
    }


# Distâncias em linha reta crescentes, de ~100 m a ~5 km.
SUBWAY_PLACES = [
    _place(name, offset, ["subway_station"])
    for name, offset in zip(
        "ABCDEFGH", [0.001, 0.005, 0.009, 0.02, 0.03, 0.04, 0.05, 0.06], strict=True
    )
]

Handler = Callable[[httpx.Request], httpx.Response]


def make_handler(
    calls: list[str],
    geocode: dict[str, Any] = GEOCODE_OK,
    empty_nearby: bool = False,
) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        if request.url.host == "maps.googleapis.com":
            return httpx.Response(200, json=geocode)
        body = json.loads(request.content)
        if request.url.host == "places.googleapis.com":
            return httpx.Response(200, json=_nearby_body(body, empty_nearby))
        destinations = len(body["destinations"])
        return httpx.Response(
            200,
            json=[
                {
                    "originIndex": 0,
                    "destinationIndex": i,
                    "distanceMeters": 1000 * (i + 1),
                    "duration": f"{ROUTE_DURATIONS_S[i]}s",
                    "condition": "ROUTE_EXISTS",
                }
                for i in range(destinations)
            ],
        )

    return handler


def _nearby_body(body: dict[str, Any], empty: bool) -> dict[str, Any]:
    types: list[str] = body["includedTypes"]
    if empty:
        return {}
    if "subway_station" in types:
        return {"places": SUBWAY_PLACES}
    if "school" in types:
        # Mesmo lugar em dois pilares: deve ser contado uma vez só.
        return {"places": [SUBWAY_PLACES[0]]}
    return {}
