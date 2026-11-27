# Fontes de dados

> Catálogo das fontes da PoC. Uso em [arquitetura](arquitetura.md); requisitos em [PRD.md](../PRD.md).
> Itens não conferidos estão marcados **(Fase 0)**. Verificado em 27/11/2026.

## ITBI — Guias de ITBI pagas (verificado)

| Item | Detalhe |
| --- | --- |
| Página | https://prefeitura.sp.gov.br/web/fazenda/w/acesso_a_informacao/31501 |
| Formato | um `.xlsx` por ano (2006–2026); o ano corrente é atualizado mensalmente |
| Como baixar | pegar o link na página no momento do download; salvar em `data/raw/itbi/GUIAS_DE_ITBI_PAGAS_<ano>.xlsx` |
| Destino | `data/raw/itbi/` → `data/processed/itbi_clean.parquet` |

**Armadilhas**

- O nome do arquivo muda a cada atualização (ex.: `GUIAS DE ITBI PAGAS (26112026).xlsx`): não fixar URL no código.
- O servidor devolve **403 sem User-Agent de navegador**; com UA de navegador baixa (2024 ≈ 31 MB).
- 2019–2021 foram corrigidos (descrição da natureza de transação): baixar a versão atual.
- **O cabeçalho varia entre abas.** Em JAN-2024 `ACC (IPTU)` aparece duplicado e falta
  `Descrição do padrão (IPTU)`: ler por nome de coluna, nunca por posição.
- Conferido em 2006–2026: as 28 colunas são as mesmas em todos os anos; muda só o cabeçalho de algumas abas:
  2019 e 2020 trazem um segundo `ACC (IPTU)` no lugar de `Descrição do padrão (IPTU)`; abas de 2023–2026 têm
  uma 29ª coluna sem nome; uma aba de 2026 tem o typo `Descrição do pardão (IPTU)`.
- **`JAN-2024` e `OUT-2024` não têm linha de cabeçalho** (dados desde a linha 1): usar a ordem padrão das 28 colunas.
- O SQL vem como número (`100800297.0`) ou texto e perde os zeros à esquerda: converter para inteiro e
  `zfill(11)`.
- Linhas de terreno saltam de ~4 mil (2019) para ~30–40 mil (2024–2026) com ~2–3 mil SQLs distintos por ano
  (um mesmo SQL chega a ~570 linhas no ano, provável loteamento vendido por unidade). Tratamento: **(Fase 0)**.
- 32.073 SQLs de terreno distintos em 2006–2026 (sem JAN e OUT de 2024).

**Estrutura:** uma aba por mês (`JAN-2024` … `DEZ-2024`) + `LEGENDA`, `EXPLICAÇÕES`, `Tabela de USOS` e
`Tabela de PADRÕES` (dicionário embutido).

**Colunas (2024):** `N° do Cadastro (SQL)`, `Nome do Logradouro`, `Número`, `Complemento`, `Bairro`,
`Referência`, `CEP`, `Natureza de Transação`, `Valor de Transação (declarado pelo contribuinte)`,
`Data de Transação`, `Valor Venal de Referência`, `Proporção Transmitida (%)`,
`Valor Venal de Referência (proporcional)`, `Base de Cálculo adotada`, `Tipo de Financiamento`,
`Valor Financiado`, `Cartório de Registro`, `Matrícula do Imóvel`, `Situação do SQL`,
`Área do Terreno (m2)`, `Testada (m)`, `Fração Ideal`, `Área Construída (m2)`, `Uso (IPTU)`,
`Descrição do uso (IPTU)`, `Padrão (IPTU)`, `Descrição do padrão (IPTU)`, `ACC (IPTU)`.

**Valores vistos:** natureza `1.Compra e venda`; terreno = `Descrição do uso (IPTU) = "TERRENO"` e
`Situação do SQL = "Ativo Territorial"`; o SQL é numérico de 11 dígitos (setor 3 + quadra 3 + lote 4 +
dígito), vem como float no xlsx.

## GeoSampa — lotes fiscais (WFS)

| Item | Detalhe |
| --- | --- |
| Endpoint | `http://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs` |
| Camada | `geoportal:lote_cidadao` (EPSG:31983) |
| Campos | `cd_setor_fiscal`, `cd_quadra_fiscal`, `cd_lote`, `cd_digito_sql`, `cd_condominio`, `ge_poligono`, `nm_logradouro_completo`, `cd_numero_porta`, `dc_tipo_uso_imovel`, `qt_area_terreno`, `qt_area_construida`, entre outros |
| Destino | `data/raw/geosampa/lotes.parquet` (só os SQLs de terreno presentes no ITBI; 25.379 lotes) |
| Como baixar | `GetFeature` (POST, `outputFormat=application/json`, `srsName=EPSG:4326`) com `cql_filter` por setor + quadra + lote + dígito, 25 SQLs por requisição |
| Uso | centroide do polígono do SQL = ponto do terreno ([ADR 001](adr/001-ponto-pelo-lote-fiscal.md)) |

**Armadilhas**

- A consulta de zoneamento (MongoDB, GeoJSON) usa `[lon, lat]` WGS84; a camada vem em EPSG:31983.
  `srsName=EPSG:4326` no WFS já devolve lon/lat (verificado).
- A camada tem ~1,69 milhão de lotes: filtrar sempre. Chave de junção = `cd_setor_fiscal` (3) + `cd_quadra_fiscal` (3)
  + `cd_lote` (4) + `cd_digito_sql` (1).
- Match com os SQLs de terreno do ITBI (2006–2026): **79,1%** (25.379 de 32.073). Causa dos 20,9% restantes
  (desmembrado/unificado depois da transação?): **(Fase 0)**.
- `tx_situ_lote` traz `ATIVO` (25.292) e `CANCELADO` (87); `cd_condominio` é sempre `00` nos lotes casados.

## IPTU — cadastro anual (GeoSampa)

Download manual no portal (Download de arquivos → Cadastro → IPTU). Colunas **não verificadas**.
**Fora por enquanto:** o ITBI já traz testada e valor venal; entra só se a junção com os lotes mostrar lacunas.

## OSM (Overpass)

Uma consulta por bounding box dos terrenos, salva em `data/raw/osm/overpass_<bbox>.json`. Tags em
[arquitetura](arquitetura.md#índice-de-cidade-em-15-minutos-s15).

## Google Places (New)

Place types: https://developers.google.com/maps/documentation/places/web-service/place-types. Cache SQLite
obrigatório em `data/cache/gmaps_cache.db`. Types usados na arquitetura: **(Fase 0)** confirmar na doc atual.

## Organização dos dados

```text
data/raw/itbi/        GUIAS_DE_ITBI_PAGAS_<ano>.xlsx  (nome normalizado)
data/raw/geosampa/    lotes.parquet
data/raw/osm/         overpass_<bbox>.json
data/processed/       itbi_clean.parquet, training_dataset.parquet
data/cache/           gmaps_cache.db
```

O download é reprodutível, feito dentro dos coletores e disparado por `make data`. `data/raw` é versionado; `data/processed` e `data/cache` ficam fora do git.
