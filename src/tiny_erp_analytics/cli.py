"""Interface de linha de comando (CLI) do ETL."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from .api import RateLimiter, TinyAPI
from .config import (
    CACHE_DIR,
    DATA_FINAL,
    DATA_INICIAL,
    ENV_CANDIDATES,
    OUTPUT_FILE,
    RATE_LIMIT_PER_MIN,
    RAW_DIR,
)
from .extraction import extrair
from .helpers import load_json, log
from .report import transformar


def build_parser() -> argparse.ArgumentParser:
    """Monta o parser de argumentos da linha de comando."""
    parser = argparse.ArgumentParser(
        prog="tiny-erp-analytics",
        description="ETL de análise de vendas e estoque a partir da API v2 do Tiny ERP.",
    )
    parser.add_argument("--data-inicial", default=DATA_INICIAL, help="dd/mm/aaaa (padrão: 01/01/2026)")
    parser.add_argument("--data-final", default=DATA_FINAL, help="dd/mm/aaaa (padrão: 31/12/2026)")
    parser.add_argument("--env", default=None, help="Caminho do arquivo .env com a API_KEY")
    parser.add_argument("--out", default=str(OUTPUT_FILE), help="Caminho do arquivo .xlsx de saída")
    parser.add_argument("--limit", type=int, default=None, help="Limita nº de pedidos detalhados (teste)")
    parser.add_argument("--limit-estoque", type=int, default=None, help="Limita nº de produtos c/ estoque (teste)")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--so-extrair", action="store_true", help="Só extrai os brutos (fase 1)")
    grupo.add_argument("--so-transformar", action="store_true", help="Só transforma a partir dos brutos locais (fase 2)")
    return parser


def carregar_chave(args) -> str:
    """Localiza o .env e devolve a API_KEY (ou encerra com mensagem clara)."""
    env_file = None
    if args.env:
        env_file = Path(args.env)
    else:
        for name in ENV_CANDIDATES:
            candidate = Path(__file__).resolve().parents[2] / name
            if candidate.exists():
                env_file = candidate
                break
    if env_file is None:
        sys.exit("Arquivo .env não encontrado. Informe com --env ou crie a partir de .env.example.")

    load_dotenv(env_file)
    api_key = os.getenv("API_KEY")
    if not api_key:
        sys.exit("Variável API_KEY não encontrada no arquivo .env.")
    log(f"Chave carregada de: {env_file.name}")
    return api_key


def main() -> None:
    """Ponto de entrada principal do ETL."""
    args = build_parser().parse_args()

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # ---- Fase 2 pura: transforma a partir dos brutos locais, sem API ----
    if args.so_transformar:
        pedidos = load_json(RAW_DIR / "pedidos.json", [])
        produtos = load_json(RAW_DIR / "produtos.json", {})
        detalhes = load_json(RAW_DIR / "pedidos_detalhes.json", {})
        estoque = load_json(RAW_DIR / "estoque.json", {})
        if not pedidos:
            sys.exit("Arquivos brutos não encontrados em dados_brutos/. Rode antes: --so-extrair")
        log("Modo transformação: usando dados brutos locais (sem API).")
        transformar(args, pedidos, detalhes, produtos, estoque)
        return

    # ---- Fase 1: extração (precisa da chave) ----
    api_key = carregar_chave(args)
    limiter = RateLimiter(RATE_LIMIT_PER_MIN)
    api = TinyAPI(api_key, limiter)

    pedidos, detalhes, produtos, estoque = extrair(args, api)

    if args.so_extrair:
        log("Extração concluída. Rode '--so-transformar' para gerar o .xlsx (sem API).")
        return

    transformar(args, pedidos, detalhes, produtos, estoque)


if __name__ == "__main__":
    main()
