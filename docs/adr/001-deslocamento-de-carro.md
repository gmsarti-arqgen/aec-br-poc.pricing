# 001. Tempo e distância de deslocamento de carro

- Status: aceita
- Data: 27/11/2026

Formato [MADR](https://adr.github.io/madr/), enxuto. Ver [modelo](000-modelo.md) e [decisoes.md](../decisoes.md).

## Contexto e problema

A arquitetura previa tempo a pé (`WALKING`) para o Score 15-Minutos. O desenvolvedor pediu que todas as distâncias de tempo sejam de carro. Qual modo de deslocamento a PoC usa para os POIs?

## Fatores de decisão

- Pedido explícito do desenvolvedor
- Custo e cache: cada modo é uma chamada separada à Routes API
- Estabilidade do tempo: `TRAFFIC_AWARE` muda por horário e invalidaria o cache

## Opções consideradas

### Opção A: a pé (`WALKING`)

- Bom, porque é o modo do Índice de Cidade em 15 Minutos original
- Ruim, porque contraria o pedido do desenvolvedor

### Opção B: de carro, sem trânsito (`DRIVE`, `TRAFFIC_UNAWARE`)

- Bom, porque atende o pedido e mantém o cache válido
- Ruim, porque o tempo não reflete o congestionamento real

### Opção C: de carro, com trânsito (`DRIVE`, `TRAFFIC_AWARE`)

- Bom, porque reflete o trânsito
- Ruim, porque muda por horário, invalida o cache e custa mais

## Decisão

Escolhida: **Opção B**, porque atende o pedido e mantém o cache estável.

### Consequências

- Boa: uma chamada de `computeRouteMatrix` por localização, com cache.
- Ruim: a fórmula de pontuação (`P(t)`) e a tabela de pilares em `docs/arquitetura.md` foram escritas para a pé. Revisar os limites de tempo antes de usar o score.
- Ruim: o filtro `--tempo-max` (15 min) é de carro e não é um isócrono; o círculo só limita a busca.
