from typing import Any

import httpx
import pytest
from shapely.geometry import Point, shape

from src.collectors import lotes

# lote em L: o centroide cai fora do polígono
LOTE_EM_L = {
    "type": "Polygon",
    "coordinates": [[[0, 0], [10, 0], [10, 1], [1, 1], [1, 10], [0, 10], [0, 0]]],
}
PROPRIEDADES = {
    "cd_setor_fiscal": "037",
    "cd_quadra_fiscal": "100",
    "cd_lote": "0199",
    "cd_digito_sql": "4",
    "qt_area_terreno": 6549,
    "nm_logradouro_completo": "R PELOTAS",
    "cd_numero_porta": "83",
}


def _quadrado(x: float, propriedades: dict[str, Any]) -> dict[str, Any]:
    anel = [[x, 0], [x + 1, 0], [x + 1, 1], [x, 1], [x, 0]]
    return {
        "geometry": {"type": "Polygon", "coordinates": [anel]},
        "properties": propriedades,
    }


def _responder(
    monkeypatch: pytest.MonkeyPatch,
    contem: list[dict[str, Any]],
    proximos: list[dict[str, Any]] | None = None,
) -> None:
    """WFS falso: INTERSECTS devolve `contem`; DWITHIN devolve `proximos`."""

    def get(url: str, params: dict[str, Any], **_: Any) -> httpx.Response:
        intersects = params["CQL_FILTER"].startswith("INTERSECTS")
        features = contem if intersects else proximos or []
        return httpx.Response(
            200, json={"features": features}, request=httpx.Request("GET", url)
        )

    monkeypatch.setattr(httpx, "get", get)


def test_lote_com_sql_area_e_ponto_interno(monkeypatch: pytest.MonkeyPatch) -> None:
    _responder(monkeypatch, [{"geometry": LOTE_EM_L, "properties": PROPRIEDADES}])

    lote = lotes.lote_no_ponto(-46.64, -23.58)

    assert lote is not None
    assert (lote.sql, lote.endereco, lote.area_m2, lote.contem_o_ponto) == (
        "037.100.0199-4",
        "R PELOTAS, 83",
        6549.0,
        True,
    )
    assert shape(LOTE_EM_L).contains(Point(lote.lon, lote.lat))


def test_lote_sem_digito_nem_area(monkeypatch: pytest.MonkeyPatch) -> None:
    propriedades = {
        **PROPRIEDADES,
        "cd_lote": "0000",
        "cd_digito_sql": None,
        "qt_area_terreno": None,
        "nm_logradouro_completo": None,
    }
    _responder(monkeypatch, [{"geometry": LOTE_EM_L, "properties": propriedades}])

    lote = lotes.lote_no_ponto(-46.64, -23.58)

    assert lote is not None
    assert (lote.sql, lote.endereco, lote.area_m2) == ("037.100.0000", None, None)


def test_clique_na_rua_usa_o_lote_mais_proximo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    longe = _quadrado(5, {**PROPRIEDADES, "cd_lote": "0005"})
    perto = _quadrado(2, {**PROPRIEDADES, "cd_lote": "0002"})
    _responder(monkeypatch, [], [longe, perto])

    lote = lotes.lote_no_ponto(1.5, 0.5)

    assert lote is not None
    assert (lote.sql, lote.contem_o_ponto) == ("037.100.0002-4", False)


def test_nenhum_lote_no_raio(monkeypatch: pytest.MonkeyPatch) -> None:
    _responder(monkeypatch, [])

    assert lotes.lote_no_ponto(-46.64, -23.58) is None
