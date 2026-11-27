"""Zona, CA e incidências de um ponto em SP, do MongoDB do `poc-h3-zones-from-maps`.

Só leitura. Regras em PRD, seção 4, e docs/adr/002-zoneamento-pelo-mongodb.md.
"""

import re
from dataclasses import dataclass
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database

from src.config import settings

Documento = dict[str, Any]

CIDADE = "SP/sao_paulo"
CITY_ID_SP = "b41bdd9e-439c-5fd9-9ea0-4759ab694084"  # id estável no pu_cities
TOLERANCIA_M = 20
SEM_ZONA = ["Praça/Canteiro", "VETADO", "Z99_INDEFINIDO"]
NUMERO = re.compile(r"\d+(?:,\d+)?")
AREA_MENOR = re.compile(r"area_lote < ([\d.]+)")


@dataclass(frozen=True)
class Zoneamento:
    zona: str | None
    zona_ambigua: bool
    ca_basico: float | None
    ca_maximo: float | None
    macroarea: str | None
    operacao_urbana: str | None


def conectar() -> Database[Documento]:
    cliente: MongoClient[Documento] = MongoClient(
        settings.mongodb_uri, serverSelectionTimeoutMS=30_000
    )
    return cliente[settings.mongodb_db]


def consultar(
    db: Database[Documento], lon: float, lat: float, area_terreno_m2: float
) -> Zoneamento:
    ponto = {"type": "Point", "coordinates": [lon, lat]}
    zona, ambigua = _zona(db, ponto)
    parametros = _parametros(db, zona) if zona else {}
    return Zoneamento(
        zona=zona,
        zona_ambigua=ambigua,
        ca_basico=_ca(parametros.get("ca_basico"), area_terreno_m2),
        ca_maximo=_ca(parametros.get("ca_maximo"), area_terreno_m2),
        macroarea=_atributo(db, "macroareas", ponto, "sg_macroarea"),
        operacao_urbana=_atributo(db, "subsetores", ponto, "nm_operacao_urbana"),
    )


def _zona(db: Database[Documento], ponto: Documento) -> tuple[str | None, bool]:
    """Zona que contém o ponto ou a mais próxima no raio; ambígua se há outra."""
    perto = db["features"].find(
        {
            "city": CIDADE,
            "layer": "zones",
            "properties.sigla": {"$nin": SEM_ZONA},
            "geometry": {
                "$nearSphere": {"$geometry": ponto, "$maxDistance": TOLERANCIA_M}
            },
        },
        {"properties.sigla": 1},
    )
    # $nearSphere ordena pela distância; a zona que contém o ponto tem distância 0
    siglas = list(dict.fromkeys(str(d["properties"]["sigla"]) for d in perto))
    if not siglas:
        return None, False
    return siglas[0], len(siglas) > 1


def _parametros(db: Database[Documento], zona: str) -> dict[str, Documento]:
    doc = db["pu_zones"].find_one(
        {"city_id": CITY_ID_SP, "code": zona}, {"parameters": 1}
    )
    if doc is None:
        return {}
    return {p["key"]: p for p in doc["parameters"]}


def _ca(parametro: Documento | None, area_terreno_m2: float) -> float | None:
    """Valor da primeira opção que o terreno atende; None se não for número."""
    if parametro is None:
        return None
    for opcao in parametro.get("options", []):
        condicao = opcao["condition"]
        if condicao in ("", "demais casos"):
            return _numero(opcao["value"])
        limite = AREA_MENOR.fullmatch(condicao)
        if limite is None:
            return None
        if area_terreno_m2 < float(limite[1].replace(".", "")):
            return _numero(opcao["value"])
    return None


def _numero(valor: str) -> float | None:
    return float(valor.replace(",", ".")) if NUMERO.fullmatch(valor) else None


def _atributo(
    db: Database[Documento], camada: str, ponto: Documento, campo: str
) -> str | None:
    doc = db["features"].find_one(
        {
            "city": CIDADE,
            "layer": camada,
            "geometry": {"$geoIntersects": {"$geometry": ponto}},
        },
        {"properties": 1},
    )
    return str(doc["properties"][campo]) if doc else None
