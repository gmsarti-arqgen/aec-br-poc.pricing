"""Estimativa do R$/m² do terreno pelas transações de terreno comparáveis do ITBI."""

from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

RAIOS_M = (1000, 2000, 3000)  # amplia até ter MIN_COMPARAVEIS
MIN_COMPARAVEIS = 10
PERIODO_MESES = 12
MAX_VENDAS_MESMO_SQL = 3  # acima disso é loteamento vendido por unidade
MAX_TRANSACOES = 300  # mais próximas, para a tela


@dataclass(frozen=True)
class Transacao:
    sql: str
    data: date
    endereco: str
    bairro: str
    lat: float
    lon: float
    distancia_m: float
    area_terreno: float
    valor: float
    valor_m2: float
    motivo: str | None  # None = comparável


@dataclass(frozen=True)
class Estimativa:
    valor_m2: float
    p25: float
    p75: float
    n_comparaveis: int
    n_encontradas: int  # vendas do terreno inteiro no raio e no período
    n_fracoes: int  # vendas de frações de loteamento no raio, fora da análise
    inicio: date
    fim: date
    raio_m: int
    confianca: str
    dispersao: float  # (P75 - P25) / mediana


def distancias_m(df: pd.DataFrame, lat: float, lon: float) -> pd.Series:
    rad = np.radians
    a = (
        np.sin(rad(df["lat"] - lat) / 2) ** 2
        + np.cos(rad(lat))
        * np.cos(rad(df["lat"]))
        * np.sin(rad(df["lon"] - lon) / 2) ** 2
    )
    return 6_371_000 * 2 * np.arcsin(np.sqrt(a))


def motivos(df: pd.DataFrame) -> pd.Series:
    """Motivo de descarte de cada venda do terreno inteiro; None quando é comparável."""
    vendas_sql = df.groupby("sql")["sql"].transform("size")
    regras = [
        (~df["natureza"].str.startswith("1."), "Não é compra e venda"),
        (df["situacao"] != "Ativo Territorial", "Lote não ativo no cadastro"),
        (vendas_sql > MAX_VENDAS_MESMO_SQL, "Loteamento (várias vendas do mesmo SQL)"),
    ]
    motivo = pd.Series(None, index=df.index, dtype=object)
    for condicao, texto in regras:
        motivo[motivo.isna() & condicao] = texto
    # valor atípico só entre os que passaram nas regras anteriores
    log_m2 = np.log(df["valor"] / df["area_terreno"])[motivo.isna()]
    if len(log_m2) >= 4:
        q1, q3 = log_m2.quantile([0.25, 0.75])
        iqr = q3 - q1
        atipico = log_m2[(log_m2 < q1 - 1.5 * iqr) | (log_m2 > q3 + 1.5 * iqr)]
        motivo[atipico.index] = "Valor atípico"
    return motivo


def avaliar(
    itbi: pd.DataFrame, lat: float, lon: float
) -> tuple[list[Transacao], Estimativa | None]:
    fim = itbi["data"].max()
    inicio = fim - pd.DateOffset(months=PERIODO_MESES)
    recentes = itbi[itbi["data"] >= inicio]
    distancia = distancias_m(recentes, lat, lon)

    for raio in RAIOS_M:
        no_raio = recentes[distancia <= raio].assign(distancia_m=distancia)
        inteiros = no_raio[no_raio["proporcao"] >= 100].copy()
        inteiros["motivo"] = motivos(inteiros)
        comparaveis = inteiros[inteiros["motivo"].isna()]
        if len(comparaveis) >= MIN_COMPARAVEIS:
            break

    proximas = inteiros.nsmallest(MAX_TRANSACOES, "distancia_m").to_dict("records")
    transacoes = [_transacao(linha) for linha in proximas]
    if comparaveis.empty:
        return transacoes, None
    m2 = comparaveis["valor"] / comparaveis["area_terreno"]
    mediana, p25, p75 = (float(v) for v in m2.quantile([0.5, 0.25, 0.75]))
    dispersao = (p75 - p25) / mediana
    return transacoes, Estimativa(
        valor_m2=mediana,
        p25=p25,
        p75=p75,
        n_comparaveis=len(comparaveis),
        n_encontradas=len(inteiros),
        n_fracoes=len(no_raio) - len(inteiros),
        inicio=inicio.date(),
        fim=fim.date(),
        raio_m=raio,
        confianca=_confianca(len(comparaveis), dispersao),
        dispersao=dispersao,
    )


def _confianca(n: int, dispersao: float) -> str:
    if n < MIN_COMPARAVEIS or dispersao > 0.6:
        return "Baixa"
    if n < 20 or dispersao > 0.35:
        return "Média"
    return "Alta"


def _transacao(linha: dict[str, Any]) -> Transacao:
    motivo = linha["motivo"]
    return Transacao(
        sql=linha["sql"],
        data=linha["data"].date(),
        endereco=linha["endereco"],
        bairro=linha["bairro"],
        lat=linha["lat"],
        lon=linha["lon"],
        distancia_m=round(linha["distancia_m"]),
        area_terreno=linha["area_terreno"],
        valor=linha["valor"],
        valor_m2=linha["valor"] / linha["area_terreno"],
        motivo=motivo if isinstance(motivo, str) else None,
    )
