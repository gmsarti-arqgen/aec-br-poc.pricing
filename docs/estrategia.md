# Estratégia de execução

> Base: [PRD.md](../PRD.md) e [arquitetura](arquitetura.md). Este arquivo guarda a **ordem** e o que roda em paralelo; ao criar o repositório no GitHub, tasks viram issues (template em `.github/ISSUE_TEMPLATE/tarefa.md`) e o status passa a viver lá.

## DAG

```text
[Etapa 1: 1.1 e 1.2]  SEQUENCIAL, 1 agente: estrutura, config.py, schemas.py
        ├──────────────────────┬──────────────────────┐
        ▼                      ▼                      ▼
 [Frente A: Scoring]   [Frente B: Dados SP]   [Frente C: API/Notebook]
  2.1 → 2.2 → 2.3       3.1 → 3.2             5.1 → 5.2, 5.3
        └───────────┬──────────┘                      │
                    ▼                                  │
        [4.1 dataset_builder] → [4.2 train] → [4.3 predict]
                                                 └──────┬──────┘
                                                        ▼
                                          [5.4 Integração e aceite]
```

Regra de isolamento: na Etapa 2 ninguém altera `src/schemas.py` nem `src/config.py`.

## Tasks

**Etapa 1 — Fundação (bloqueante)**
- [ ] 1.1 Estrutura de diretórios e `pyproject.toml` (já preparados na documentação inicial; validar `make sync`)
- [ ] 1.2 `src/config.py`, `src/schemas.py` e `.env.example`

**Etapa 2 — Frentes paralelas (3 agentes)**
- Frente A (`src/scoring/`)
  - [ ] 2.1 `gmaps_client.py` com cache SQLite, `nearby_search`, `walking_matrix`, `geocode_address`
  - [ ] 2.2 `walkability.py`: decaimento, pesos e penalidade de ruído
  - [ ] 2.3 `tests/test_walkability.py` com mock do `gmaps_client`
- Frente B (`src/collectors/`)
  - [ ] 3.1 `itbi_sp.py`: baixar, consolidar abas, limpar, salvar `itbi_clean.parquet`
  - [ ] 3.2 `geosampa.py`: `(lat, lon)`, `zona_uso`, `ca_maximo`, com limite configurável
- Frente C (`src/api/`, `notebooks/`)
  - [ ] 5.1 `main.py`: `GET /health`, `POST /api/v1/walkability`, `POST /api/v1/valuate` (mock de `predict` até a Etapa 3)
  - [ ] 5.2 `tests/test_api.py` com `TestClient`
  - [ ] 5.3 Estrutura do `poc_validation.ipynb` (EDA, correlação, feature importance, mapa)

**Etapa 3 — ML (sequencial; após A e B)**
- [ ] 4.1 `dataset_builder.py` → `training_dataset.parquet`
- [ ] 4.2 `train.py` → `avm_sp_v1.joblib` e `metrics.json`
- [ ] 4.3 `predict.py`: estimativa + intervalo de confiança

**Etapa 4 — Integração**
- [ ] 5.4 Conectar `predict.py` real ao `/valuate`, rodar `make check` e executar todo o notebook

## Riscos

- Custo/quota da Google Maps: cache antes de qualquer lote; testes sempre com mock.
- Dependência de dados externos (ITBI/GeoSampa): validar formato real na task 3.1 antes de seguir.
