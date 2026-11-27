import pandas as pd
from shapely.geometry import Point, box

from src.collectors import itbi_sp


def _linha(sql: object, numero: object, valor: object = 500_000) -> dict[str, object]:
    return {
        "sql": sql,
        "logradouro": "R PELOTAS ",
        "numero": numero,
        "bairro": " VILA MARIANA",
        "natureza": "1.Compra e venda",
        "valor": valor,
        "data": "2025-03-10",
        "proporcao": 100,
        "situacao": "Ativo Territorial",
        "area_terreno": 250,
        "area_construida": 0,
        "uso": "TERRENO",
    }


def test_preparar_normaliza_sql_endereco_e_junta_o_ponto_do_lote() -> None:
    lote = box(-46.65, -23.59, -46.64, -23.58)
    lotes = pd.DataFrame({"sql": ["00100800297"], "geometry": [lote.wkb]})
    itbi = pd.DataFrame(
        [
            _linha(100800297.0, 83.0),
            _linha("100800297", 99999),  # sem número
            _linha(999, 10),  # sem lote no GeoSampa
            _linha(100800297.0, 5, valor=None),  # sem valor
        ]
    )

    df = itbi_sp.preparar(itbi, lotes)

    assert df["sql"].tolist() == ["00100800297", "00100800297"]
    assert df["endereco"].tolist() == ["R PELOTAS, 83", "R PELOTAS"]
    assert df["bairro"].iloc[0] == "VILA MARIANA"
    assert lote.contains(Point(df["lon"].iloc[0], df["lat"].iloc[0]))
