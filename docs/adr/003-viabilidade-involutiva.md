# 003. Viabilidade para incorporadora pelo método involutivo

- Status: aceita
- Data: 27/11/2026

## Contexto e problema

A PoC nasceu para estimar o m² de terreno e testar se a walkability melhora essa estimativa. O objetivo real
é outro: saber quão interessante é um terreno para **compra por uma incorporadora**. Um m² "justo" de
terreno não responde isso: um terreno caro pode ser ótimo se o CA e o preço de venda da região forem altos.
Como medir o interesse de compra?

## Fatores de decisão

- Responder com a métrica que a incorporadora usa (quanto o terreno suporta pagar)
- Funcionar com os dados que já temos (ITBI, lotes, zoneamento), sem depender dos POIs da Google
- Premissas visíveis e editáveis

## Opções consideradas

### Opção A — Modelo de m² de terreno (PRD v2)

- Bom, porque já está planejado e mede o prêmio ou desconto do preço pedido.
- Ruim, porque ignora o potencial construtivo e o preço de venda do produto.

### Opção B — Método involutivo com VGV estimado pelo ITBI de apartamentos novos

- Bom, porque é a conta da incorporadora; o ITBI tem 132 mil vendas de apartamento novo com padrão do
  IPTU e tipo de financiamento (MCMV), o que permite separar tiers de produto.
- Ruim, porque depende de premissas (CUB, eficiência, margem) e de converter a área do IPTU em área privativa.

### Opção C — Score de atratividade aprendido de decisões passadas

- Bom, porque aprende os pesos reais da empresa.
- Ruim, porque não há histórico de terrenos avaliados com decisão.

## Decisão

Escolhida: **Opção B**, porque responde a pergunta certa com dados que já temos. O VGV sai por tier de
produto (econômico, médio, médio-alto, alto) e por tier de método (N1 mediana de vizinhos; N2 XGBoost com
POIs). Detalhes em [PRD, seção 2.1](../../PRD.md#21-viabilidade-involutiva).

### Consequências

- Boa: a entrega principal (N1 + fórmula) não depende da Google nem de ML; os POIs passam a ser testados
  onde mais pesam, no preço do apartamento.
- Ruim: a folga é sensível às premissas; o modelo de m² de terreno vira referência secundária.
