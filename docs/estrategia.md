# Estratégia de execução

> Base: [PRD.md](../PRD.md) e [arquitetura](arquitetura.md). PoC de 1 dia, **sequencial**, 1 agente. Cada
> fase termina com `make check` verde e um ponto de decisão.

## Fases

```text
[0 Spike de dados] ─go/no-go─▶ [1 Dataset] ─▶ [2 Score 15-Min] ─▶ [3 Modelo + ablação] ─▶ [4 Notebook] ─▶ [5 API]
```

### Fase 0 — Spike de dados (go/no-go)

- [x] Conferir os cabeçalhos do ITBI 2006–2026 ([fontes](fontes.md#itbi--guias-de-itbi-pagas-verificado)): colunas iguais; JAN/OUT-2024 sem cabeçalho
- [ ] Conferir os valores de `Fração Ideal`
- [ ] Contar terrenos por ano após os filtros (32.073 SQLs de terreno distintos no bruto; decidir o tratamento dos SQLs repetidos)
- [x] Testar o WFS `lote_cidadao`: match de 79,1% e conversão para lon/lat WGS84 via `srsName` (lotes em `data/raw/geosampa/lotes.parquet`)
- [ ] Entender os 20,9% de SQLs sem lote (desmembrados/unificados?)
- [ ] Consultar esses pontos no MongoDB `zoning`: zona, `ca_basico`/`ca_maximo` e incidências
  (campos de CA já verificados; ver PRD, seção 4)
- [ ] Confirmar os place types do Google na doc atual e se há chave/teto (PRD, decisão 2)
- **No-go:** menos de ~300 terrenos utilizáveis, ou taxa de match SQL × lote baixa sem plano B.

### Fase 1 — Dataset

- [ ] `config.py`, `schemas.py`, `.env.example` (contratos com o que a Fase 0 mostrou)
- [ ] `make data`: baixa ITBI, lotes e OSM para `data/raw/` (layout em [fontes](fontes.md#organização-dos-dados))
- [ ] `collectors/itbi_sp.py` + `tests/test_itbi_sp.py` (filtros e cálculo do m²)
- [ ] `collectors/lotes.py` + `tests/test_lotes.py`: centroide do lote por SQL
- [ ] `collectors/zoneamento.py` + `tests/test_zoneamento.py`: zona, CA e incidências por ponto (Mongo mockado)

### Fase 2 — Score 15-Min

- [ ] `scoring/pois.py`: Overpass (uma consulta) e Google Places New (cache SQLite, só com chave)
- [ ] `scoring/walkability.py` + `tests/test_walkability.py` (decaimento e pesos, POIs mockados)

### Fase 3 — Modelo

- [ ] `ml/dataset_builder.py` → `training_dataset.parquet`
- [ ] `ml/train.py`: baselines (setor e valor venal), sem walkability, com OSM, com Google; `GroupKFold` por setor → `metrics.json`
- [ ] `ml/predict.py`: previsão + intervalo pelos resíduos da CV

### Fase V — Viabilidade involutiva (prioridade desde o PRD v3)

Não depende das Fases 2–3; usa ITBI, lotes e zoneamento.

- [ ] Fase 0 da viabilidade: letra de cada `padrao_cod`, CUB-SP por tier, fórmula e valores da outorga
- [ ] `ml/involutivo.py` + `tests/test_involutivo.py` (R$/m² informado à mão)
- [ ] `ml/vgv.py` N1 + `tests/test_vgv.py`; seção "Viabilidade" no `relatorio_endereco.ipynb`
- [ ] N2 sem POIs → com OSM → com Google; MAPE em `metrics.json`

### Fase 4 — Notebook

- [ ] `poc_validation.ipynb`: ablação, feature importance, mapa (POIs OSM), conclusão da hipótese

### Fase 5 — API (se sobrar tempo)

- [ ] `api/main.py` + `tests/test_api.py`: `/health`, `/api/v1/walkability`, `/api/v1/valuate`

## Riscos

- Dados externos (ITBI, GeoSampa, Overpass): validados na Fase 0 antes de qualquer contrato.
- MongoDB de zoneamento indisponível ou credencial trocada: a Fase 1 depende dele; resultado salvo no parquet para não repetir.
- Custo Google: cache antes de qualquer lote; testes sempre com mock.
