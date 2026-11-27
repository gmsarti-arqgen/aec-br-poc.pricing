"""Transações de terreno do ITBI (Guias de ITBI pagas) com o ponto do lote fiscal.

Gera `settings.itbi_terrenos`: `uv run python -m src.collectors.itbi_sp [anos]`.
Regras de leitura em docs/fontes.md (ITBI).
"""

import sys
from pathlib import Path

import pandas as pd
from shapely import wkb

from src.config import settings

ITBI_DIR = Path("data/raw/itbi")
LOTES = Path("data/raw/geosampa/lotes.parquet")
SQL = "N° do Cadastro (SQL)"
# ordem padrão das 28 colunas, para as abas sem linha de cabeçalho (JAN e OUT de 2024)
COLUNAS_PADRAO = [
    SQL, "Nome do Logradouro", "Número", "Complemento", "Bairro", "Referência", "CEP",
    "Natureza de Transação", "Valor de Transação (declarado pelo contribuinte)",
    "Data de Transação", "Valor Venal de Referência", "Proporção Transmitida (%)",
    "Valor Venal de Referência (proporcional)", "Base de Cálculo adotada",
    "Tipo de Financiamento", "Valor Financiado", "Cartório de Registro",
    "Matrícula do Imóvel", "Situação do SQL", "Área do Terreno (m2)", "Testada (m)",
    "Fração Ideal", "Área Construída (m2)", "Uso (IPTU)", "Descrição do uso (IPTU)",
    "Padrão (IPTU)", "Descrição do padrão (IPTU)", "ACC (IPTU)",
]  # fmt: skip
USADAS = {
    SQL: "sql",
    "Nome do Logradouro": "logradouro",
    "Número": "numero",
    "Bairro": "bairro",
    "Natureza de Transação": "natureza",
    "Valor de Transação (declarado pelo contribuinte)": "valor",
    "Data de Transação": "data",
    "Proporção Transmitida (%)": "proporcao",
    "Situação do SQL": "situacao",
    "Área do Terreno (m2)": "area_terreno",
    "Área Construída (m2)": "area_construida",
    "Descrição do uso (IPTU)": "uso",
}


def ler_ano(caminho: Path) -> pd.DataFrame:
    """Linhas de terreno de todas as abas mensais de um xlsx do ITBI."""
    abas = pd.read_excel(caminho, sheet_name=None)
    meses = []
    for nome, df in abas.items():
        if "-" not in nome:  # LEGENDA, EXPLICAÇÕES, tabelas
            continue
        if SQL not in df.columns:
            df = pd.read_excel(caminho, sheet_name=nome, header=None)
            df = df.iloc[:, : len(COLUNAS_PADRAO)].set_axis(COLUNAS_PADRAO, axis=1)
        # cabeçalho varia entre abas: lê por nome e ignora colunas repetidas
        df = df.loc[:, ~df.columns.duplicated()].reindex(columns=list(USADAS))
        meses.append(df.rename(columns=USADAS))
    ano = pd.concat(meses, ignore_index=True)
    return ano[ano["uso"].astype(str).str.strip() == "TERRENO"]


def preparar(itbi: pd.DataFrame, lotes: pd.DataFrame) -> pd.DataFrame:
    """Normaliza tipos e junta o ponto interno do lote pelo SQL."""
    df = itbi.dropna(subset=["sql", "valor", "area_terreno", "data"]).copy()
    df["sql"] = pd.to_numeric(df["sql"], errors="coerce")
    df = df.dropna(subset=["sql"])
    df["sql"] = df["sql"].astype("int64").astype(str).str.zfill(11)
    df["data"] = pd.to_datetime(df["data"], errors="coerce")
    for coluna in ["valor", "area_terreno", "area_construida", "proporcao"]:
        df[coluna] = pd.to_numeric(df[coluna], errors="coerce")
    df = df[(df["area_terreno"] > 0) & (df["valor"] > 0) & df["data"].notna()]
    numero = df["numero"].astype(str).str.replace(r"\.0$", "", regex=True)
    # o ITBI usa 0 e 99999 quando o imóvel não tem número
    sem_numero = numero.isin(["0", "99999", "nan", ""])
    df["endereco"] = df["logradouro"].astype(str).str.strip()
    df.loc[~sem_numero, "endereco"] += ", " + numero[~sem_numero]
    df["natureza"] = df["natureza"].astype(str).str.strip()
    df["situacao"] = df["situacao"].astype(str).str.strip()
    df["bairro"] = df["bairro"].astype(str).str.strip()

    pontos = lotes[["sql", "geometry"]].copy()
    interno = pontos["geometry"].map(lambda g: wkb.loads(g).representative_point())
    pontos["lon"] = interno.map(lambda p: p.x)
    pontos["lat"] = interno.map(lambda p: p.y)
    df = df.merge(pontos[["sql", "lat", "lon"]], on="sql", how="inner")
    colunas = ["sql", "data", "endereco", "bairro", "natureza", "situacao", "valor"]
    colunas += ["area_terreno", "area_construida", "proporcao", "lat", "lon"]
    return df[colunas].reset_index(drop=True)


def main(anos: list[str]) -> None:
    itbi = pd.concat(
        [ler_ano(ITBI_DIR / f"GUIAS_DE_ITBI_PAGAS_{ano}.xlsx") for ano in anos],
        ignore_index=True,
    )
    df = preparar(itbi, pd.read_parquet(LOTES))
    settings.itbi_terrenos.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(settings.itbi_terrenos, index=False)
    print(
        f"{len(itbi)} linhas de terreno; {len(df)} com lote -> {settings.itbi_terrenos}"
    )


if __name__ == "__main__":
    main(sys.argv[1:] or ["2023", "2024", "2025", "2026"])
