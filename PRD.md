# PRD: PoC de valoração automatizada de terrenos (SP)

> **v2 — 27/11/2026.** Revisão crítica do rascunho inicial, com as decisões do desenvolvedor. Itens
> marcados **(Fase 0)** são verificados nos dados reais antes do resto. Prazo: **1 dia**.

## 1. Problema

O valor do m² de terreno em São Paulo é estimado por comparáveis e avaliação manual. Queremos saber se a
**qualidade da vizinhança a pé** (Índice 15 Minutos) melhora essa estimativa além do que localização e
zoneamento já explicam. Usuário: o próprio desenvolvedor, como insumo de viabilidade de terreno, ao lado do
projeto de zoneamento (`aec-br-poc-zona-sorocaba`).

## 2. Hipótese e critério de aprovação

**Hipótese:** o score 15-Min reduz o erro de um modelo de m² de terreno que já tem localização, área,
zoneamento e data.

**Aprovada se** o MAPE em validação cruzada **espacial** (`GroupKFold` por setor fiscal do SQL) cair com as
features de walkability, frente ao mesmo modelo sem elas (ablação). Também se reportam dois baselines
ingênuos (mediana do m² por setor fiscal e m² de referência da Prefeitura: `Valor Venal de Referência` /
área do terreno) e o R²/RMSE, só como referência.

## 3. Entregáveis (em ordem de prioridade)

1. **Dataset** `data/processed/training_dataset.parquet`: terrenos ITBI limpos + ponto (lote fiscal) + zoneamento + scores.
2. **Score 15-Min** em duas fontes de POI, comparadas na ablação:
   - **OSM** (Overpass): uma consulta por bounding box, cálculo local; sempre roda.
   - **Google Places (New)** Nearby Search: só com chave e dentro do teto de gasto (decisão 2).
3. **Modelo** `XGBRegressor` sobre `log(valor_m2)` + `models/metrics.json` com baseline, ablação e CV espacial.
4. **Notebook** `notebooks/poc_validation.ipynb`: métricas, ablação, feature importance, mapa.
5. **API** (`/health`, `/api/v1/walkability`, `/api/v1/valuate`): só se 1–4 fecharem no dia.

Detalhes em [docs/arquitetura.md](docs/arquitetura.md); ordem em [docs/estrategia.md](docs/estrategia.md);
fontes em [docs/fontes.md](docs/fontes.md).

## 4. Integração com o projeto de zoneamento

O `aec-br-poc-zona-sorocaba` já cobre SP (Lei 18.081/2024, WFS do GeoSampa). Este projeto **não reimplementa
zoneamento**: chama `POST /v1/consulta` da API dele (local, `X-API-Key`).

- **Ponto do terreno:** centroide do lote fiscal do GeoSampa (`lote_cidadao`), achado pelo SQL do ITBI
  ([ADR 001](docs/adr/001-ponto-pelo-lote-fiscal.md)). Sem geocodificação de endereço.
- **Entrada:** `ponto` `[lon, lat]` WGS84 (conversão a partir de EPSG:31983: **(Fase 0)**).
- **Saída usada:** `zona_provavel`, `status` (`zona`/`ambíguo`/`fora`), `incidencias` (operação
  urbana, macroárea) e o CA da `viabilidade` (cenário base). Nome exato do campo de CA: **(Fase 0)**.
- Uma chamada por terreno no lote de treino; resposta salva no parquet (não repete).
- Dependência operacional: API do zoneamento no ar com o MongoDB (`/ready` = 200).

## 5. Regras de dados (resumo)

- Janela: todos os anos do ITBI aberto (desde 2019). Fontes e armadilhas em [docs/fontes.md](docs/fontes.md).
- Filtros: compra e venda; transmissão de 100%; sem fração ideal de condomínio; terra nua: `Descrição do uso (IPTU) = "TERRENO"` e
  `Situação do SQL = "Ativo Territorial"` (regra em [arquitetura](docs/arquitetura.md#regras-de-limpeza-itbi)).
- Colunas lidas **por nome** (o cabeçalho varia entre abas). Ainda **(Fase 0)**: cabeçalhos de 2019–2023,
  contagem de terrenos e valores de `Fração Ideal`.
- **Sem correção monetária:** a data da transação é feature; a previsão usa a data mais recente.
- Outliers por IQR sobre `log(valor_m2)`, global.
- Intervalo de confiança: quantis dos resíduos da CV em escala log (conformal simples).

## 6. Fora de escopo

- Frontend, autenticação, billing, multi-tenancy.
- Imóveis construídos (só terrenos).
- Routes API / tempo de caminhada por rede: distância em linha reta × fator de desvio.
- Equipamentos do GeoSampa e GTFS da SPTrans (OSM cobre os pilares hoje).
- Correção do viés do valor declarado no ITBI (limitação registrada).

## 7. Decisões

| # | Questão | Decisão |
| --- | --- | --- |
| 1 | Fonte de POIs | OSM e Google Places (New), comparados na ablação |
| 2 | Chave e teto de gasto da Google | **em aberto** — sem chave, o braço Google fica fora hoje |
| 3 | Critério de aprovação | walkability reduz o MAPE em CV espacial (seção 2) |
| 4 | Execução | sequencial, começando pela Fase 0 |
| 5 | Recorte | cidade toda (OSM); Google numa amostra limitada pelo teto. Contagem real: **(Fase 0)** |
| 6 | Correção monetária | nenhuma; data como feature |
| 7 | Intervalo de confiança | resíduos da CV (conformal) |
| 8 | Zoneamento e ponto do terreno | zoneamento via API do projeto de zoneamento, chamada com `ponto`; ponto pelo lote fiscal do GeoSampa ([ADR 001](docs/adr/001-ponto-pelo-lote-fiscal.md)) |
| 9 | Python 3.13 / `src.*` sem pacote | fechada (já no `pyproject.toml`) |
| 10 | Baseline pelo valor venal | `Valor Venal de Referência` / área do terreno, além da mediana por setor; também feature candidata do modelo |
| 11 | Organização dos dados | `data/raw|processed|cache`, download nos coletores via `make data`, catálogo em [docs/fontes.md](docs/fontes.md) |

## 8. Riscos

| Risco | Mitigação |
| --- | --- |
| Poucos terrenos no ITBI | Fase 0 conta antes de tudo; fallback `área construída / terreno < 0.15` |
| SQL sem lote no WFS, ou lote desmembrado/unificado depois da transação | Fase 0 mede a taxa de match em ~20 SQLs; SQL sem match sai do dataset |
| Cabeçalhos inconsistentes entre abas e anos do ITBI | Ler por nome de coluna; Fase 0 confere 2019–2023 |
| `lat/lon` absorvem o efeito da vizinhança | É exatamente o que a ablação mede |
| Termos da Google (armazenamento, mapa não-Google) | Braço Google só na análise; mapa do notebook com POIs OSM |
| Valor declarado abaixo do mercado | Limitação registrada |
