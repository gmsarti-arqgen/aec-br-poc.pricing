"""Lotes fiscais do GeoSampa (WFS `lote_cidadao`)."""

from dataclasses import dataclass
from typing import Any

import httpx
from shapely.geometry import Point, shape

WFS_URL = "http://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs"
RAIO_LOTE_PROXIMO_M = 30
# lotes MUNICIPAIS são canteiros e praças, sem SQL nem área
SO_FISCAL = "cd_tipo_lote = 'F'"


@dataclass(frozen=True)
class Lote:
    sql: str
    endereco: str | None
    area_m2: float | None
    lon: float  # ponto interno do lote, não o centroide
    lat: float
    geometria: dict[str, Any]  # GeoJSON em WGS84
    contem_o_ponto: bool  # False quando é o lote mais próximo de um clique na rua


def lote_no_ponto(lon: float, lat: float) -> Lote | None:
    """Lote fiscal que contém o ponto; senão, o mais próximo no raio."""
    ponto = f"SRID=4326;POINT({lon} {lat})"
    features = _buscar(f"INTERSECTS(ge_poligono, {ponto}) AND {SO_FISCAL}", 1)
    if features:
        return _lote(features[0], contem_o_ponto=True)
    raio = f"DWITHIN(ge_poligono, {ponto}, {RAIO_LOTE_PROXIMO_M}, meters)"
    features = _buscar(f"{raio} AND {SO_FISCAL}", 20)
    if not features:
        return None
    clique = Point(lon, lat)
    mais_proximo = min(features, key=lambda f: shape(f["geometry"]).distance(clique))
    return _lote(mais_proximo, contem_o_ponto=False)


def _buscar(filtro: str, limite: int) -> list[dict[str, Any]]:
    resposta = httpx.get(
        WFS_URL,
        params={
            "service": "WFS",
            "version": "2.0.0",
            "request": "GetFeature",
            "typeNames": "geoportal:lote_cidadao",
            "outputFormat": "application/json",
            "srsName": "EPSG:4326",
            "count": limite,
            "CQL_FILTER": filtro,
        },
        timeout=30.0,
    )
    resposta.raise_for_status()
    features: list[dict[str, Any]] = resposta.json()["features"]
    return features


def _lote(feature: dict[str, Any], contem_o_ponto: bool) -> Lote:
    geometria = feature["geometry"]
    p = feature["properties"]
    # o centroide de lote em L ou U pode cair fora dele
    interno = shape(geometria).representative_point()
    area = p.get("qt_area_terreno")
    sql = f"{p['cd_setor_fiscal']}.{p['cd_quadra_fiscal']}.{p['cd_lote']}"
    if p.get("cd_digito_sql"):
        sql += f"-{p['cd_digito_sql']}"
    endereco = p.get("nm_logradouro_completo")
    if endereco and p.get("cd_numero_porta"):
        endereco += f", {p['cd_numero_porta']}"
    return Lote(
        sql=sql,
        endereco=endereco,
        area_m2=float(area) if area else None,
        lon=interno.x,
        lat=interno.y,
        geometria=geometria,
        contem_o_ponto=contem_o_ponto,
    )
