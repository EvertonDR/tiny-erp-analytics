"""Configurações globais e constantes do projeto."""

from pathlib import Path

# Raiz do projeto. Este arquivo fica em <raiz>/src/tiny_erp_analytics/config.py,
# logo a raiz é `parents[2]`.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# --------------------------------------------------------------------------- #
# API Tiny (v2)
# --------------------------------------------------------------------------- #

BASE_URL = "https://api.tiny.com.br/api2"

# Nome do arquivo de ambiente que contém a chave de API (variável API_KEY).
# O arquivo .env fica na raiz do projeto e NÃO é versionado (ver .gitignore).
ENV_FILENAME = ".env"
ENV_CANDIDATES = [ENV_FILENAME]

# Período padrão de análise (dd/mm/aaaa).
DATA_INICIAL = "01/01/2026"
DATA_FINAL = "31/12/2026"

# Situações de pedido que ENTRAM nas métricas de venda (as demais são ignoradas).
SITUACOES_INCLUIDAS = {"Aprovado", "Entregue"}

# Limite da API v2 (requests/minuto), com margem de segurança.
RATE_LIMIT_PER_MIN = 28
REQUEST_TIMEOUT = 90
MAX_RETRIES = 5

# --------------------------------------------------------------------------- #
# Diretórios e arquivos
# --------------------------------------------------------------------------- #

CACHE_DIR = PROJECT_ROOT / "cache"          # respostas brutas por página/id (retomável)
RAW_DIR = PROJECT_ROOT / "dados_brutos"     # dados brutos consolidados (fase 2)
OUTPUT_FILE = PROJECT_ROOT / "resultado.xlsx"

# --------------------------------------------------------------------------- #
# Nomes traduzidos (para os cabeçalhos das abas)
# --------------------------------------------------------------------------- #

WEEKDAYS_PT = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
