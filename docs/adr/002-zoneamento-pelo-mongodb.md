# 002. Zona e CA lidos do MongoDB do zoneamento, sem a API

- Status: aceita
- Data: 27/11/2026

## Contexto e problema

O CA é a principal variável de zoneamento para o preço do terreno. O `poc-h3-zones-from-maps` resolve SP
(Lei 18.081/2024) e expõe `POST /v1/consulta`, mas a API só sobe com o motor de parâmetros (repositório
privado, sem acesso nosso hoje) e o MongoDB onde ele publica zonas e parâmetros. Como obter zona e CA por ponto?

## Fatores de decisão

- Funcionar hoje, sem depender de deploy ou de acesso a outros repositórios
- CA básico e máximo da zona-base (cenários OUC/HIS fora desta etapa)
- Precisão em divisa de zona

## Opções consideradas

### Opção A — API do zoneamento (`POST /v1/consulta`)

- Bom, porque traz a regra de divisa do projeto e os cenários do motor (OUC, HIS, CA condicionado).
- Ruim, porque exige subir a API local com o motor privado e o MongoDB; sem deploy.

### Opção B — Ler o MongoDB `zoning` direto

- Bom, porque só depende da `MONGODB_URI`: `features` tem os polígonos (índice `2dsphere`) e `pu_zones` o
  `ca_basico`/`ca_maximo` de cada zona; macroárea e operação urbana vêm das camadas do mesmo banco.
- Ruim, porque a regra de divisa é reproduzida aqui de forma simples e os cenários do motor ficam de fora.

## Decisão

Escolhida: **Opção B**, porque funciona hoje com uma credencial só e cobre o CA da zona-base. Verificado no
banco: as 37 zonas-base de SP têm CA (30 números, 5 ZEIS condicionadas pela área do lote, ZEP e ZOE sem número).
Regras em [PRD, seção 4](../../PRD.md#4-integração-com-o-projeto-de-zoneamento).

### Consequências

- Boa: sem API, sem clone do motor; `collectors/zoneamento.py` é só leitura com `pymongo`.
- Ruim: acoplamento ao formato das collections do outro projeto; se ele mudar, o coletor muda. Cenários
  OUC/HIS exigiriam voltar à API.
