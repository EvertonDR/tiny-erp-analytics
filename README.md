# tiny-erp-analytics

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![ETL](https://img.shields.io/badge/tipo-ETL-8A2BE2)
![Fonte](https://img.shields.io/badge/fonte-Tiny%20ERP%20API%20v2-4472C4)
![Saída](https://img.shields.io/badge/saída-Excel%20(.xlsx)-217346)
![Status](https://img.shields.io/badge/status-beta-orange)

ETL que **extrai** dados da **API v2 do Tiny ERP**, **transforma** e **carrega**
em um relatório **Excel (.xlsx)** com indicadores de **vendas** e **estoque** —
pensado para responder, por exemplo, *"como foi o ano de vendas?"*.

---

## ✨ O que este projeto faz

- Baixa o **ano de vendas** (ou qualquer período) diretamente do Tiny ERP.
- Consolida **pedidos, itens, produtos, formas de pagamento e estoque**.
- Gera um arquivo Excel com **8 abas** e **9 gráficos**, já formatado.
- Funciona em **duas fases independentes** (extrair e transformar), com cache
  retomável — você pode interromper e continuar de onde parou.
- **Não depende de banco de dados**: os dados brutos ficam em JSON local.

---

## 🚀 Como funciona

O pipeline segue a filosofia *"extrair bruto → transformar local"*:

```mermaid
flowchart LR
    A[Tiny ERP<br/>API v2] -->|1. pedidos.pesquisa| B[pedidos.json]
    A -->|2. pedido.obter| C[pedidos_detalhes.json]
    A -->|3. produtos.pesquisa| D[produtos.json]
    A -->|4. produto.obter.estoque| E[estoque.json]

    B --> F[Transformação<br/>agregações em memória]
    C --> F
    D --> F
    E --> F

    F --> G[resultado.xlsx<br/>8 abas + gráficos]
```

- **Fase 1 — Extração** (`--so-extrair`): bate na API e grava os brutos em
  `dados_brutos/`, com cache em `cache/` (retomável).
- **Fase 2 — Transformação + Load** (`--so-transformar`): lê os brutos locais
  e gera o `.xlsx`, **sem precisar de rede ou da chave de API**.

---

## 📊 Dados acessados e cruzados

O ETL consome **4 endpoints** da API v2:

| Endpoint | Método | O que traz |
| -------- | ------ | ---------- |
| `pedidos.pesquisa.php` | GET | Lista de pedidos (data, valor, situação) |
| `pedido.obter.php` | POST | Itens e forma de pagamento de cada pedido |
| `produtos.pesquisa.php` | GET | Catálogo (preço, custo, variação) |
| `produto.obter.estoque.php` | POST | Saldo de estoque por produto |

Os dados se cruzam pelas seguintes chaves:

```
pedido.id ──► pedidos_detalhes.id            (itens + pagamento)
item.id_produto ──► produtos.id              (custo/preço de cada item)
produto.id ──► estoque.id                    (saldo em estoque)
```

📄 A documentação completa de **todos os campos, regras e fórmulas** está no
**[Contrato de Dados](docs/contrato-de-dados.md)**.

---

## 📁 Abas do relatório (`resultado.xlsx`)

| Aba | Conteúdo |
| --- | -------- |
| **Gráficos** | Painel visual consolidando todo o resto (9 gráficos) |
| **Vendas por Mes** | Pedidos, vendas, custo, lucro (R$ e %) por mês |
| **Estoque Resumo** | Totais de custo/venda/lucro do estoque |
| **Estoque Detalhado** | Um item por produto com estoque > 0 |
| **Pagamentos por Mes** | Valor e pedidos por forma de pagamento |
| **Media Dia da Semana** | Média de vendas por dia da semana |
| **Media por Semana** | Média de vendas por semana do mês |
| **Notas** | Premissas e metodologia |

---

## 🛠 Pré-requisitos

- **Python 3.9+** (testado em 3.14)
- Acesso a uma conta do **Tiny ERP** com um **token da API v2**

---

## ⚙️ Instalação

```bash
# 1. Clone o repositório
git clone https://github.com/SEU_USUARIO/tiny-erp-analytics.git
cd tiny-erp-analytics

# 2. (recomendado) crie e ative um ambiente virtual
python3 -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows

# 3a. Opção recomendada — instala o pacote + dependências e habilita o comando
pip install -e ".[dev]"

# 3b. Alternativa mínima — só as dependências de execução (sem instalar o pacote)
pip install -r requirements.txt
```

> Com a **opção 3a**, o comando `tiny-erp-analytics` fica disponível. Com a
> **opção 3b**, rode usando `PYTHONPATH=src python -m tiny_erp_analytics ...`.

---

## 🔑 Configuração (chave de API)

1. Copie o modelo de ambiente e preencha a sua chave:

   ```bash
   cp .env.example .env
   ```

2. Edite o `.env`:

   ```dotenv
   API_KEY=COLOQUE_SUA_CHAVE_AQUI
   ```

   > **Como obter:** no Tiny ERP, gere um token em *Sistema → Aplicações/API →
   > API v2*.

> ⚠️ **Nunca faça commit do `.env`.** Ele está listado no `.gitignore`.

---

## ▶️ Uso

```bash
# (instalado via `pip install -e .`) — usa o comando registrado
tiny-erp-analytics

# ou, sem instalar o pacote, via módulo (define o PYTHONPATH)
PYTHONPATH=src python -m tiny_erp_analytics
```

**Modos de execução:**

```bash
# Executa as duas fases (extrai e gera o relatório)
tiny-erp-analytics

# Apenas extrai os dados brutos (grava em dados_brutos/)
tiny-erp-analytics --so-extrair

# Apenas transforma os brutos locais em .xlsx (sem API)
tiny-erp-analytics --so-transformar
```

### Opções da linha de comando

| Opção | Padrão | Descrição |
| ----- | ------ | --------- |
| `--data-inicial` | `01/01/2026` | Data inicial (`dd/mm/aaaa`) |
| `--data-final` | `31/12/2026` | Data final (`dd/mm/aaaa`) |
| `--env` | `.env` | Caminho do arquivo com a `API_KEY` |
| `--out` | `resultado.xlsx` | Caminho do arquivo de saída |
| `--limit` | — | Limita nº de pedidos detalhados (teste) |
| `--limit-estoque` | — | Limita nº de produtos consultados (teste) |
| `--so-extrair` | — | Só extrai (fase 1) |
| `--so-transformar` | — | Só transforma (fase 2) |

### Exemplos

```bash
# Analisar um trimestre específico
tiny-erp-analytics --data-inicial 01/10/2026 --data-final 31/12/2026

# Gerar um arquivo com outro nome
tiny-erp-analytics --so-transformar --out relatorio-2026.xlsx

# Teste rápido (apenas 5 pedidos)
tiny-erp-analytics --limit 5
```

---

## 🗂 Estrutura do projeto

```
tiny-erp-analytics/
├── .env.example            # Modelo de variáveis de ambiente (sem chave real)
├── .gitignore              # Ignora segredos, dados brutos e saídas
├── Makefile                # Atalhos (make test, make run, ...)
├── pyproject.toml          # Metadados do pacote + configuração do pytest
├── requirements.txt        # Dependências de execução
├── requirements-dev.txt    # Dependências de desenvolvimento
├── README.md
├── docs/
│   └── contrato-de-dados.md   # Documentação completa dos dados
├── src/
│   └── tiny_erp_analytics/
│       ├── __init__.py
│       ├── __main__.py        # python -m tiny_erp_analytics
│       ├── config.py          # Constantes e caminhos
│       ├── helpers.py         # Utilitários (log, conversões, JSON)
│       ├── api.py             # Cliente da API (rate-limit, retry, cache)
│       ├── extraction.py      # Fase 1: extração
│       ├── transformation.py  # Fase 2: agregações puras
│       ├── report.py          # Fase 2: escrita do Excel + gráficos
│       └── cli.py             # Interface de linha de comando
└── tests/
    ├── conftest.py
    ├── test_helpers.py
    ├── test_api.py
    ├── test_extraction.py
    ├── test_transformation.py
    └── test_report.py
```

---

## 🧪 Testes

```bash
pip install -r requirements-dev.txt
python -m pytest
```

A suíte cobre as funções de transformação, utilitários, cliente da API e um
teste de integração que gera o Excel a partir de dados sintéticos.

---

## 📚 Metodologia e premissas

- **Vendas** = valor total dos pedidos com situação **Aprovado** ou **Entregue**.
- **Custo** = custo *atual* do cadastro do produto (`preco_custo`, com fallback
  para `preco_custo_medio`) — a API não fornece custo histórico por item.
- **Lucro** = Vendas − Custo (margem bruta, sem frete/impostos/despesas).
- **Estoque** considera apenas produtos com saldo `> 0`; produtos "pai"
  (com variações) são ignorados.
- As médias por **dia da semana** e por **semana** são normalizadas pelo número
  de dias do recorte, para manter a comparabilidade.

Veja todos os detalhes em **[docs/contrato-de-dados.md](docs/contrato-de-dados.md)**.

---

## 🤖 Uso de Inteligência Artificial

Este projeto foi desenvolvido **com o auxílio de Inteligência Artificial** para
agilizar a criação, a modularização e a documentação do ETL.

- **Modelo de IA utilizado:** DeepSeek V4 Pro
- **Papel da IA:** apoio na escrita do código, refatoração em módulos,
  elaboração do contrato de dados, do README e da suíte de testes.
- **Revisão:** todo o código foi revisado e validado manualmente, incluindo a
  execução dos testes e a geração de um relatório real.

---

## 🔒 Segurança

- A chave de API fica **apenas** no `.env` (ignorado pelo Git).
- `dados_brutos/`, `cache/` e `resultado.xlsx` contêm dados comerciais sensíveis
  e **não são versionados**.
- Se a chave de API for exposta acidentalmente, **revogue-a e gere uma nova**
  no painel do Tiny.

---

## 📄 Licença

Este projeto ainda não possui uma licença definida. Para publicar de forma
profissional, escolha uma em [choosealicense.com](https://choosealicense.com/)
(a **MIT** é uma opção comum para este tipo de ferramenta) e adicione um arquivo
`LICENSE` na raiz.

---

## 👤 Autor

Desenvolvido por **Everton**.
