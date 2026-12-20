# =========================================================================== #
#  tiny-erp-analytics — atalhos de uso comum
# =========================================================================== #
#  Requer Python >= 3.9 e um ambiente virtual ativo.
# =========================================================================== #

# Intérprete padrão dos alvos. Sobrescreva se necessário, ex.: make test PYTHON=python3.12
PYTHON ?= python3.14
PKG = tiny_erp_analytics

# Torna o pacote (em src/) importável sem precisar instalá-lo.
export PYTHONPATH := $(CURDIR)/src

.PHONY: help install install-dev install-editable extract transform run test clean

help: ## Lista os comandos disponíveis
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install: ## Instala as dependências de execução
	$(PYTHON) -m pip install -r requirements.txt

install-dev: ## Instala as dependências de execução + desenvolvimento (testes)
	$(PYTHON) -m pip install -r requirements-dev.txt

install-editable: ## Instala o pacote em modo editável (registra o comando `tiny-erp-analytics`)
	$(PYTHON) -m pip install -e ".[dev]"

extract: ## Fase 1 — extrai os dados da API e grava os brutos em dados_brutos/
	$(PYTHON) -m $(PKG) --so-extrair

transform: ## Fase 2 — gera o .xlsx a partir dos brutos locais (sem API)
	$(PYTHON) -m $(PKG) --so-transformar

run: ## Executa as duas fases (extrai e gera o relatório)
	$(PYTHON) -m $(PKG)

test: ## Roda a suíte de testes
	$(PYTHON) -m pytest

clean: ## Remove caches, saídas geradas e artefatos de build
	rm -rf __pycache__ .pytest_cache build dist *.egg-info src/*.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
