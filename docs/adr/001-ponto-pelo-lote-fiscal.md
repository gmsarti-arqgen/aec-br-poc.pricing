# 001. Ponto do terreno pelo lote fiscal do GeoSampa

- Status: aceita
- Data: 27/11/2026

## Contexto e problema

Cada terreno do ITBI precisa de um ponto (lon, lat) para o zoneamento e para o score 15-Min. O ITBI traz
endereço e SQL, sem coordenada. A versão inicial geocodificava o endereço (Nominatim, via API de zoneamento).
Qual a fonte do ponto?

## Fatores de decisão

- Precisão do ponto (o score depende de distâncias de poucas centenas de metros)
- Chave de junção disponível nos dois lados (SQL)
- Sem limite de taxa nem falha por endereço mal escrito

## Opções consideradas

### Opção A — Geocodificar o endereço (Nominatim)

- Bom, porque a API de zoneamento já aceita `endereco`.
- Ruim, porque o endereço do ITBI é irregular, o serviço limita a 1 req/s e o ponto é aproximado.

### Opção B — Centroide do lote fiscal (GeoSampa, `lote_cidadao`) pelo SQL do ITBI

- Bom, porque a junção é exata por SQL e o ponto cai no próprio lote.
- Ruim, porque o SQL pode não existir no WFS ou o lote ter sido desmembrado/unificado depois da transação.

## Decisão

Escolhida: **Opção B**, porque o SQL é chave comum e o ponto é mais preciso e reprodutível. A API de zoneamento
passa a ser chamada com `ponto`, não com `endereco`.

### Consequências

- Boa: sem dependência de geocoder; ponto verificável contra o polígono do lote.
- Ruim: novo coletor (`collectors/lotes.py`); SQLs sem match saem do dataset. Taxa de match e conversão
  para lon/lat WGS84 são conferidas na Fase 0 (ver [fontes](../fontes.md#geosampa--lotes-fiscais-wfs)).
