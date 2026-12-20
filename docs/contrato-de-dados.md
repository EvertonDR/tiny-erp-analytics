# Contrato de Dados — `tiny-erp-analytics`

> Documento que descreve, de forma precisa e completa, **quais dados** o ETL
> acessa na API do Tiny, **como os dados são organizados** e **como são
> cruzados** para gerar os indicadores de vendas e estoque do relatório.

---

## 1. Visão geral

| Item                | Descrição                                                                 |
| ------------------- | ------------------------------------------------------------------------- |
| **Fonte**           | Tiny ERP — API v2 (`https://api.tiny.com.br/api2`)                         |
| **Autenticação**    | Token de acesso (chave de API) enviado em toda requisição (`token=...`)    |
| **Formato**         | JSON (`formato=json`)                                                      |
| **Protocolo**       | HTTP — `GET` para pesquisas, `POST` para consultas por id                  |
| **Rate limit**      | Respeitado com margem de segurança: **28 requisições/minuto**              |
| **Destino**         | Arquivos locais `dados_brutos/*.json` e, por fim, `resultado.xlsx`         |

> A **v3** do Tiny (`public-api/v3`) exige OAuth2 e **não** é utilizada aqui.
> Este projeto consome exclusivamente a **v2**, autenticada por token.

---

## 2. Endpoints consumidos

| # | Endpoint (v2)               | Método | Para que serve                                | Paginado |
| - | --------------------------- | ------ | --------------------------------------------- | -------- |
| 1 | `pedidos.pesquisa.php`      | GET    | Lista os pedidos de um período (data, valor)   | Sim      |
| 2 | `pedido.obter.php`          | POST   | Detalhe de um pedido (itens e pagamento)       | Não      |
| 3 | `produtos.pesquisa.php`     | GET    | Catálogo de produtos (preço, custo, variação)  | Sim      |
| 4 | `produto.obter.estoque.php` | POST   | Saldo de estoque por produto                   | Não      |

---

## 3. Detalhamento por endpoint

### 3.1 `pedidos.pesquisa.php` (GET)

**Parâmetros de entrada**

| Parâmetro     | Tipo   | Exemplo            | Observação                                  |
| ------------- | ------ | ------------------ | ------------------------------------------- |
| `token`       | string | `<chave>`          | Chave de API (não versionada)               |
| `formato`     | string | `json`             | Fixo                                         |
| `dataInicial` | string | `01/01/2026`       | Data inicial (dd/mm/aaaa)                   |
| `dataFinal`   | string | `31/12/2026`       | Data final (dd/mm/aaaa)                     |
| `pagina`      | int    | `1`                | Número da página (paginado)                 |

**Resposta (`retorno`)**

| Campo                 | Tipo   | Descrição                                          |
| --------------------- | ------ | -------------------------------------------------- |
| `status_processamento`| int    | Código de processamento (0 = sucesso)              |
| `status`              | string | `OK` em caso de sucesso                            |
| `pagina`              | int    | Página atual                                       |
| `numero_paginas`      | int    | Total de páginas                                   |
| `pedidos[]`           | array  | Lista de pedidos, cada um com um objeto `pedido`   |

**Campos lidos pelo ETL** (do objeto `pedido`)

| Campo do Tiny     | Tipo   | Uso no ETL                                  |
| ----------------- | ------ | ------------------------------------------- |
| `id`              | string | Identificador do pedido (chave)             |
| `numero`          | string | Número do pedido (apenas armazenado)        |
| `data_pedido`     | string | Data no formato `dd/mm/aaaa` (base temporal)|
| `valor`           | float  | Valor total do pedido = **Vendas**          |
| `situacao`        | string | Situação (`Aprovado`, `Entregue`, ...)      |

> Campos adicionais presentes na resposta bruta (mas **não** usados):
> `numero_ecommerce`, `data_prevista`, `nome` (cliente), `id_vendedor`,
> `nome_vendedor`, `codigo_rastreamento`, `url_rastreamento`.

---

### 3.2 `pedido.obter.php` (POST)

**Parâmetros de entrada**

| Parâmetro | Tipo   | Exemplo   | Observação                |
| --------- | ------ | --------- | ------------------------- |
| `token`   | string | `<chave>` | Chave de API              |
| `formato` | string | `json`    | Fixo                      |
| `id`      | string | `981858382` | Id do pedido a detalhar |

**Resposta (`retorno.pedido`) — campos lidos**

| Campo            | Tipo  | Uso no ETL                                       |
| ---------------- | ----- | ------------------------------------------------ |
| `id`             | string| Identificador do pedido                          |
| `forma_pagamento`| string| Forma (ex.: `debito`, `credito`, `pix`)          |
| `meio_pagamento` | string| Meio (ex.: bandeira), usado como fallback        |
| `total_pedido`   | float | Total do pedido (armazenado)                     |
| `itens[]`        | array | Itens do pedido (cada item em `item`)            |

**Campos de cada `item` lidos pelo ETL**

| Campo            | Tipo   | Uso no ETL                                     |
| ---------------- | ------ | ---------------------------------------------- |
| `id_produto`     | string | Chave que liga o item ao catálogo de produtos  |
| `codigo`         | string | Código/SKU (armazenado)                        |
| `descricao`      | string | Descrição do item (armazenada)                 |
| `quantidade`     | float  | Quantidade vendida (multiplica o custo)        |
| `valor_unitario` | float  | Preço unitário vendido (armazenado)            |

> A resposta bruta traz ainda `cliente`, `parcelas`, `valor_frete`,
> `valor_desconto`, `condicao_pagamento`, `id_nota_fiscal`, etc. O ETL **não**
> consome esses campos.

---

### 3.3 `produtos.pesquisa.php` (GET)

**Parâmetros de entrada**

| Parâmetro  | Tipo   | Exemplo | Observação                       |
| ---------- | ------ | ------- | -------------------------------- |
| `token`    | string | `<chave>` | Chave de API                   |
| `formato`  | string | `json`   | Fixo                            |
| `pesquisa` | string | `""`     | Vazio = catálogo completo       |
| `pagina`   | int    | `1`      | Paginado                        |

**Resposta (`retorno.produtos[]`) — campos lidos do objeto `produto`**

| Campo                | Tipo   | Uso no ETL                                    |
| -------------------- | ------ | --------------------------------------------- |
| `id`                 | string | Identificador (chave)                         |
| `nome`               | string | Nome do produto                               |
| `codigo`             | string | Código/SKU                                    |
| `preco`              | float  | Preço de venda (fallback: `preco_promocional`)|
| `preco_promocional`  | float  | Preço promocional (fallback de `preco`)       |
| `preco_custo`        | float  | Custo unitário (fallback: `preco_custo_medio`)|
| `preco_custo_medio`  | float  | Custo médio (fallback de `preco_custo`)       |
| `tipoVariacao`       | string | `N` (normal), `P` (pai), `V` (variação)       |
| `situacao`           | string | `A` (ativo) ou `I` (inativo)                  |

> Campos adicionais na resposta bruta: `data_criacao`, `gtin`, `localizacao`,
> `unidade`.

---

### 3.4 `produto.obter.estoque.php` (POST)

**Parâmetros de entrada**

| Parâmetro | Tipo   | Exemplo   | Observação              |
| --------- | ------ | --------- | ----------------------- |
| `token`   | string | `<chave>` | Chave de API            |
| `formato` | string | `json`    | Fixo                    |
| `id`      | string | `649088059` | Id do produto        |

**Resposta (`retorno.produto`) — campo lido**

| Campo            | Tipo  | Uso no ETL                              |
| ---------------- | ----- | --------------------------------------- |
| `saldo`          | float | Saldo atual de estoque (pode ser negativo) |

> A resposta bruta traz ainda `nome`, `codigo`, `unidade`, `saldoReservado` e
> `depositos[]` (saldo por depósito). O ETL usa apenas o **saldo total**.

---

## 4. Dados brutos consolidados (`dados_brutos/`)

Após a extração, o ETL grava quatro arquivos locais (formato JSON, UTF-8):

| Arquivo                  | Tipo        | Chave     | Conteúdo                                        |
| ------------------------ | ----------- | --------- | ----------------------------------------------- |
| `pedidos.json`           | lista       | —         | Pedidos do período (resumo)                     |
| `pedidos_detalhes.json`  | dicionário  | `id`      | Detalhe dos pedidos de venda (itens/pagamento)  |
| `produtos.json`          | dicionário  | `id`      | Catálogo de produtos                            |
| `estoque.json`           | dicionário  | `id`      | Saldo de estoque por produto                    |

### 4.1 `pedidos.json` — item

```json
{
  "id": "981858382",
  "numero": "47821",
  "data_pedido": "05/01/2026",
  "valor": 58.93,
  "situacao": "Aprovado"
}
```

### 4.2 `pedidos_detalhes.json` — valor

```json
{
  "981858382": {
    "id": "981858382",
    "forma_pagamento": "debito",
    "meio_pagamento": "",
    "total_pedido": 58.93,
    "itens": [
      {
        "id_produto": "981764501",
        "codigo": "U3ALZ6JZG",
        "descricao": "KIT UNHAS E ACESSÓRIOS INFANTIS FOFYS VIVAI",
        "quantidade": 1.0,
        "valor_unitario": 9.99
      }
    ]
  }
}
```

### 4.3 `produtos.json` — valor

```json
{
  "982272355": {
    "nome": "24 unhas",
    "codigo": "",
    "preco": 1.99,
    "preco_promocional": 0.0,
    "preco_custo": 0.0,
    "preco_custo_medio": 0.0,
    "tipoVariacao": "N",
    "situacao": "A"
  }
}
```

### 4.4 `estoque.json` — valor

```json
{
  "982272355": -3.0,
  "649088059": 0.0,
  "971091582": 3.0
}
```

---

## 5. Como os dados se cruzam (relacionamentos)

```
pedidos.json (pedido)                 produtos.json (catálogo)
   │  id                                  ▲  id
   │                                      │
   ▼                                      │
pedidos_detalhes.json (pedido)            │
   │  itens[]                             │
   │    └─ item.id_produto ───────────────┘   (custo/preço do produto)
   │
   └─ estoque.json (produto.id ──► saldo)
```

**Chaves de junção usadas pelo ETL:**

1. **Pedido → Detalhe**: `pedidos.id` == `pedidos_detalhes.id`
   (recupera itens, forma e meio de pagamento do pedido).

2. **Item → Produto**: `item.id_produto` == `produtos.id`
   (recupera o custo e o preço de venda de cada item).

3. **Produto → Estoque**: `produtos.id` == `estoque.id`
   (recupera o saldo atual para a análise de estoque).

> Todas as chaves são tratadas como **string**, pois a API pode devolver ids
> numéricos ou alfanuméricos.

---

## 6. Regras de negócio aplicadas

| # | Regra | Descrição |
| - | ----- | --------- |
| 1 | **Filtro de situação** | Entram nas métricas apenas pedidos com `situacao` em `{"Aprovado", "Entregue"}`. Os demais (`Em aberto`, `Cancelado`, etc.) são ignorados. |
| 2 | **Custo do produto** | `preco_custo`; se zerado/vazio, usa `preco_custo_medio`. Custo **atual** do cadastro (a API não devolve custo histórico por item). |
| 3 | **Preço de venda** | `preco`; se zerado/vazio, usa `preco_promocional`. |
| 4 | **Produtos "pai"** | Produtos com `tipoVariacao == "P"` são ignorados no estoque (só valem variações/simples). |
| 5 | **Estoque** | Considera apenas saldo **> 0**. |
| 6 | **Pagamento** | Usa `forma_pagamento`; se vazio, usa `meio_pagamento`; senão `"Não informado"`. |
| 7 | **Datas** | Interpretadas no formato `dd/mm/aaaa`. Datas inválidas/vazias são descartadas da agregação. |
| 8 | **Moeda** | Valores monetários arredondados para 2 casas decimais (R$). |

---

## 7. Indicadores gerados (fórmulas por aba)

### 7.1 `Vendas por Mes`
| Coluna | Fórmula |
| ------ | ------- |
| `Pedidos` | Contagem de pedidos (situação incluída) no mês |
| `Vendas (R$)` | Soma de `pedido.valor` |
| `Custo dos produtos (R$)` | Σ (`produto_custo(item.id_produto)` × `item.quantidade`) |
| `Lucro (R$)` | `Vendas` − `Custo` |
| `Lucro (%)` | `Lucro / Vendas × 100` |

### 7.2 `Pagamentos por Mes`
| Coluna | Fórmula |
| ------ | ------- |
| `Valor (R$)` | Soma de `pedido.valor` por (mês, forma de pagamento) |
| `Pedidos` | Contagem de pedidos por (mês, forma de pagamento) |

### 7.3 `Media Dia da Semana`
Média de vendas por **dia da semana** (Seg–Dom), dentro de cada mês:

```
Média(dia_semana) = Σ valor(dia_semana) / nº de dias daquele dia_semana no mês
```

### 7.4 `Media por Semana`
O mês é dividido em **4 semanas fixas** (dias 1–7, 8–14, 15–21, 22–fim):

```
Média(semana) = Σ valor(semana) / nº de dias daquela semana
```

### 7.5 `Estoque Resumo` / `Estoque Detalhado`
Para cada produto com `saldo > 0`:

| Coluna | Fórmula |
| ------ | ------- |
| `Custo unit. (R$)` | `produto_custo(produto)` |
| `Venda unit. (R$)` | `produto_preco_venda(produto)` |
| `Custo total (R$)` | `custo_unit × saldo` |
| `Venda total (R$)` | `venda_unit × saldo` |
| `Lucro (R$)` | `venda_total − custo_total` |
| `Lucro (%)` | `lucro / venda_total × 100` |

---

## 8. Premissas e limitações

1. **Custo histórico não disponível** — a API v2 não devolve o custo de cada
   item no momento da venda. O ETL usa o **custo atual** do cadastro, o que
   pode distorcer a margem de períodos passados (e muitos produtos estão com
   custo zerado).
2. **"Vendas" ≠ lucro líquido** — `Vendas` é o valor total do pedido; `Custo`
   considera apenas os produtos (sem frete, impostos, descontos ou despesas).
3. **Token v2 vs. OAuth2** — a chave usada é um token da v2; a v3 exige OAuth2.
4. **Saldo de estoque** pode ser negativo (ajustes/ressuprimentos), por isso a
   análise de estoque filtra apenas saldo `> 0`.
5. **Arredondamento** — valores monetários usam 2 casas decimais; o Lucro (%)
   é calculado sobre valores arredondados.

---

## 9. Convenções de tipos

| Tipo lógico | Representação no ETL | Exemplo |
| ----------- | -------------------- | ------- |
| Identificadores | `str` | `"981858382"` |
| Datas | `str` `dd/mm/aaaa` (entrada) → `datetime.date` (agregação) | `05/01/2026` |
| Valores monetários | `float` (2 casas) | `58.93` |
| Quantidades | `float` | `2.0` |
| Situações | `str` (conjunto fixo) | `Aprovado`, `Entregue` |

---

## 10. Segurança e privacidade

* O token de API (`API_KEY`) fica **somente** no arquivo `.env`, que **não é
  versionado** (ver `.gitignore`).
* Os dados brutos (`dados_brutos/`) e o cache (`cache/`) contêm informações
  comerciais sensíveis (catálogo, pedidos, clientes) e **não são versionados**.
* O relatório gerado (`resultado.xlsx`) também contém dados do negócio e não
  deve ser publicado em repositório público.
