# PRD: PoC de valoração automatizada de terrenos (SP)

> **RASCUNHO — a validar com o desenvolvedor antes de qualquer código.** Base: especificação inicial
> (`especifica_o_e_plano_de_execu_o.md`). Itens em "Decisões em aberto" precisam de resposta.

## 1. Problema

Estimar o valor do m² de terrenos urbanos em São Paulo depende de comparáveis e de avaliação manual. Falta
um jeito automatizado de incorporar a **qualidade da vizinhança** (acesso a transporte, comércio, saúde,
educação, lazer e serviços a pé) ao preço.

## 2. Objetivo da PoC

Provar que o **Índice de Cidade em 15 Minutos** (Google Maps) somado a dados públicos de **ITBI** e
**zoneamento (GeoSampa)** explica o valor do m² e permite estimá-lo com erro aceitável.

## 3. Entregáveis

1. **Coletor** de planilhas ITBI (Prefeitura de SP) e zoneamento/SQL (GeoSampa), com limpeza.
2. **Motor de Score 15-Minutos:** `(lat, lon)` → score 0–100 + sub-scores por pilar.
3. **Modelo AVM:** `XGBRegressor` sobre `log(valor_m2_terreno)`.
4. **API REST (FastAPI):** `/health`, `/api/v1/walkability`, `/api/v1/valuate`.
5. **Notebook** `notebooks/poc_validation.ipynb`: mapas (`folium`), R², MAPE, RMSE, feature importance e correlação score × valor/m².

Detalhes técnicos em [docs/arquitetura.md](docs/arquitetura.md); ordem de execução em [docs/estrategia.md](docs/estrategia.md).

## 4. Critérios de aceite

- `make check` verde.
- `POST /api/v1/valuate` responde com preço/m², valor total, intervalo de confiança e versão do modelo.
- Notebook executa de ponta a ponta com métricas e mapas.
- Nenhuma chamada repetida à Google Maps API para a mesma coordenada/POI (cache).
- **Meta de erro (MAPE/R²): a definir (decisão 3).**

## 5. Fora de escopo

- Frontend (React/Next.js).
- Autenticação, billing, multi-tenancy.
- Imóveis construídos (apartamentos/casas); só **terrenos**.

## 6. Decisões em aberto (preciso da sua resposta)

| # | Questão | Por que importa | Sugestão |
|---|---|---|---|
| 1 | **Recorte de distritos** da PoC (spec sugere Pinheiros, Vila Mariana, Butantã, Moema, Lapa) e **limite de terrenos** a enriquecer (ex.: 500) | Define custo da Google Maps e tamanho da amostra | 5 distritos, 500 terrenos |
| 2 | **Índice de correção monetária**: IPCA ou FipeZAP? | A spec cita os dois; um só evita ambiguidade | IPCA (série pública, fácil de baixar) |
| 3 | **Meta de erro** aceitável (MAPE / R²) | Sem meta não há "PoC aprovada" | a definir por você |
| 4 | **Intervalo de confiança**: XGBoost não o entrega nativamente. Regressão por quantis, ou resíduos da CV? | Muda `predict.py` e o treino | quantis (0,1 / 0,9) |
| 5 | ~~**Place types**~~ **Fechada (27/11/2026):** `grocery_or_supermarket` não existe na Table A → `grocery_store`; `cultural_center` e `transit_station` são válidos. Ver seção 8 | — | — |
| 6 | **Custo/quota da Google Maps** (Nearby + Routes por pilar × terreno) e teto de gasto | 500 terrenos × 6 pilares já gera milhares de chamadas | definir teto e aprovar |
| 7 | **Versão do Python**: spec diz 3.11+; o setup usa `.python-version` 3.13 | Compatibilidade de GeoPandas/XGBoost | manter 3.13, `requires-python >= 3.11` |
| 8 | **Estrutura `src/`**: a spec usa `src/config.py` (imports `src.*`), sem pacote instalável | Afeta imports e build | manter como na spec (`uv` com `package = false`) |
| 9 | **Valor declarado no ITBI** pode estar abaixo do mercado | Viés sistemático no alvo | registrar como limitação; sem correção na PoC |

## 8. Demanda: POIs próximos por endereço ou (lat, lon) (rascunho)

**Escopo:** a partir de endereço (Geocoding) ou coordenada, buscar POIs por pilar num círculo (Places API New, Nearby Search), calcular distância reta e de carro (Routes API) e gravar numa base SQLite (localização + POIs). Acesso por CLI. Não inclui o Score 15-Min.

**Decisões tomadas:**

- Todo deslocamento é **de carro** (`DRIVE`, `TRAFFIC_UNAWARE`). A base guarda `drive_m` e `drive_s`. Isso contradiz a arquitetura atual (a pé): o Score 15-Min precisa ser revisado depois.
- Busca: círculo com `--diametro` (padrão 10000 m); depois da rota, descarta POIs com tempo acima de `--tempo-max` (padrão 15 min).
- Rota só para os k=3 POIs mais próximos em linha reta, por pilar.
- Reconsulta da mesma coordenada e diâmetro faz upsert (sem duplicar).
- Geocoding: primeiro resultado; sem resultado ou fora de SP, erro explícito.
- Pilar sem POI no raio: sem linha na base; a CLI informa.
- Base separada do cache: `data/processed/locations.db`. Cache sem expiração, com ressalva dos termos da Google registrada em `docs/decisoes.md`.

**Critérios de aceite:** `make check` verde; a CLI grava a localização e os POIs; rodar duas vezes a mesma busca não faz nova chamada à API nem duplica linhas.

**A validar com o desenvolvedor:** (a) confirmar o modo de carro e o padrão de 15 min; (b) confirmar que o Score 15-Min a pé fica pendente de revisão.

## 7. Riscos

| Risco | Mitigação |
|---|---|
| Amostra de terrenos pequena por distrito | Fallback controlado (`área construída / terreno < 0.15`) quando < 200 registros |
| Formato das planilhas ITBI muda entre anos | Parser por nome de coluna; teste com amostra real |
| Custo da Google Maps estourar | Cache SQLite + lote configurável |
| Cobertura do GeoSampa/geocodificação | Limite configurável e relatório de falhas |
