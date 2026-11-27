# commit-rules.md — GIT GUIDELINES

Regras de versionamento do projeto. Seguir este guia garante histórico limpo e PRs revisáveis.

## Verificação de branch antes de implementar

Verifique a branch atual com `git branch --show-current`. Se estiver em `main`, **não comece** — crie uma nova branch:

- Nova funcionalidade → `feat/<nome>`
- Correção de bug → `fix/<nome>`
- Tarefa técnica/infra → `chore/<nome>`
- Refactor → `refactor/<nome>`
- Documentação → `docs/<nome>`

Em paralelo com outros agentes, trabalhe num worktree (ver [Agentes em paralelo](#agentes-em-paralelo)).

## Lint e Testes antes do Commit

> **⚠ Não commite sem rodar lint e testes.** Código quebrado polui o histórico e trava o CI.

Rode `make check` (lint + typecheck + testes) e só commite com tudo verde.

## Quando fazer um Commit

Após concluir a implementação e rodar lint e testes, sugira commitar. Nunca execute sem autorização.

> **⚠ NUNCA execute `git commit` sem ser solicitado.**

**Exceções:** em tasks longas e complexas (ver [AGENTS.md](AGENTS.md)) e no seu worktree em [agentes em paralelo](#agentes-em-paralelo), commits são permitidos sem perguntar, sempre com `make check` verde. Push e PR continuam exigindo autorização.

## Quando fazer Push e PR

Após tudo concluído, pode sugerir o push. Nunca execute sem autorização explícita.

> **⚠ NUNCA execute `git push` nem abra PR sem ser solicitado e autorizado.**

## Commits — Conventional Commits

Padrão: `<tipo>(<escopo opcional>): <descrição curta>`

**Tipos:**

| Tipo       | Quando usar                                   |
| ---------- | --------------------------------------------- |
| `feat`     | nova funcionalidade visível ao usuário        |
| `fix`      | correção de bug                               |
| `refactor` | mudança de código sem alterar comportamento   |
| `chore`    | tarefas de manutenção (deps, config, scripts) |
| `docs`     | apenas documentação                           |
| `test`     | adição ou correção de testes                  |
| `perf`     | melhoria de performance                       |
| `ci`       | mudanças em pipelines de CI/CD                |

**Regras:**

- Inglês, imperativo, sem ponto final: `add`, `fix`, `remove` — não `added`, `fixes`
- Máximo 72 caracteres na primeira linha
- Escopo identifica o módulo: `feat(scoring):`, `fix(itbi):` ou apenas `feat:`
- Breaking changes: `feat(api)!:` com detalhes no corpo do commit

**Exemplos:**

```
feat(scoring): add walking time decay
fix(itbi): drop rows with zero terrain area
refactor(ml): extract feature builder
chore: add xgboost
```

Breaking change com corpo:

```
feat(api)!: rename valuate payload fields

BREAKING CHANGE: callers must send area_terreno_m2 instead of area
```

## Branches

Trunk simples (projeto de um dev só, sem `develop`):

```
main        ← sempre estável
└── feat/<descricao>
└── fix/<descricao>
└── chore/<descricao>
└── refactor/<descricao>
└── docs/<descricao>
```

Nomenclatura: `kebab-case`, curta, com o número da issue quando houver — `feat/9-walkability`, `chore/14-ci`.

**Ciclo:**

1. Crie a branch a partir de `main`
2. Commits atômicos — um assunto por commit, sempre após lint e testes verdes
3. Abra PR para `main` ao concluir

## Agentes em paralelo

Issues sem "Bloqueada por" pendente entre si podem rodar ao mesmo tempo, uma por agente (ver o DAG em [docs/estrategia.md](docs/estrategia.md)). Quem orquestra (você ou um agente principal) distribui as issues; cada agente só trabalha na que recebeu.

**Uma issue = um agente = um worktree = uma branch = um PR.**

1. **Worktree:** cada agente trabalha num [git worktree](https://git-scm.com/docs/git-worktree) próprio em `.claude/worktrees/` (ignorado pelo git), criado a partir da `main` do GitHub:
   - Claude Code: `claude -w <N>-<nome>` numa sessão nova, ou `isolation: worktree` num subagente
   - outro agente: `git fetch origin && git worktree add .claude/worktrees/<N>-<nome> -b <tipo>/<N>-<nome> origin/main`
2. **Setup:** dentro do worktree, rode `make sync` (cada worktree tem seu `.venv`). O `.env` não vem junto; copie se a task precisar.
3. **Branch:** o Claude Code cria a branch `worktree-<nome>`; antes do primeiro commit, crie a do padrão com `git switch -c <tipo>/<N>-<nome>`. A `worktree-<nome>` fica sem commits e some quando o worktree for removido.
4. **Escopo:** mexa só nos arquivos da sua issue; nunca em outro worktree, outra branch ou na `main`. Em arquivo compartilhado (`pyproject.toml`, `uv.lock`, `docs/decisoes.md`, `src/schemas.py`, `src/config.py`), faça a mudança mínima, sem reordenar nem reformatar.
5. **Commits:** livres no seu worktree, sempre com `make check` verde. Push e PR pedem autorização.
6. **Antes do PR:** `git fetch origin && git rebase origin/main` e `make check` de novo. Em conflito:
   - `uv.lock`: não edite à mão; resolva o `pyproject.toml`, rode `git checkout origin/main -- uv.lock` e depois `uv lock`
   - `docs/decisoes.md`: mantenha as duas entradas, em ordem de data
   - `docs/adr/`: se a `main` já tem um ADR com o seu número, renumere o seu para o próximo livre e corrija o link no `decisoes.md`
7. **Ordem de merge:** o bloqueador primeiro. Depois de cada merge, os outros PRs abertos repetem o passo 6.
8. **Limpeza:** depois do merge, `git worktree remove .claude/worktrees/<N>-<nome>` e `git branch -D <tipo>/<N>-<nome>` (com squash, o `-d` não reconhece a branch como mergeada). Ao sair de uma sessão `claude -w`, o Claude Code oferece remover o worktree.

## Regras técnicas de Push

- **Nunca force-push em `main`**
- Force-push em branches pessoais é permitido após rebase — use `--force-with-lease`
- Prefira rebase a merge para manter histórico linear: `git fetch origin && git rebase origin/main`
- Faça push só ao concluir — evita rebase em branch que já está na origin

## Pull Requests

### Tamanho
Um PR por issue que altera o repo. Se passar de ~400 linhas, quebre a issue.

### Revisão
Você mesmo revisa (projeto do time); leia o diff inteiro antes do merge.

### Merge
Squash, feito só por você. Antes do push, atualize a branch com `production` (se existir; senão `main`) e resolva conflitos junto com o desenvolvedor. O título do PR vira o commit na `main`, então segue as regras de Conventional Commits acima.

### CI
`make check` verde.

### Descrição
Objetiva e essencial: o que foi feito, por que, como testar e `Closes #N`. Nunca cite o Claude como autor ou co-autor (no commit ou no PR).

## O que NÃO Fazer

- **Não execute `git commit` ou `git push` sem autorização explícita** — nem mesmo em sessões onde já houve autorização anterior (exceções: commits de tasks longas e no seu worktree, ver acima)
- **Não commite diretamente em `main`** — sempre via PR
- **Não toque em worktree ou branch de outro agente** — cada agente só mexe na sua
- **Não misture assuntos no mesmo commit** — um commit, uma responsabilidade
- **Não use mensagens vagas** — `fix bug`, `update`, `WIP` não são aceitáveis
- **Não force-push em branches compartilhadas** — prefira `--force-with-lease` em branches pessoais
