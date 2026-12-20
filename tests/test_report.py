"""Teste de integração: geração do arquivo Excel a partir de dados sintéticos."""

import types

from openpyxl import load_workbook

from tiny_erp_analytics.report import transformar


def test_transformar_gera_xlsx(tmp_path):
    pedidos = [
        {"id": "1", "numero": "100", "data_pedido": "05/01/2026", "valor": 100.0, "situacao": "Aprovado"},
        {"id": "2", "numero": "101", "data_pedido": "12/01/2026", "valor": 50.0, "situacao": "Cancelado"},
    ]
    detalhes = {
        "1": {
            "id": "1", "forma_pagamento": "cartao", "meio_pagamento": "",
            "total_pedido": 100.0,
            "itens": [{"id_produto": "10", "codigo": "A", "descricao": "Produto A",
                       "quantidade": 2.0, "valor_unitario": 50.0}],
        }
    }
    produtos = {
        "10": {"nome": "Produto A", "codigo": "A", "preco": 50.0, "preco_promocional": 0.0,
               "preco_custo": 20.0, "preco_custo_medio": 0.0, "tipoVariacao": "N", "situacao": "A"}
    }
    estoque = {"10": 3.0}

    out = tmp_path / "relatorio.xlsx"
    args = types.SimpleNamespace(
        data_inicial="01/01/2026",
        data_final="31/12/2026",
        out=str(out),
    )

    transformar(args, pedidos, detalhes, produtos, estoque)

    assert out.exists()
    wb = load_workbook(out)
    abas = set(wb.sheetnames)
    for esperada in (
        "Gráficos", "Vendas por Mes", "Estoque Resumo", "Estoque Detalhado",
        "Pagamentos por Mes", "Media Dia da Semana", "Media por Semana", "Notas",
    ):
        assert esperada in abas
