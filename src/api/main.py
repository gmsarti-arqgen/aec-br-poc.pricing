"""API da PoC: CA por ponto (mapa de `front/`) e análise do terreno (`prototipo/`)."""

from functools import cache
from pathlib import Path

import httpx
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pymongo.database import Database

from src.collectors import lotes, zoneamento
from src.collectors.lotes import Lote
from src.collectors.zoneamento import Zoneamento
from src.config import settings
from src.ml.comparaveis import avaliar
from src.schemas import (
    AnaliseRequest,
    AnaliseResponse,
    CategoriaEntorno,
    ConfigFront,
    ConsultaResponse,
    Coordinates,
    Equipamento,
)
from src.scoring.gmaps_client import TIMEOUT_S, GmapsClient, GoogleMapsError
from src.scoring.walkability import PILLARS, haversine_m

RAIZ = Path(__file__).resolve().parents[2]
FRONT = RAIZ / "front"
PROTOTIPO = RAIZ / "prototipo"
RAIO_ENTORNO_M = 1000
CATEGORIAS = {
    "mobilidade": "Mobilidade",
    "abastecimento": "Abastecimento",
    "saude": "Saúde",
    "educacao": "Educação",
    "lazer": "Lazer",
    "servicos": "Serviços",
}

app = FastAPI(title="Pricing de terrenos SP")


@cache
def _db() -> Database[zoneamento.Documento]:
    return zoneamento.conectar()


@cache
def _itbi() -> pd.DataFrame:
    return pd.read_parquet(settings.itbi_terrenos)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/config")
def config() -> ConfigFront:
    return ConfigFront(google_maps_api_key=settings.google_maps_api_key)


@app.post("/api/v1/consulta")
def consulta(ponto: Coordinates) -> ConsultaResponse:
    lote, z, avisos = _lote_e_zona(ponto)
    return ConsultaResponse(coordenadas=ponto, lote=lote, zoneamento=z, avisos=avisos)


@app.post("/api/v1/analise")
def analise(pedido: AnaliseRequest) -> AnaliseResponse:
    if not settings.itbi_terrenos.exists():
        raise HTTPException(503, "Base do ITBI não gerada: rode make itbi.")
    with httpx.Client(timeout=TIMEOUT_S) as http:
        gmaps = (
            GmapsClient(settings.google_maps_api_key, settings.gmaps_cache_db, http)
            if settings.google_maps_api_key
            else None
        )
        endereco, ponto, avisos = _localizar(pedido, gmaps)
        lote, z, avisos_lote = _lote_e_zona(ponto)
        entorno = _entorno(gmaps, ponto) if gmaps else []
    avisos += avisos_lote
    if gmaps is None:
        avisos.append("Sem GOOGLE_MAPS_API_KEY: entorno indisponível.")
    transacoes, estimativa = avaliar(_itbi(), ponto.lat, ponto.lon)
    if estimativa is None:
        avisos.append("Nenhuma transação comparável no raio de 3 km.")
    return AnaliseResponse(
        endereco=endereco or (lote.endereco if lote else None),
        coordenadas=ponto,
        lote=lote,
        zoneamento=z,
        estimativa=estimativa,
        transacoes=transacoes,
        entorno=entorno,
        raio_entorno_m=RAIO_ENTORNO_M,
        avisos=avisos,
    )


def _localizar(
    pedido: AnaliseRequest, gmaps: GmapsClient | None
) -> tuple[str | None, Coordinates, list[str]]:
    if pedido.coordenadas is not None:
        return pedido.endereco, pedido.coordenadas, []
    if gmaps is None or pedido.endereco is None:
        raise HTTPException(400, "Busca por endereço exige GOOGLE_MAPS_API_KEY.")
    try:
        geo = gmaps.geocode(pedido.endereco)
    except (GoogleMapsError, httpx.HTTPError) as erro:
        raise HTTPException(404, f"Endereço não localizado: {erro}") from erro
    if geo.partial_match and not any(c.isdigit() for c in geo.formatted_address):
        # só achou a cidade ou o bairro: analisar esse ponto seria enganoso
        raise HTTPException(404, "Endereço impreciso: escolha uma das sugestões.")
    avisos = (
        ["Endereço localizado só em parte: confira o lote."]
        if geo.partial_match
        else []
    )
    return geo.formatted_address, geo.coordinates, avisos


def _lote_e_zona(ponto: Coordinates) -> tuple[Lote | None, Zoneamento, list[str]]:
    avisos = []
    try:
        lote = lotes.lote_no_ponto(ponto.lon, ponto.lat)
    except httpx.HTTPError:
        lote = None
        avisos.append("GeoSampa indisponível: CA calculado no ponto clicado.")
    else:
        if lote is None:
            avisos.append(
                f"Nenhum lote a até {lotes.RAIO_LOTE_PROXIMO_M} m (rua larga ou praça)."
            )
        elif not lote.contem_o_ponto:
            avisos.append("Ponto fora de lote: usado o lote mais próximo.")

    if lote is None:
        z = zoneamento.consultar(_db(), ponto.lon, ponto.lat, None)
    else:
        z = zoneamento.consultar(_db(), lote.lon, lote.lat, lote.area_m2)

    if z.zona is None:
        avisos.append(f"Nenhuma zona a até {zoneamento.TOLERANCIA_M} m do ponto.")
    if z.zona_ambigua:
        avisos.append("Perto da divisa entre zonas: confira o lote.")
    if z.zona and z.ca_maximo is None:
        avisos.append(
            f"CA máximo de {z.zona} não determinado (sem número ou sem área)."
        )
    return lote, z, avisos


def _entorno(gmaps: GmapsClient, origem: Coordinates) -> list[CategoriaEntorno]:
    categorias = []
    for pilar, tipos in PILLARS.items():
        try:
            lugares = gmaps.nearby_search(origem, RAIO_ENTORNO_M, tipos)
        except httpx.HTTPError:
            lugares = []
        equipamentos = [
            Equipamento(
                nome=lugar.display_name.text,
                lat=lugar.location.latitude,
                lon=lugar.location.longitude,
                distancia_m=round(
                    haversine_m(
                        origem, lugar.location.latitude, lugar.location.longitude
                    )
                ),
            )
            for lugar in lugares
        ]
        equipamentos.sort(key=lambda e: e.distancia_m)
        categorias.append(
            CategoriaEntorno(
                id=pilar, nome=CATEGORIAS.get(pilar, pilar), equipamentos=equipamentos
            )
        )
    return categorias


app.mount("/prototipo", StaticFiles(directory=PROTOTIPO, html=True), name="prototipo")
app.mount("/", StaticFiles(directory=FRONT, html=True), name="front")
