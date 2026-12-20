"""tiny-erp-analytics — ETL de análise de vendas e estoque do Tiny ERP (API v2).

Módulos:
    config         -> constantes, caminhos e parâmetros globais.
    helpers        -> utilitários (log, conversões, I/O JSON).
    api            -> cliente da API v2 (rate-limit, retry, cache).
    extraction     -> fase 1: extração da API para dados_brutos/.
    transformation -> fase 2 (parcial): agregações puras em memória.
    report         -> fase 2 (final): escrita do Excel + gráficos.
    cli            -> interface de linha de comando (argparse).
"""

__version__ = "1.0.0"
__author__ = "Everton"

__all__ = ["__version__", "__author__"]
