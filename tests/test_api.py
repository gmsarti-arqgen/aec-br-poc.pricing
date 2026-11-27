from collections.abc import AsyncIterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
import pytest

from src.api import main
from src.collectors import lotes, zoneamento
from src.collectors.lotes import Lote
from src.collectors.zoneamento import Zoneamento
from src.config import settings

PONTO = {"lat": -23.5818, "lon": -46.6437}
LOTE = Lote("037.100.0199-4", "R PELOTAS, 83", 6549.0, -46.64, -23.58, {}, True)
ZEU = Zoneamento("ZEU", False, 1.0, 4.0, "MUC", None)


@pytest.fixture
async def cliente() -> AsyncIterator[httpx.AsyncClient]:
    transporte = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transporte, base_url="http://teste") as c:
        yield c


@pytest.fixture
def chamadas(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    """Registra as chamadas ao zoneamento e devolve ZEU."""
    registro: list[tuple[Any, ...]] = []

    def consultar(*args: Any) -> Zoneamento:
        registro.append(args[1:])
        return ZEU

    monkeypatch.setattr(zoneamento, "consultar", consultar)
    monkeypatch.setattr(main, "_db", lambda: None)
    return registro


async def test_consulta_usa_ponto_e_area_do_lote(
    cliente: httpx.AsyncClient,
    chamadas: list[tuple[Any, ...]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lotes, "lote_no_ponto", lambda lon, lat: LOTE)

    r = (await cliente.post("/api/v1/consulta", json=PONTO)).json()

    assert chamadas == [(-46.64, -23.58, 6549.0)]
    assert r["zoneamento"]["ca_maximo"] == 4.0
    assert r["lote"]["sql"] == "037.100.0199-4"
    assert r["avisos"] == []


async def test_consulta_fora_de_lote_usa_o_clique_sem_area(
    cliente: httpx.AsyncClient,
    chamadas: list[tuple[Any, ...]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lotes, "lote_no_ponto", lambda lon, lat: None)

    r = (await cliente.post("/api/v1/consulta", json=PONTO)).json()

    assert chamadas == [(PONTO["lon"], PONTO["lat"], None)]
    assert r["lote"] is None
    assert r["avisos"][0].startswith("Nenhum lote a até")


async def test_clique_na_rua_avisa_lote_mais_proximo(
    cliente: httpx.AsyncClient,
    chamadas: list[tuple[Any, ...]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vizinho = replace(LOTE, contem_o_ponto=False)
    monkeypatch.setattr(lotes, "lote_no_ponto", lambda lon, lat: vizinho)

    r = (await cliente.post("/api/v1/consulta", json=PONTO)).json()

    assert chamadas == [(-46.64, -23.58, 6549.0)]
    assert r["avisos"] == ["Ponto fora de lote: usado o lote mais próximo."]


async def test_geosampa_fora_do_ar_nao_derruba_a_consulta(
    cliente: httpx.AsyncClient,
    chamadas: list[tuple[Any, ...]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def falha(lon: float, lat: float) -> Lote:
        raise httpx.ConnectTimeout("timeout")

    monkeypatch.setattr(lotes, "lote_no_ponto", falha)

    r = await cliente.post("/api/v1/consulta", json=PONTO)

    assert r.status_code == 200
    assert r.json()["avisos"][0].startswith("GeoSampa indisponível")


@pytest.mark.parametrize(
    ("zona", "aviso"),
    [
        (Zoneamento(None, False, None, None, None, None), "Nenhuma zona"),
        (Zoneamento("ZC", True, 1.0, 2.0, None, None), "Perto da divisa"),
        (Zoneamento("ZOE", False, None, None, None, None), "CA máximo de ZOE"),
    ],
)
async def test_avisos_do_zoneamento(
    cliente: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    zona: Zoneamento,
    aviso: str,
) -> None:
    monkeypatch.setattr(lotes, "lote_no_ponto", lambda lon, lat: LOTE)
    monkeypatch.setattr(zoneamento, "consultar", lambda *_: zona)
    monkeypatch.setattr(main, "_db", lambda: None)

    avisos = (await cliente.post("/api/v1/consulta", json=PONTO)).json()["avisos"]

    assert any(a.startswith(aviso) for a in avisos)


async def test_ponto_fora_de_sao_paulo(cliente: httpx.AsyncClient) -> None:
    assert (
        await cliente.post("/api/v1/consulta", json={"lat": -22.9, "lon": -43.2})
    ).status_code == 422


async def test_config_e_front(
    cliente: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "google_maps_api_key", "chave")

    assert (await cliente.get("/health")).json() == {"status": "ok"}
    assert (await cliente.get("/api/v1/config")).json() == {
        "google_maps_api_key": "chave"
    }
    assert "app.js" in (await cliente.get("/")).text
    assert "maps.googleapis.com" in (await cliente.get("/app.js")).text
    assert "app.js" in (await cliente.get("/prototipo/")).text


@pytest.fixture
def base_itbi(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    arquivo = tmp_path / "itbi.parquet"
    arquivo.touch()
    monkeypatch.setattr(settings, "itbi_terrenos", arquivo)
    monkeypatch.setattr(settings, "google_maps_api_key", "")
    venda = {
        "sql": "00100800297",
        "data": pd.Timestamp("2026-06-01"),
        "endereco": "R TESTE, 1",
        "bairro": "TESTE",
        "natureza": "1.Compra e venda",
        "situacao": "Ativo Territorial",
        "valor": 1_500_000.0,
        "area_terreno": 500.0,
        "proporcao": 100.0,
        "lat": PONTO["lat"],
        "lon": PONTO["lon"],
    }
    monkeypatch.setattr(main, "_itbi", lambda: pd.DataFrame([venda]))
    monkeypatch.setattr(lotes, "lote_no_ponto", lambda lon, lat: LOTE)
    monkeypatch.setattr(zoneamento, "consultar", lambda *_: ZEU)
    monkeypatch.setattr(main, "_db", lambda: None)


@pytest.mark.usefixtures("base_itbi")
async def test_analise_por_coordenadas(cliente: httpx.AsyncClient) -> None:
    corpo = {"endereco": "Rua Pelotas, 83", "coordenadas": PONTO}

    r = (await cliente.post("/api/v1/analise", json=corpo)).json()

    assert r["endereco"] == "Rua Pelotas, 83"
    assert r["lote"]["sql"] == "037.100.0199-4"
    assert r["zoneamento"]["ca_maximo"] == 4.0
    assert r["estimativa"]["valor_m2"] == 3000.0
    assert r["transacoes"][0]["motivo"] is None
    assert (r["entorno"], r["raio_entorno_m"]) == ([], 1000)
    assert "Sem GOOGLE_MAPS_API_KEY: entorno indisponível." in r["avisos"]


@pytest.mark.usefixtures("base_itbi")
async def test_analise_por_texto_exige_chave_do_google(
    cliente: httpx.AsyncClient,
) -> None:
    r = await cliente.post("/api/v1/analise", json={"endereco": "Rua Pelotas, 83"})

    assert r.status_code == 400


async def test_analise_sem_base_do_itbi(
    cliente: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(settings, "itbi_terrenos", tmp_path / "nao_existe.parquet")

    r = await cliente.post("/api/v1/analise", json={"coordenadas": PONTO})

    assert r.status_code == 503
