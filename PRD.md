# PRD: PoC de viabilidade de terrenos para incorporação (SP)

> **v3 — 27/11/2026, validada pelo desenvolvedor.** O objetivo passa de "valorar o m² do
> terreno" para "quão interessante é o terreno para compra por uma incorporadora", pelo **método
> involutivo** ([ADR 003](docs/adr/003-viabilidade-involutiva.md)). Itens marcados **(Fase 0)** são
> verificados nos dados reais antes do resto. A v2 (modelo de m² de terreno) continua valendo como
> referência secundária: seções 3 e 5.

## 1. Problema

Uma incorporadora decide comprar um terreno pelo quanto ele **suporta pagar**: o que o prédio vende (VGV)
menos obra, outorga, despesas e margem. Hoje isso é feito à mão, terreno a terreno, com premissas de VGV
pouco embasadas. Queremos, para um terreno e um preço pedido, estimar o valor máximo pagável **por tier de
produto** e a folga em relação ao preço. Usuário: o próprio desenvolvedor, ao lado do projeto de zoneamento
(`aec-br-poc-zona-sorocaba`).

## 2. Hipótese e critério de aprovação

**Entrega principal (sem hipótese):** tabela de viabilidade por tier (seção 2.1), com o R$/m² de venda
estimado pelo **N1** (mediana de vendas vizinhas de apartamento novo do mesmo tier).

**Hipótese:** os pontos de interesse (score 15-Min, OSM e Google) reduzem o erro da estimativa do R$/m² de
**apartamento novo**, além de localização, tier, zoneamento e data.

**Aprovada se** o MAPE em validação cruzada **espacial** (`GroupKFold` por setor fiscal do SQL) do **N2**
(XGBoost) com POIs for menor que o N2 sem POIs e que o N1 (ablação).

### 2.1 Viabilidade involutiva

Dados de venda: ITBI de **apartamento novo** (`acc` até 2 anos antes da venda), compra e venda, 100%
transmitido. Verificado em 27/11/2026: 132 mil vendas desde 2019, 23,6 mil desde 2024 em 1.548 quadras.

| Tier | Regra no ITBI | CUB-SP |
| --- | --- | --- |
| Econômico | `tipo_fin` Minha Casa Minha Vida | **(Fase 0)** |
| Médio | `padrao_cod` 21–22, fora do MCMV | **(Fase 0)** |
| Médio-alto | `padrao_cod` 23 | **(Fase 0)** |
| Alto | `padrao_cod` 24–25 | **(Fase 0)** |

Letra de cada `padrao_cod` na `Tabela de PADRÕES` do ITBI: **(Fase 0)**. Tier com menos de N vendas no raio
sai como "mercado não comprovado" (N e raio na decisão 17).

Por tier:

- `área_computável = área_terreno × CA_máx` (zoneamento, seção 4)
- `VGV = área_computável × EFICIÊNCIA × R$/m²_ITBI × FATOR_PRIVATIVA`
- `custo_obra = área_computável × FATOR_ÁREA_TOTAL × CUB_tier × (1 + INDIRETOS)`
- `outorga` = contrapartida da Lei 16.050/2014 sobre `(CA_máx − CA_básico) × área_terreno` (fórmula e
  valores: **(Fase 0)**)
- `valor_máx_terreno = VGV − custo_obra − outorga − VGV × (COMERCIALIZAÇÃO + IMPOSTOS + MARGEM)`
- `folga = valor_máx_terreno − preço_pedido`; melhor tier = maior folga

As premissas ficam num único dicionário editável. O `FATOR_PRIVATIVA` existe porque a área construída do
IPTU de um apartamento inclui áreas comuns (o R$/m² do ITBI sai abaixo do R$/m² privativo): calibrar com
lançamentos conhecidos.

## 3. Entregáveis (em ordem de prioridade)

1. **Viabilidade** `src/ml/involutivo.py` (fórmula e premissas) + `src/ml/vgv.py` (tiers e N1) e seção
   "Viabilidade" no `notebooks/relatorio_endereco.ipynb`: tabela por tier com R$/m², VGV, valor máximo,
   folga e confiança.
2. **Modelo de VGV (N2)** `XGBRegressor` sobre `log(R$/m²)` de apartamento novo, com ablação dos POIs.
3. **Dataset** de terrenos (abaixo), agora referência secundária: prêmio ou desconto do preço pedido
   sobre o m² estimado de terreno.

Entregáveis da v2 (modelo de m² de terreno), mantidos como referência secundária:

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

### 4.1 Mapa interativo do CA

Primeira tela: o usuário clica no mapa e vê o CA do ponto. Base para depois mostrar o preço no mesmo clique.

- **Front:** `front/` (`index.html`, `styles.css`, `app.js`), página única com **Google Maps** (Maps JavaScript API, chave
  `GOOGLE_MAPS_API_KEY`, restrita por referrer), servida pela própria API em `/`. Sem build.
- **Clique → lote:** o ponto clicado busca o lote fiscal no WFS do GeoSampa (`lote_cidadao`); o mapa desenha
  o contorno e mostra SQL e área. Só lotes FISCAIS (os MUNICIPAIS são canteiros e praças). Clique fora de lote
  usa o lote fiscal mais próximo a até 30 m, com aviso; sem lote no raio, usa o próprio clique e avisa. O CA
  usa um ponto interno do lote e a área real (ZEIS).
- **Visões:** mapa, satélite e Street View; no Street View, cada posição na rua consulta o lote mais próximo.
- **Interação:** busca com debounce (350 ms, mínimo de 3 letras), token de sessão do Places e descarte de
  respostas antigas; consulta do CA cancela a anterior (`AbortController`), usa cache por ponto e não refaz a
  consulta em clique dentro do lote já exibido; estados de vazio, carregando (skeleton) e erro com nova tentativa;
  painel lateral no desktop e folha inferior no celular.
- **API:** `POST /api/v1/consulta` `{lat, lon}` → `{coordenadas, lote, zoneamento, avisos}`. O preço entra
  depois como mais um bloco da mesma resposta (`/api/v1/valuate` reaproveita a consulta).
- **Busca por endereço:** autocomplete do Google (Places API New), restrito ao município; leva o mapa ao
  endereço e já consulta o lote do ponto (contorno + CA); o clique continua valendo para trocar de lote.
- **Fora desta etapa:** preço, deploy.

### 4.2 Protótipo da plataforma de avaliação (dados reais)

Protótipo navegável em `prototipo/`, servido pela API em `/prototipo/` (sem build). Usa os dados reais do
projeto; a estimativa é indicativa (comparáveis, sem modelo).

- **Tela única:** busca no cabeçalho (autocomplete do Google com debounce, ou endereços de demonstração no
  estado inicial); carregamento, erro e resultado no próprio painel, sem landing page. Mapa e painel lado a
  lado com divisor arrastável (largura salva); seções do painel: valor → transações (tabela) → zoneamento →
  infraestrutura (todas as categorias visíveis juntas). Temas claro e escuro (paleta grafite + azul escuro),
  alternados no cabeçalho e salvos no navegador.
- **API:** `POST /api/v1/analise` `{endereco?, coordenadas?}`. Com coordenadas, o endereço é só rótulo; só com
  texto, geocodifica pelo Google e recusa resultado sem número (cidade/bairro).
- **Fontes:** lote do GeoSampa (SQL, área, contorno); zoneamento do MongoDB (zona, CA, TO = teto da fórmula,
  gabarito; usos não estruturados na base); ITBI 2023–2026 em `data/processed/itbi_terrenos.parquet`
  (`make itbi`, fora do git), posicionado pelo `lotes.parquet`; entorno pelo Google Places (raio de 1 km,
  6 pilares de `scoring/walkability.py`, até 20 por pilar, com cache). No mapa, os dois raios aparecem:
  o das transações (variável) e o da infraestrutura (1 km fixo, entorno imediato).
- **Comparáveis (`src/ml/comparaveis.py`):** terreno no IPTU, venda do terreno inteiro (100% transmitido;
  frações de loteamento só contadas), últimos 12 meses a partir da venda mais recente; descarta não compra e
  venda, lote não ativo, SQL com mais de 3 vendas (loteamento) e valor atípico (IQR do log R$/m²). Raio de
  1 km, ampliado para 2 e 3 km até ter 10 comparáveis.
- **Estimativa:** mediana do R$/m²; faixa P25–P75; total = R$/m² × área do lote; confiança pela quantidade e
  pela dispersão. CA e entorno só contextualizam.
- **Limitações:** valor declarado no ITBI; uso do IPTU pode estar desatualizado; ~40% das vendas de terreno
  casam com um lote do GeoSampa; sem filtro de área (poucos comparáveis); dispersão alta em bairros centrais.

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

- Frontend além do mapa do CA (4.1) e do protótipo de avaliação (4.2); autenticação, billing, multi-tenancy.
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
| 13 | Objetivo | viabilidade para incorporadora pelo método involutivo ([ADR 003](docs/adr/003-viabilidade-involutiva.md)); o modelo de m² de terreno vira referência secundária |
| 14 | Tiers | de produto (econômico, médio, médio-alto, alto) e de método (N1 mediana de vizinhos, N2 XGBoost com POIs) |
| 15 | Premissas | CUB-SP (Sinduscon) por tier + valores padrão editáveis de eficiência, indiretos, despesas e margem |
| 16 | Área vendável | terreno × CA máximo × fator de eficiência |
| 17 | Valores padrão das premissas e do N1 | eficiência 0,85; área total/computável 1,70; indiretos 15% da obra; comercialização 6%, impostos 4% e margem 15% do VGV; `FATOR_PRIVATIVA` 1,00 até calibrar. N1: raio 1,5 km, 24 meses, mínimo de 10 vendas |
| 18 | Mapa do CA | página única em `front/` com Google Maps, servida pela FastAPI; clique encaixado no lote do GeoSampa; busca por endereço com autocomplete do Google (seção 4.1) |

## 8. Riscos

| Risco | Mitigação |
| --- | --- |
| Poucos terrenos no ITBI | Fase 0 conta antes de tudo; fallback `área construída / terreno < 0.15` |
| SQL sem lote no WFS, ou lote desmembrado/unificado depois da transação | Fase 0 mede a taxa de match em ~20 SQLs; SQL sem match sai do dataset |
| Cabeçalhos inconsistentes entre abas e anos do ITBI | Ler por nome de coluna; Fase 0 confere 2019–2023 |
| `lat/lon` absorvem o efeito da vizinhança | É exatamente o que a ablação mede |
| Termos da Google (armazenamento, mapa não-Google) | Braço Google só na análise; mapa do notebook com POIs OSM |
| Valor declarado abaixo do mercado | Limitação registrada |
| Área do IPTU ≠ área privativa (VGV distorcido) | `FATOR_PRIVATIVA` calibrado com lançamentos conhecidos |
| Premissas de custo e margem erradas mudam a folga inteira | Premissas visíveis na tabela; sanidade: terreno entre ~10% e 20% do VGV |
| Pouca venda de um tier perto do terreno | Tier marcado "mercado não comprovado" |
