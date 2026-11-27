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

O `poc-h3-zones-from-maps` já cobre SP (Lei 18.081/2024, WFS do GeoSampa) e publica no MongoDB (database
`zoning`) os polígonos das zonas e os parâmetros de cada zona (do `aec-br-parametros`). Este projeto **não
reimplementa zoneamento**: lê esse banco direto (`pymongo`, só leitura), sem subir a API nem clonar o motor.

- **Ponto do terreno:** centroide do lote fiscal do GeoSampa (`lote_cidadao`), achado pelo SQL do ITBI
  ([ADR 001](docs/adr/001-ponto-pelo-lote-fiscal.md)). Sem geocodificação de endereço.
- **Entrada:** `[lon, lat]` WGS84 (conversão a partir de EPSG:31983: **(Fase 0)**).
- **Zona:** `zoning.features` (`city: "SP/sao_paulo"`, `layer: "zones"`, `properties.sigla`):
  1. polígono que contém o ponto (`$geoIntersects`); senão, o mais próximo a até 20 m (`$nearSphere`);
  2. ignora `Praça/Canteiro`, `VETADO` e `Z99_INDEFINIDO` (sem zona na lei);
  3. duas zonas diferentes a até 20 m → a do ponto (ou a mais próxima) e `zona_ambigua = True`.
- **CA:** `zoning.pu_zones` (cidade São Paulo, `code` = sigla), `parameters[key]` para `ca_basico` e
  `ca_maximo`; `value` é texto com vírgula decimal (`"0,6"` → `0.6`).
  - Condicional por área (ZEIS-1 a 5, ex.: `"2 (area_lote < 1.000); 2,5 (demais casos)"`): resolve pelas
    `options[].condition` com a área do terreno do ITBI.
  - Sem número (ZEP, ZOE: `"fora do quadro..."`): CA nulo; o terreno fica e entra no relatório de falhas.
- **Incidências:** mesmo `$geoIntersects` nas camadas `macroareas` e `subsetores` (operação urbana),
  com os atributos da camada. Cenários OUC/HIS (motor) ficam fora.
- Uma consulta por terreno no lote de treino; resultado salvo no parquet (não repete).
- Config: `MONGODB_URI` (credencial só no `.env`) e `MONGODB_DB` (padrão `zoning`). Testes com mock do banco.

**Verificado no banco (27/11/2026):** as 37 zonas-base de SP têm `ca_basico`/`ca_maximo`: 30 com número
simples, 5 condicionais (ZEIS) e 2 sem número (ZEP, ZOE). Nos 10 pontos de validação do zoneamento, a regra da
zona acerta 8 (os 2 erros são pontos geocodificados na rua/divisa, caso que o ponto do lote reduz).

## 5. Regras de dados (resumo)


## 8. Demanda: POIs próximos por endereço ou (lat, lon) (rascunho)

**Escopo:** a partir de endereço (Geocoding) ou coordenada, buscar POIs por pilar num círculo (Places API New, Nearby Search), calcular distância reta e de carro (Routes API) e gravar numa base SQLite (localização + POIs). Acesso por CLI. Não inclui o Score 15-Min.

**Decisões tomadas:**

- Todo deslocamento é **de carro** (`DRIVE`, `TRAFFIC_UNAWARE`). A base guarda `drive_m` e `drive_s`. Isso contradiz a arquitetura atual (a pé): o Score 15-Min precisa ser revisado depois.
- Busca: círculo com `--diametro` (padrão 10000 m); depois da rota, descarta POIs com tempo acima de `--tempo-max` (padrão 15 min).
- Rota só para os k=6 POIs mais próximos em linha reta, por pilar.
- Reconsulta da mesma coordenada e diâmetro faz upsert (sem duplicar).
- Geocoding: primeiro resultado; sem resultado ou fora de SP, erro explícito.
- Pilar sem POI no raio: sem linha na base; a CLI informa.
- Base separada do cache: `data/processed/locations.db`. Cache sem expiração, com ressalva dos termos da Google registrada em `docs/decisoes.md`.

**Critérios de aceite:** `make check` verde; a CLI grava a localização e os POIs; rodar duas vezes a mesma busca não faz nova chamada à API nem duplica linhas.

**A validar com o desenvolvedor:** (a) confirmar o modo de carro e o padrão de 15 min; (b) confirmar que o Score 15-Min a pé fica pendente de revisão.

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
| 8 | Zoneamento e ponto do terreno | zona, `ca_basico`, `ca_maximo` e incidências lidos direto do MongoDB `zoning` do `poc-h3-zones-from-maps` (seção 4), sem API; ponto pelo lote fiscal do GeoSampa ([ADR 001](docs/adr/001-ponto-pelo-lote-fiscal.md)) |
| 9 | Python 3.13 / `src.*` sem pacote | fechada (já no `pyproject.toml`) |
| 10 | Baseline pelo valor venal | `Valor Venal de Referência` / área do terreno, além da mediana por setor; também feature candidata do modelo |
| 11 | Organização dos dados | `data/raw|processed|cache`, download nos coletores via `make data`, catálogo em [docs/fontes.md](docs/fontes.md) |
| 12 | ~~**Place types**~~ **Fechada (27/11/2026):** `grocery_or_supermarket` não existe na Table A → `grocery_store`; `cultural_center` e `transit_station` são válidos. Ver seção 8 | — | — |

## 8. Riscos

| Risco | Mitigação |
| --- | --- |
| Poucos terrenos no ITBI | Fase 0 conta antes de tudo; fallback `área construída / terreno < 0.15` |
| SQL sem lote no WFS, ou lote desmembrado/unificado depois da transação | Fase 0 mede a taxa de match em ~20 SQLs; SQL sem match sai do dataset |
| Cabeçalhos inconsistentes entre abas e anos do ITBI | Ler por nome de coluna; Fase 0 confere 2019–2023 |
| `lat/lon` absorvem o efeito da vizinhança | É exatamente o que a ablação mede |
| Termos da Google (armazenamento, mapa não-Google) | Braço Google só na análise; mapa do notebook com POIs OSM |
| Valor declarado abaixo do mercado | Limitação registrada |
