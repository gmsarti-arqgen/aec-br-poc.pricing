import argparse
import sys
from collections.abc import Sequence

import httpx
from pydantic import ValidationError

from src.config import Settings
from src.schemas import Coordinates
from src.scoring.gmaps_client import TIMEOUT_S, GmapsClient, GoogleMapsError
from src.scoring.store import save_location
from src.scoring.walkability import PILLARS, collect_pois

DEFAULT_DIAMETER_M = 10_000.0
DEFAULT_MAX_MINUTES = 15.0


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="src.cli",
        description="POIs próximos, de carro, de um endereço ou (lat, lon).",
    )
    parser.add_argument("endereco", nargs="?", help="endereço em texto livre")
    parser.add_argument("--lat", type=float)
    parser.add_argument("--lon", type=float)
    parser.add_argument("--diametro", type=float, default=DEFAULT_DIAMETER_M)
    parser.add_argument("--tempo-max", type=float, default=DEFAULT_MAX_MINUTES)
    args = parser.parse_args(argv)
    has_coords = args.lat is not None and args.lon is not None
    if bool(args.endereco) == has_coords:
        parser.error("informe um endereço ou --lat e --lon (não os dois)")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    settings = Settings()
    if not settings.google_maps_api_key:
        print("Erro: GOOGLE_MAPS_API_KEY não definida no .env", file=sys.stderr)
        return 1
    with httpx.Client(timeout=TIMEOUT_S) as http:
        client = GmapsClient(
            api_key=settings.google_maps_api_key,
            cache_db=settings.gmaps_cache_db,
            http=http,
        )
        return _search_and_save(args, settings, client)


def _search_and_save(
    args: argparse.Namespace, settings: Settings, client: GmapsClient
) -> int:
    address: str | None = None
    try:
        if args.endereco:
            geo = client.geocode(args.endereco)
            coords, address = geo.coordinates, geo.formatted_address
            if geo.partial_match:
                print("Aviso: endereço com correspondência parcial.", file=sys.stderr)
        else:
            coords = Coordinates(lat=args.lat, lon=args.lon)
        pois = collect_pois(client, coords, args.diametro, args.tempo_max)
    except (GoogleMapsError, httpx.HTTPError, ValidationError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    save_location(
        settings.locations_db,
        query=args.endereco or f"{args.lat},{args.lon}",
        formatted_address=address,
        coords=coords,
        diameter_m=args.diametro,
        pois=pois,
    )
    print(f"Localização: {address or f'{coords.lat}, {coords.lon}'}")
    for poi in pois:
        print(
            f"[{poi.pillar}] {poi.name} ({poi.type}): "
            f"{poi.straight_m:.0f} m reta, {poi.drive_m} m de carro, "
            f"{poi.drive_s / 60:.1f} min"
        )
    missing = [pillar for pillar in PILLARS if pillar not in {p.pillar for p in pois}]
    print(f"POIs gravados: {len(pois)}")
    if missing:
        print(f"Sem POI dentro do tempo máximo: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
