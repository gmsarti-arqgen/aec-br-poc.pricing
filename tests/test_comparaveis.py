import pandas as pd
import pytest

from src.ml import comparaveis

LAT, LON = -23.58, -46.64
GRAU_LAT_M = 111_195  # metros por grau de latitude no raio da Terra usado


def _venda(
    sql: str, metros_ao_norte: float, valor_m2: float, **extra: object
) -> dict[str, object]:
    return {
        "sql": sql,
        "data": pd.Timestamp("2026-06-01"),
        "endereco": f"R TESTE, {sql}",
        "bairro": "TESTE",
        "natureza": "1.Compra e venda",
        "situacao": "Ativo Territorial",
        "valor": valor_m2 * 500,
        "area_terreno": 500.0,
        "area_construida": 0.0,
        "proporcao": 100.0,
        "lat": LAT + metros_ao_norte / GRAU_LAT_M,
        "lon": LON,
        **extra,
    }


def _itbi(vendas: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(vendas)


def test_mediana_e_quartis_dos_comparaveis() -> None:
    vendas = [_venda(f"{i:011d}", 100 + i * 10, 1000 * (i + 1)) for i in range(10)]

    transacoes, e = comparaveis.avaliar(_itbi(vendas), LAT, LON)

    assert e is not None
    assert (e.n_comparaveis, e.raio_m, e.n_fracoes) == (10, 1000, 0)
    assert (e.valor_m2, e.p25, e.p75) == (5500.0, 3250.0, 7750.0)
    assert all(t.motivo is None for t in transacoes)
    assert transacoes[0].distancia_m == pytest.approx(100, abs=1)


def test_amplia_o_raio_ate_ter_comparaveis_suficientes() -> None:
    perto = [_venda(f"1{i:010d}", 500, 3000) for i in range(4)]
    longe = [_venda(f"2{i:010d}", 1500, 3200 + i) for i in range(8)]

    _, e = comparaveis.avaliar(_itbi(perto + longe), LAT, LON)

    assert e is not None
    assert (e.raio_m, e.n_comparaveis) == (2000, 12)


def test_motivos_de_descarte_e_fracoes_fora_da_lista() -> None:
    vendas = [_venda(f"{i:011d}", 100, 3000 + i * 10) for i in range(10)]
    vendas += [
        _venda("90000000001", 100, 3000, natureza="12.Dação em pagamento"),
        _venda("90000000002", 100, 3000, situacao="Cancelado Territorial"),
        _venda("90000000003", 100, 300_000),
        _venda("90000000004", 100, 10, proporcao=0.01),
    ]
    vendas += [_venda("90000000005", 100, 3000) for _ in range(4)]  # loteamento

    transacoes, e = comparaveis.avaliar(_itbi(vendas), LAT, LON)

    assert e is not None
    assert (e.n_comparaveis, e.n_encontradas, e.n_fracoes) == (10, 17, 1)
    motivos = {t.sql: t.motivo for t in transacoes if t.motivo}
    assert motivos == {
        "90000000001": "Não é compra e venda",
        "90000000002": "Lote não ativo no cadastro",
        "90000000003": "Valor atípico",
        "90000000005": "Loteamento (várias vendas do mesmo SQL)",
    }


def test_sem_comparaveis_nao_estima() -> None:
    vendas = [_venda("00000000001", 5000, 3000)]  # fora de 3 km

    transacoes, e = comparaveis.avaliar(_itbi(vendas), LAT, LON)

    assert (transacoes, e) == ([], None)


def test_periodo_de_36_meses_a_partir_da_venda_mais_recente() -> None:
    vendas = [_venda(f"{i:011d}", 100, 3000) for i in range(10)]
    vendas.append(_venda("90000000001", 100, 3000, data=pd.Timestamp("2022-01-01")))

    transacoes, e = comparaveis.avaliar(_itbi(vendas), LAT, LON)

    assert e is not None
    assert e.n_encontradas == 10
    assert "90000000001" not in {t.sql for t in transacoes}
