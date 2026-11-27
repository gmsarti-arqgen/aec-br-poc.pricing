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
  `Descrição do padrão (IPTU)`: ler por nome de coluna, nunca por posição. Anos 2019–2023 **(Fase 0)**.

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
| Destino | `data/raw/geosampa/lotes.parquet` (só as quadras/SQLs presentes no ITBI) |
| Uso | centroide do polígono do SQL = ponto do terreno ([ADR 001](adr/001-ponto-pelo-lote-fiscal.md)) |

**Armadilhas**

- A consulta de zoneamento (MongoDB, GeoJSON) usa `[lon, lat]` WGS84; a camada vem em EPSG:31983. Conversão
  (ex.: `srsName=EPSG:4326` no WFS): **(Fase 0)**.
- Taxa de match SQL do ITBI × lote: **(Fase 0)**.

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

O download é reprodutível, feito dentro dos coletores e disparado por `make data`. Nada disso vai ao git.
