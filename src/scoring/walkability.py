import math
from pathlib import Path

from src.schemas import Coordinates, Poi
from src.scoring.gmaps_client import GmapsClient, NearbyPlace
from src.scoring.store import save_location

PILLARS: dict[str, tuple[str, ...]] = {
    "mobilidade": ("subway_station", "train_station", "bus_station", "transit_station"),
    "abastecimento": ("supermarket", "grocery_store", "bakery"),
    "saude": ("hospital", "pharmacy", "doctor"),
    "educacao": ("school", "primary_school", "university"),
    "lazer": ("park", "gym", "cultural_center"),
    "servicos": ("restaurant", "bank", "post_office"),
}
K_PER_PILLAR = 6
EARTH_RADIUS_M = 6_371_000


def haversine_m(origin: Coordinates, lat: float, lon: float) -> float:
    phi1, phi2 = math.radians(origin.lat), math.radians(lat)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon - origin.lon)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def _poi_type(place: NearbyPlace, pillar_types: tuple[str, ...]) -> str:
    return next((t for t in place.types if t in pillar_types), "")


def collect_pois(
    client: GmapsClient,
    origin: Coordinates,
    diameter_m: float,
    max_minutes: float,
) -> list[Poi]:
    candidates: list[tuple[str, NearbyPlace, float]] = []
    seen: set[str] = set()
    for pillar, types in PILLARS.items():
        places = client.nearby_search(origin, diameter_m / 2, types)
        ranked = sorted(
            places,
            key=lambda p: haversine_m(
                origin, p.location.latitude, p.location.longitude
            ),
        )
        for place in ranked[:K_PER_PILLAR]:
            if place.id in seen:
                continue
            seen.add(place.id)
            straight = haversine_m(
                origin, place.location.latitude, place.location.longitude
            )
            candidates.append((pillar, place, straight))
    if not candidates:
        return []

    destinations = [
        Coordinates(lat=place.location.latitude, lon=place.location.longitude)
        for _, place, _ in candidates
    ]
    routes = {
        route.destination_index: route
        for route in client.drive_matrix(origin, destinations)
        if route.condition == "ROUTE_EXISTS"
    }
    pois: list[Poi] = []
    for index, (pillar, place, straight) in enumerate(candidates):
        route = routes.get(index)
        if route is None or route.duration_s > max_minutes * 60:
            continue
        pois.append(
            Poi(
                pillar=pillar,
                place_id=place.id,
                name=place.display_name.text,
                type=_poi_type(place, PILLARS[pillar]),
                lat=place.location.latitude,
                lon=place.location.longitude,
                straight_m=straight,
                drive_m=route.distance_meters,
                drive_s=route.duration_s,
                rating=place.rating,
                user_rating_count=place.user_rating_count,
                price_level=place.price_level,
            )
        )
    return pois


def search_address(
    client: GmapsClient,
    address: str,
    *,
    locations_db: Path,
    diameter_m: float,
    max_minutes: float,
) -> str:
    geo = client.geocode(address)
    pois = collect_pois(client, geo.coordinates, diameter_m, max_minutes)
    save_location(
        locations_db,
        query=address,
        formatted_address=geo.formatted_address,
        coords=geo.coordinates,
        diameter_m=diameter_m,
        pois=pois,
    )
    lines = [f"# Localização: {geo.formatted_address}"]
    if geo.partial_match:
        lines.append("Aviso: endereço com correspondência parcial.")
    lines += [
        f"- [{poi.pillar}] {poi.name} ({poi.type}): "
        f"{poi.straight_m:.0f} m reta, {poi.drive_m} m de carro, "
        f"{poi.drive_s / 60:.1f} min"
        for poi in pois
    ]
    lines.append(f"POIs gravados: {len(pois)}")
    missing = [pillar for pillar in PILLARS if pillar not in {p.pillar for p in pois}]
    if missing:
        lines.append(f" - Sem POI dentro do tempo máximo: {', '.join(missing)}")
    return "\n".join(lines)
