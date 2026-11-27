# Decisões

Log curto, mais recente no fim. Formato: **data · decisão** — porquê. Decisão de arquitetura (stack, contratos, dados, execução ou difícil de reverter) ganha um ADR em [adr/](adr/), no formato do [modelo](adr/000-modelo.md), e aqui fica só uma linha com o link.

- **27/11/2026 · Escopo e stack iniciais da PoC** — vindos da especificação inicial: Python, FastAPI, XGBoost, cache SQLite da Google Maps, ITBI + GeoSampa. Ver [PRD.md](../PRD.md) e [arquitetura.md](arquitetura.md). Pontos em aberto na seção 6 do PRD.
- **27/11/2026 · Deslocamento de carro, não a pé** — tempo e distância de POI são de carro (`DRIVE`, `TRAFFIC_UNAWARE`), por pedido do desenvolvedor. Ver [ADR 001](adr/001-deslocamento-de-carro.md).
- **27/11/2026 · Cache da Google sem expiração** — evita repetir chamadas, como exige o guardrail. Ressalva: os termos da Google limitam o armazenamento de dados de Places e Geocoding (exceto `place_id`); revisar antes de qualquer uso fora da PoC.
- **27/11/2026 · Tooling padrão do time** — `uv`, Ruff, Mypy strict, Pytest e `make check`, no padrão do projeto `xoxomidia`.

## Pendentes (bloqueiam o fechamento do PRD)

Detalhes e sugestões na seção 6 do [PRD.md](../PRD.md#6-decisões-em-aberto-preciso-da-sua-resposta).

- [ ] Recorte de distritos e limite de terrenos a enriquecer
- [ ] Índice de correção monetária (IPCA ou FipeZAP)
- [ ] Meta de erro aceitável (MAPE / R²)
- [ ] Método do intervalo de confiança (quantis ou resíduos da CV)
- [ ] Validar place types na Places API atual (`grocery_or_supermarket`, `cultural_center`, `transit_station`)
- [ ] Teto de custo da Google Maps
- [ ] Versão do Python e estrutura `src/` (confirmar o setup atual)
- [ ] Tratamento do viés do valor declarado no ITBI
