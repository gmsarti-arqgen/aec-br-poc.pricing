# Decisões

Log curto, mais recente no fim. Formato: **data · decisão** — porquê. Decisão de arquitetura (stack, contratos, dados, execução ou difícil de reverter) ganha um ADR em [adr/](adr/), no formato do [modelo](adr/000-modelo.md), e aqui fica só uma linha com o link.

- **27/11/2026 · Escopo e stack iniciais da PoC** — vindos da especificação inicial: Python, FastAPI, XGBoost, cache SQLite da Google Maps, ITBI + GeoSampa. Ver [PRD.md](../PRD.md) e [arquitetura.md](arquitetura.md). Pontos em aberto na seção 6 do PRD.
- **27/11/2026 · Deslocamento de carro, não a pé** — tempo e distância de POI são de carro (`DRIVE`, `TRAFFIC_UNAWARE`), por pedido do desenvolvedor. Ver [ADR 001](adr/001-deslocamento-de-carro.md).
- **27/11/2026 · Cache da Google sem expiração** — evita repetir chamadas, como exige o guardrail. Ressalva: os termos da Google limitam o armazenamento de dados de Places e Geocoding (exceto `place_id`); revisar antes de qualquer uso fora da PoC.
- **27/11/2026 · Tooling padrão do time** — `uv`, Ruff, Mypy strict, Pytest e `make check`, no padrão do projeto `xoxomidia`.
- **27/11/2026 · PRD v2 após revisão crítica** — critério de aprovação por ablação em CV espacial; execução sequencial com Fase 0 (spike de dados); POIs de OSM e Google Places (New) comparados; sem Routes API (linha reta × 1,3); sem correção monetária (data como feature); intervalo pelos resíduos da CV. Ver [PRD.md](../PRD.md#7-decisões).
- **27/11/2026 · Zoneamento pelo `poc-h3-zones-from-maps`** — ele já cobre SP (Lei 18.081/2024) com zona, incidências e CA; evita reimplementar zoneamento aqui. Lido direto do MongoDB, sem a API: ver [ADR 002](adr/002-zoneamento-pelo-mongodb.md).
- **27/11/2026 · Ponto do terreno pelo lote fiscal do GeoSampa, sem Nominatim** — ver [ADR 001](adr/001-ponto-pelo-lote-fiscal.md).
- **27/11/2026 · Baseline pelo `Valor Venal de Referência`** — valor venal / área do terreno (m² de referência da Prefeitura), além da mediana por setor; também feature candidata do modelo.
- **27/11/2026 · Organização dos dados** — `data/raw|processed|cache`, download nos coletores via `make data`, catálogo em [fontes.md](fontes.md).
- **27/11/2026 · Viabilidade para incorporadora pelo método involutivo** — VGV por tier de produto e de método, a partir do ITBI de apartamentos novos; o m² de terreno vira referência secundária. Ver [ADR 003](adr/003-viabilidade-involutiva.md) e [PRD v3](../PRD.md).

## Pendentes

- [ ] Chave da Google Maps com Places API (New) e teto de gasto (sem chave, o braço Google fica fora)
