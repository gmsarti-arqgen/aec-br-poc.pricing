from typing import Any
from unittest.mock import MagicMock

import pytest

from src.collectors import zoneamento

ZEIS_1 = [
    {"key": "ca_basico", "options": [{"value": "1", "condition": ""}]},
    {
        "key": "ca_maximo",
        "options": [
            {"value": "2", "condition": "area_lote < 1.000"},
            {"value": "2,5", "condition": "demais casos"},
        ],
    },
]


def _db(
    siglas: list[str],
    parametros: list[dict[str, Any]] | None = None,
    camadas: dict[str, dict[str, str]] | None = None,
) -> MagicMock:
    features = MagicMock()
    features.find.return_value = [{"properties": {"sigla": s}} for s in siglas]
    features.find_one.side_effect = lambda filtro, _: (
        {"properties": camadas[filtro["layer"]]}
        if camadas and filtro["layer"] in camadas
        else None
    )
    pu_zones = MagicMock()
    pu_zones.find_one.return_value = (
        None if parametros is None else {"parameters": parametros}
    )
    db = MagicMock()
    db.__getitem__.side_effect = {"features": features, "pu_zones": pu_zones}.get
    return db


def test_zona_com_ca_e_incidencias() -> None:
    parametros = [
        {"key": "ca_basico", "options": [{"value": "1", "condition": ""}]},
        {"key": "ca_maximo", "options": [{"value": "0,6", "condition": ""}]},
    ]
    camadas = {
        "macroareas": {"sg_macroarea": "MUC"},
        "subsetores": {"nm_operacao_urbana": "FARIA LIMA"},
    }
    db = _db(["ZM"], parametros, camadas)

    r = zoneamento.consultar(db, -46.68, -23.58, 500)

    assert r == zoneamento.Zoneamento(
        zona="ZM",
        zona_ambigua=False,
        ca_basico=1.0,
        ca_maximo=0.6,
        macroarea="MUC",
        operacao_urbana="FARIA LIMA",
    )


def test_duas_zonas_no_raio_usa_a_mais_proxima_e_marca_ambigua() -> None:
    db = _db(["ZC", "ZC", "ZEMP"], ZEIS_1)

    r = zoneamento.consultar(db, -46.68, -23.58, 500)

    assert (r.zona, r.zona_ambigua) == ("ZC", True)


def test_sem_zona_no_raio() -> None:
    db = _db([])

    r = zoneamento.consultar(db, -46.68, -23.58, 500)

    assert (r.zona, r.ca_basico, r.ca_maximo) == (None, None, None)
    db["pu_zones"].find_one.assert_not_called()


@pytest.mark.parametrize(("area", "esperado"), [(800, 2.0), (1000, 2.5)])
def test_ca_condicionado_pela_area_do_lote(area: float, esperado: float) -> None:
    db = _db(["ZEIS-1"], ZEIS_1)

    assert zoneamento.consultar(db, -46.68, -23.58, area).ca_maximo == esperado


def test_ca_condicionado_sem_area_vira_nulo() -> None:
    db = _db(["ZEIS-1"], ZEIS_1)

    r = zoneamento.consultar(db, -46.68, -23.58, None)

    assert (r.ca_basico, r.ca_maximo) == (1.0, None)


@pytest.mark.parametrize(
    "opcoes",
    [
        [{"value": "fora do quadro lpuos_quadro_3", "condition": ""}],
        [
            {"value": "2", "condition": "testada < 10"},
            {"value": "4", "condition": "demais casos"},
        ],
        [],
    ],
)
def test_ca_sem_numero_ou_condicao_desconhecida_vira_nulo(
    opcoes: list[dict[str, str]],
) -> None:
    db = _db(["ZEP"], [{"key": "ca_maximo", "options": opcoes}])

    assert zoneamento.consultar(db, -46.68, -23.58, 500).ca_maximo is None


def test_zona_sem_parametros_publicados() -> None:
    db = _db(["ZPR"], None)

    r = zoneamento.consultar(db, -46.68, -23.58, 500)

    assert (r.zona, r.ca_basico) == ("ZPR", None)


@pytest.mark.parametrize(
    ("area", "altura", "to", "gabarito"),
    [(400, "28", 0.85, "28 m"), (800, "não se aplica", 0.7, "Sem limite")],
)
def test_to_gabarito_e_nome_da_zona(
    area: float, altura: str, to: float, gabarito: str
) -> None:
    formula = "min({}, 1 - se_na(taxa_permeabilidade, 0))"
    parametros = [
        {
            "key": "to_maxima",
            "options": [
                {"value": formula.format("0.85"), "condition": "area_lote < 500"},
                {"value": formula.format("0.7"), "condition": "demais casos"},
            ],
        },
        {"key": "altura_maxima", "options": [{"value": altura, "condition": ""}]},
    ]
    db = _db(["ZM"])
    db["pu_zones"].find_one.return_value = {
        "name": "Zona Mista",
        "parameters": parametros,
    }

    r = zoneamento.consultar(db, -46.68, -23.58, area)

    assert (r.nome_zona, r.to_maxima, r.gabarito) == ("Zona Mista", to, gabarito)
