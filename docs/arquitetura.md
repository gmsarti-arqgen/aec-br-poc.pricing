# Arquitetura da PoC

> Fonte técnica da PoC. Requisitos em [PRD.md](../PRD.md); porquê em [decisoes.md](decisoes.md).

## Fluxo

```
ITBI SP (.xlsx) ─▶ itbi_sp.py ─▶ itbi_clean.parquet ─▶ geosampa.py (lat, lon, zona, CA)
                                                              │
(lat, lon) ─▶ walkability.py ─▶ gmaps_client.py (cache SQLite) ┤
                                                              ▼
                                  dataset_builder.py ─▶ training_dataset.parquet
                                                              ▼
                              train.py ─▶ models/avm_sp_v1.joblib + metrics.json
                                                              ▼
                              predict.py ◀── api/main.py (FastAPI)
```

## Estrutura de diretórios

```text
/
├── AGENTS.md  PRD.md  commit-rules.md  README.md  Makefile  pyproject.toml  .env.example
├── data/{raw,processed,cache}/   # xlsx/shapefiles · parquet · gmaps_cache.db (git ignora o conteúdo)
├── models/                       # avm_sp_v1.joblib + metrics.json
├── notebooks/poc_validation.ipynb
├── src/
│   ├── config.py  schemas.py
│   ├── collectors/{itbi_sp.py, geosampa.py}
│   ├── scoring/{gmaps_client.py, walkability.py}
│   ├── ml/{dataset_builder.py, train.py, predict.py}
│   └── api/main.py
└── tests/{test_walkability.py, test_api.py}
```

## Contratos (`src/schemas.py`)

Pydantic v2; todos os módulos respeitam estes modelos.

- `Coordinates(lat ∈ [-24.0, -23.3], lon ∈ [-46.9, -46.3])`
- `WalkabilityResponse(coordinates, score_total ∈ [0,100], pillars: dict[str, float], nearest_pois: dict[str, list[dict]])`
- `ValuationRequest(lat, lon, area_terreno_m2 > 10, zona_uso?: str, ca_maximo?: float)`
- `ValuationResponse(coordinates, walkability_score, estimated_price_per_m2, estimated_total_value, confidence_interval_m2: tuple[float, float], model_version)`

## Índice de Cidade em 15 Minutos ($S_{15}$)

| Pilar | Place types (a validar — PRD, decisão 5) | Peso |
| :--- | :--- | :---: |
| Mobilidade | `subway_station`, `train_station`, `bus_station`, `transit_station` | 0.25 |
| Abastecimento | `supermarket`, `grocery_or_supermarket`, `bakery` | 0.20 |
| Saúde | `hospital`, `pharmacy`, `doctor` | 0.15 |
| Educação | `school`, `primary_school`, `university` | 0.15 |
| Lazer | `park`, `gym`, `cultural_center` | 0.15 |
| Serviços | `restaurant`, `bank`, `post_office` | 0.10 |

Por pilar: até **k=3** POIs mais próximos num raio de **1500 m** (Nearby Search); tempo $t$ (min) a pé via Routes/Distance Matrix (`WALKING`).

Pontuação do POI $P(t)$:

- $t \le 5$: `1.0`
- $5 < t \le 15$: `1.0 - 0.07 * (t - 5)` (de 1.0 a 0.3)
- $15 < t \le 25$: `0.3 * (1 - (t - 15) / 10)` (de 0.3 a 0)
- $t > 25$: `0.0`

**Ruído:** para `hospital`, `bus_station`, `train_station` com $t < 1.5$ min, multiplicar o sub-score por `0.85`.

$S_c = 100 \cdot (0.7 \cdot P(t_1) + 0.3 \cdot P(t_2))$ e $S_{15} = \sum_c w_c S_c$.

## Regras de limpeza ITBI

- **Fonte:** Prefeitura de SP → Secretaria da Fazenda → *Guias de ITBI Pagas* (`.xlsx`).
- **Colunas:** `N° do Cadastro (SQL)`, `Nome do Logradouro`, `Número`, `Bairro`, `CEP`, `Valor de Transação (declarado pelo contribuinte)`, `Data de Transação`, `Área do Terreno (m2)`, `Área Construída (m2)`, `Uso (Descrição)`, `Proporção Transmitida (%)`.
- **Passos:**
  1. Manter `Proporção Transmitida (%) == 100`.
  2. Terra nua: `Área Construída == 0` ou `Uso` contém `"TERRENO"`. Fallback se o distrito tiver < 200 registros: incluir `Área Construída / Área Terreno < 0.15`.
  3. `valor_m2_terreno = Valor de Transação / Área do Terreno`.
  4. Corrigir monetariamente até a data atual (índice: PRD, decisão 2).
  5. Remover outliers por distrito via IQR (fora de $Q1 - 1.5\,IQR$ e $Q3 + 1.5\,IQR$).

## Cache da Google Maps

`gmaps_client.py` expõe `nearby_search`, `walking_matrix` e `geocode_address`. SQLite em `data/cache/gmaps_cache.db`, chave = hash da requisição, `timeout=30.0`, `PRAGMA journal_mode=WAL;`.

## Modelo

`XGBRegressor` com K-Fold CV, alvo `log(valor_m2_terreno)`; features: `walkability_score`, sub-scores dos pilares, `area_terreno_m2`, `lat`, `lon`, `ca_maximo`. Saída: `models/avm_sp_v1.joblib` e `models/metrics.json`.

## Configuração

`src/config.py` com `pydantic-settings`; única fonte de variáveis de ambiente (`GOOGLE_MAPS_API_KEY`).
