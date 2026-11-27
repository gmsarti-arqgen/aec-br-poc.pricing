# AGENTS.md / CLAUDE.md — GUIDELINES

Guia para agentes de IA neste projeto (`aec-br-poc.pricing`): PoC de **valoração automatizada de terrenos em São Paulo/SP**. Leia antes de criar ou modificar qualquer coisa.

## Antes de Começar

1. Verifique a branch atual. Evite trabalhar em `main`; crie uma branch seguindo [commit-rules.md](commit-rules.md).
2. **Nova demanda:** analise o contexto e co-crie com o desenvolvedor o [`PRD.md`](PRD.md) (validar, pedir a decisão dele) **antes de escrever código**.
3. **Commit e push exigem autorização explícita, sempre.** Nunca assuma que a autorização se repete. Nunca inclua o Claude como co-autor, nem em commits nem em PRs.
4. Após cada implementação, rode `make check` e pergunte sobre o commit.

**Agentes em paralelo** (um agente por task, no seu worktree): commits livres no worktree com `make check` verde; pergunte antes do push e do PR. Fluxo em [commit-rules.md](commit-rules.md#agentes-em-paralelo). O que roda em paralelo está no DAG de [docs/estrategia.md](docs/estrategia.md).

## Filosofia

**KISS.** A solução mais simples que resolve o problema. Sem abstração, configurabilidade ou generalização antecipada; sem overengineering. Siga o padrão do projeto.

- Prefira **funções a classes** (classe só com estado real; `dataclass`/`NamedTuple`/Pydantic para dados)
- Funções **100% tipadas** (`mypy --strict`)
- **Early return**; McCabe <= 10
- **Código mínimo. Nada especulativo.**
- **Comentário inline só para lógica complexa/não óbvia**, sem citar IDs de task, testes ou pessoas

**Toque só o que precisa.** Não refatore código adjacente nem faça melhorias oportunistas. Limpe só a sua bagunça.

**Seja honesto — nunca invente.** Se não sabe, diga e aponte o que verificar. Em dúvida, consulte a fonte (código, docs, testes). Dados de ITBI/GeoSampa e tipos da Google Places API devem ser verificados na fonte, não de memória.

**Não assuma — pergunte.** Bloqueio sem caminho claro: pare, descreva e mostre 1-2 opções.

**Tente antes de interromper.** Até 2-3 tentativas sem avisar se a correção cabe no escopo. Pare de imediato se precisar mexer fora do escopo, depender de config/serviço/permissão externa, tomar decisão de design com impacto amplo, ou se a tentativa quebrou algo que funcionava. Ao iniciar uma tarefa, pergunte se o usuário quer ser notificado a cada bloqueio ou prefere autonomia, e siga a resposta na sessão.

**Ao concluir — registre o resultado.** Resumo curto do que foi feito e dos desvios, na descrição do PR (objetiva e essencial).

## Como Manter Este Arquivo

Índice global: só o que vale para **todo** o código. Regras de um subpacote ficam no `AGENTS.md` da pasta (`src/<modulo>/`). Máximo de **200 linhas**; sem blocos de código longos.

## Arquivos Auxiliares

- [`commit-rules.md`](commit-rules.md) — commit, branch, push e PR
- [`README.md`](README.md) — visão geral e comandos básicos
- [`PRD.md`](PRD.md) — problema, metas, escopo e decisões em aberto (**rascunho: validar com o desenvolvedor**)
- [`docs/arquitetura.md`](docs/arquitetura.md) — estrutura, contratos Pydantic, fórmula do Score 15-Minutos, regras ITBI e guardrails
- [`docs/estrategia.md`](docs/estrategia.md) — plano de execução: DAG, tasks e o que pode rodar em paralelo
- [`docs/fontes.md`](docs/fontes.md) — catálogo das fontes de dados (ITBI, GeoSampa, OSM, Google) e armadilhas
- [`docs/decisoes.md`](docs/decisoes.md) — log de decisões; decisão de arquitetura também ganha ADR em [`docs/adr/`](docs/adr/) ([modelo](docs/adr/000-modelo.md))

## Arquitetura em Uma Linha

Aplicação Python (`uv`, sem build de pacote) com imports `src.*`: ITBI → lote GeoSampa (ponto) → zoneamento (MongoDB `zoning` do `poc-h3-zones-from-maps`, por ponto) → Score 15-Minutos (OSM e Google Places, cache SQLite) → XGBoost → API FastAPI.

## Guardrails Críticos

1. **Cache obrigatório da Google Maps API** em SQLite (`data/cache/gmaps_cache.db`), chave = hash da requisição, `timeout=30.0` e `PRAGMA journal_mode=WAL;`. Nunca repetir chamada para a mesma coordenada/POI.
2. **Tipagem estrita** e contratos Pydantic v2 em `src/schemas.py`.
3. **Terra nua:** treinar só com terrenos (regras em [arquitetura](docs/arquitetura.md#regras-de-limpeza-itbi)).
4. **Segurança:** `GOOGLE_MAPS_API_KEY` só via `.env` + `pydantic-settings`. Variáveis listadas sem valor no `.env.example`; `.env` fora do git.
5. **Modularidade:** respeite a estrutura de diretórios; sem scripts monolíticos.
6. **Isolamento entre frentes paralelas:** quem não é a Fundação não modifica `src/schemas.py` nem `src/config.py`.

## Como Rodar

Sempre via `uv run` ou `Makefile` (nunca `python`/`pytest`/`pip` globais):

- `make sync` — instala dependências
- `make api` — sobe a API (`uvicorn src.api.main:app --reload`)
- `make format` — ruff (fix + format)
- `make check` — lint + typecheck + testes com cobertura

## Convenções (PEP 8)

| Elemento | Convenção | Exemplo |
| :--- | :--- | :--- |
| Módulos e funções | `snake_case` | `walkability.py`, `decay_score()` |
| Classes / Pydantic | `PascalCase` | `ValuationRequest` |
| Constantes | `UPPER_SNAKE_CASE` | `SEARCH_RADIUS_M` |
| Testes | `test_<alvo>` | `tests/test_walkability.py` |

## Regras do Código Python

- **Sintaxe moderna:** `list[str]`, `X | None`; sem `Any` implícito (use `TypedDict`/`Protocol`/Pydantic)
- **Zero warnings** no pytest (`filterwarnings = ["error"]`); mantenha a cobertura de linhas e branches
- **Testes** com mock do `gmaps_client`: nunca chamar a Google Maps API real em teste
- **Segurança (`S`):** sem segredos no código; sem `eval`/`exec`/`pickle` de fonte não confiável (`joblib` só para artefatos próprios); sem `shell=True`; `timeout=` em toda chamada HTTP

## O que NÃO Fazer

- Não use `pip install`/`poetry` — só `uv add <pacote>` / `uv add --dev <pacote>`
- Não crie configs soltas (`.flake8`, `pytest.ini`, `mypy.ini`, `requirements.txt`) — tudo no `pyproject.toml`
- Não use `# noqa`/`# type: ignore` sem código exato e motivo curto
- Não use argumentos padrão mutáveis
- Não use `assert` em `src/` para regra de negócio — levante exceção explícita
- Não commite `.env` nem `models/*.joblib`; `data/raw` é versionado, `data/processed` e `data/cache` não
