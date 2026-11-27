# Arquitetura da PoC

> Fonte técnica da PoC. Requisitos em [PRD.md](../PRD.md); porquê em [decisoes.md](decisoes.md);
> fontes de dados em [fontes.md](fontes.md).

## Fluxo

```text
ITBI SP (.xlsx) ─▶ itbi_sp.py ─▶ itbi_clean.parquet
                                       │ SQL
                                       ▼
        GeoSampa WFS ─▶ lotes.py ─▶ lotes.parquet (centroide do lote)
                                       │ ponto [lon, lat]
                                       ▼
                     zoneamento.py ─▶ MongoDB zoning (poc-h3-zones-from-maps)
                                       │ ponto, zona, ca_basico, ca_maximo, incidências
                                       ▼
          walkability.py ◀── pois.py (OSM Overpass | Google Places New, cache SQLite)
                                       ▼
                        dataset_builder.py ─▶ training_dataset.parquet
                                       ▼
                        train.py ─▶ models/avm_sp_v1.joblib + metrics.json
                                       ▼
                        predict.py ◀── api/main.py (FastAPI, último)
```

## Estrutura de diretórios

```text
src/
├── config.py  schemas.py
├── collectors/{itbi_sp.py, lotes.py, zoneamento.py}
├── scoring/{gmaps_client.py, walkability.py, store.py}
├── cli.py
├── ml/{dataset_builder.py, train.py, predict.py}
└── api/main.py
front/{index.html, styles.css, app.js}  # mapa do CA (Google Maps), servido pela API em /
tests/{test_itbi_sp.py, test_lotes.py, test_zoneamento.py, test_walkability.py, test_api.py}
notebooks/poc_validation.ipynb

```

## Contratos (`src/schemas.py`)

Pydantic v2. Escritos **depois** da Fase 0, com as colunas e respostas reais.

- `Coordinates(lat ∈ [-24.0, -23.3], lon ∈ [-46.9, -46.3])`
- `WalkabilityResponse(coordinates, fonte: "osm" | "google", score_total ∈ [0,100], pillars: dict[str, float])`
- `ValuationRequest(lat, lon, area_terreno_m2 > 10)`: zona e CA vêm do MongoDB de zoneamento, não do usuário
- `ValuationResponse(coordinates, zona, walkability_score, estimated_price_per_m2, estimated_total_value, confidence_interval_m2: tuple[float, float], model_version, avisos: list[str])`; `avisos` sinaliza `ambíguo`/`fora` e ponto fora da área de treino

## Lotes (`collectors/lotes.py`)

Consulta o WFS do GeoSampa (`geoportal:lote_cidadao`) só para as quadras/SQLs presentes no ITBI, calcula o
centroide do polígono e salva `data/raw/geosampa/lotes.parquet`. Chave de junção: SQL (setor + quadra + lote
+ dígito). SQL sem match fica fora do dataset. Ver [fontes](fontes.md#geosampa--lotes-fiscais-wfs) e
[ADR 001](adr/001-ponto-pelo-lote-fiscal.md).

## Zoneamento (`collectors/zoneamento.py`)

Leitura direta (`pymongo`, só leitura) do database `zoning` publicado pelo `poc-h3-zones-from-maps`, com
`[lon, lat]` do lote. Regras completas no [PRD, seção 4](../PRD.md#4-integração-com-o-projeto-de-zoneamento):

- zona: `features` (`layer: "zones"`), polígono que contém o ponto ou o mais próximo a até 20 m, sem
  `Praça/Canteiro`, `VETADO` e `Z99_INDEFINIDO`; duas zonas a até 20 m → `zona_ambigua`;
- CA: `pu_zones` (`code` = sigla), `ca_basico` e `ca_maximo`; ZEIS condicionais pela área do terreno,
  ZEP/ZOE sem número → nulo;
- incidências: camadas `macroareas` e `subsetores` (operação urbana) no mesmo ponto.

## Mapa do CA (`front/` + `api/main.py`)

`make api` e abrir `http://127.0.0.1:8000`. A página carrega a chave do Google por `GET /api/v1/config` e,
a cada clique, chama `POST /api/v1/consulta` `{lat, lon}`:

1. `lotes.lote_no_ponto`: lote fiscal que contém o clique (WFS `lote_cidadao`, filtro `INTERSECTS`);
2. com lote, `zoneamento.consultar` no ponto interno do lote e com a área dele; sem lote, no clique e sem área;
3. resposta `{coordenadas, lote, zoneamento, avisos}`; o preço entra depois como mais um bloco.

`GOOGLE_MAPS_API_KEY` vai para o navegador: restringir a chave por referrer no Google Cloud.

## Análise do terreno (`prototipo/` + `POST /api/v1/analise`)

`make itbi` gera `data/processed/itbi_terrenos.parquet` (`collectors/itbi_sp.py`: linhas de terreno do ITBI
2023–2026, SQL normalizado, ponto interno do lote de `lotes.parquet`). `make api` e abrir
`http://127.0.0.1:8000/prototipo/`. A análise junta lote e zona (mesma lógica do mapa do CA), comparáveis do
ITBI (`ml/comparaveis.py`) e entorno do Google Places (`scoring/gmaps_client.py`). Regras no
[PRD, seção 4.2](../PRD.md#42-protótipo-da-plataforma-de-avaliação-dados-reais).

## Índice de Cidade em 15 Minutos ($S_{15}$)

| Pilar | OSM (tags) | Google Places New (a validar na doc) | Peso |
| :--- | :--- | :--- | :---: |
| Mobilidade | `railway=station`, `station=subway`, `highway=bus_stop` | `subway_station`, `train_station`, `bus_stop` | 0.25 |
| Abastecimento | `supermarket`, `grocery_store`, `bakery` | 0.20 |
| Saúde | `amenity=hospital`, `amenity=pharmacy`, `amenity=clinic` | `hospital`, `pharmacy`, `doctor` | 0.15 |
| Educação | `amenity=school`, `amenity=university` | `school`, `primary_school`, `university` | 0.15 |
| Lazer | `leisure=park`, `leisure=fitness_centre` | `park`, `gym` | 0.15 |
| Serviços | `amenity=restaurant`, `amenity=bank`, `amenity=post_office` | `restaurant`, `bank`, `post_office` | 0.10 |

Por pilar: até **k=6** POIs mais próximos em linha reta num círculo de diâmetro configurável (Nearby Search; padrão 10000 m, raio = diâmetro / 2); tempo $t$ (min) **de carro** via Routes API `computeRouteMatrix` (`DRIVE`, `TRAFFIC_UNAWARE`). Ver [ADR 001](adr/001-deslocamento-de-carro.md): a pontuação abaixo ainda está escrita para a pé e está pendente de revisão.
- **OSM:** uma consulta Overpass pelo bounding box dos terrenos, salva em `data/raw/`; vizinhos por
  `scipy`/`sklearn` `BallTree` (haversine), sem chamada por terreno.
- **Google:** Nearby Search (New) por pilar e terreno, `rankPreference=DISTANCE`, raio 1500 m, cache SQLite.
- Tempo a pé: $t = 1.3 \cdot d_{reta} / 80$ min. Sem Routes API.

Pontuação do POI $P(t)$:

- $t \le 5$: `1.0`
- $5 < t \le 15$: `1.0 - 0.07 * (t - 5)` (de 1.0 a 0.3)
- $15 < t \le 25$: `0.3 * (1 - (t - 15) / 10)` (de 0.3 a 0)
- $t > 25$: `0.0`

$S_c = 100 \cdot (0.7 \cdot P(t_1) + 0.3 \cdot P(t_2))$ com os 2 POIs mais próximos, e $S_{15} = \sum_c w_c S_c$.
Os pesos servem só ao score exibido; o modelo recebe os sub-scores.

## Regras de limpeza ITBI

- **Fonte:** *Guias de ITBI Pagas*, um `.xlsx` por ano, desde 2019 (detalhes em [fontes](fontes.md#itbi--guias-de-itbi-pagas-verificado)).
- **Leitura:** uma aba por mês (ignorar `LEGENDA`, `EXPLICAÇÕES`, `Tabela de USOS`, `Tabela de PADRÕES`),
  colunas **por nome**: o cabeçalho varia entre abas.
- **Colunas usadas:** `N° do Cadastro (SQL)`, `Natureza de Transação`,
  `Valor de Transação (declarado pelo contribuinte)`, `Data de Transação`, `Valor Venal de Referência`,
  `Proporção Transmitida (%)`, `Situação do SQL`, `Área do Terreno (m2)`, `Testada (m)`, `Fração Ideal`,
  `Área Construída (m2)`, `Descrição do uso (IPTU)`.
- **Passos:**
  1. `Natureza de Transação` = `1.Compra e venda`; `Proporção Transmitida (%) == 100`; sem fração ideal de
     condomínio (valores de `Fração Ideal`: **(Fase 0)**).
  2. Terra nua: `Descrição do uso (IPTU) == "TERRENO"` e `Situação do SQL == "Ativo Territorial"`. Fallback se
     houver poucos registros: `Área Construída (m2) / Área do Terreno (m2) < 0.15`.
  3. `valor_m2 = Valor de Transação / Área do Terreno`; `valor_m2_ref = Valor Venal de Referência / Área do Terreno`.
  4. SQL como inteiro de 11 dígitos (vem como float no xlsx).
  5. Outliers: IQR sobre `log(valor_m2)`, global.
  6. Mesmo SQL repetido fica no mesmo grupo da CV.
`GmapsClient` expõe `geocode`, `nearby_search` e `drive_matrix`. Cache SQLite em `data/cache/gmaps_cache.db`, chave = SHA-256 do endpoint e do corpo da requisição (sem a chave da API), sem expiração; respostas com erro não são gravadas. `timeout=30.0`, `PRAGMA journal_mode=WAL;`.

A base de localizações (`data/processed/locations.db`, módulo `scoring/store.py`) tem `locations` (uma linha por coordenada e diâmetro) e `location_pois` (POIs com distância reta e de carro, filha de `locations`).

## Modelo

- Alvo `log(valor_m2)`. Features: `area_terreno_m2`, `lat`, `lon`, data (ano + mês), zona (categórica),
  `ca_basico`, `ca_maximo`, `zona_ambigua`, incidências (operação urbana, macroárea), `Testada (m)`, `valor_m2_ref` (candidata) e os sub-scores de walkability.
- Validação: `GroupKFold` pelo setor fiscal (3 primeiros dígitos do SQL).
- Baselines: mediana do `valor_m2` por setor fiscal e `valor_m2_ref` (m² de referência da Prefeitura).
- Comparação em `metrics.json`: baselines, modelo sem walkability, com OSM, com Google.
- Intervalo de confiança: quantis 10% e 90% dos resíduos da CV em escala log, aplicados à previsão.
- Saída: `models/avm_sp_v1.joblib` e `models/metrics.json`.

## Viabilidade involutiva (`ml/vgv.py`, `ml/involutivo.py`)

Regras e premissas em [PRD, seção 2.1](../PRD.md#21-viabilidade-involutiva) e decisão 17.

- `vgv.py`: vendas de apartamento novo do ITBI (`acc` até 2 anos antes da venda, compra e venda, 100%),
  com tier de produto e ponto do lote; **N1** = mediana do R$/m² do mesmo tier a até 1,5 km nos últimos
  24 meses (mínimo de 10 vendas); **N2** = `XGBRegressor` em `log(R$/m²)` com ablação dos POIs, `GroupKFold`
  por setor fiscal.
- `involutivo.py`: funções puras sobre área, CA, R$/m² por tier, CUB e premissas → VGV, custo, outorga,
  valor máximo do terreno e folga.
- CUB-SP manual em `data/raw/cub_sp.csv` (Sinduscon-SP).

## Configuração

`src/config.py` com `pydantic-settings`: `GOOGLE_MAPS_API_KEY` (opcional), `MONGODB_URI`,
`MONGODB_DB` (padrão `zoning`). Variáveis listadas sem valor no `.env.example`.
