"""Testes das funções de transformação (agregações puras)."""

from tiny_erp_analytics.transformation import (
    filtrar_vendas,
    produto_custo,
    produto_preco_venda,
    tabela_estoque,
    tabela_media_dia_semana,
    tabela_media_semana,
    tabela_pagamentos_por_mes,
    tabela_vendas_por_mes,
)


def test_filtrar_vendas():
    pedidos = [
        {"id": "1", "situacao": "Aprovado"},
        {"id": "2", "situacao": "Entregue"},
        {"id": "3", "situacao": "Cancelado"},
        {"id": "4", "situacao": "Em aberto"},
    ]
    vendas = filtrar_vendas(pedidos)
    assert [o["id"] for o in vendas] == ["1", "2"]


def test_produto_custo_com_fallback():
    assert produto_custo({"preco_custo": 15.0, "preco_custo_medio": 99.0}) == 15.0
    assert produto_custo({"preco_custo": 0.0, "preco_custo_medio": 7.0}) == 7.0
    assert produto_custo({"preco_custo": None, "preco_custo_medio": 7.0}) == 7.0
    assert produto_custo(None) == 0.0
    assert produto_custo({}) == 0.0


def test_produto_preco_venda_com_fallback():
    assert produto_preco_venda({"preco": 20.0, "preco_promocional": 10.0}) == 20.0
    assert produto_preco_venda({"preco": 0.0, "preco_promocional": 15.0}) == 15.0
    assert produto_preco_venda(None) == 0.0
    assert produto_preco_venda({}) == 0.0


def test_tabela_vendas_por_mes():
    products = {
        "10": {"preco_custo": 20.0, "preco_custo_medio": 0.0},
        "11": {"preco_custo": 0.0, "preco_custo_medio": 10.0},
    }
    orders = [
        {"id": "1", "data_pedido": "05/01/2026", "valor": 100.0, "situacao": "Aprovado"},
        {"id": "2", "data_pedido": "12/02/2026", "valor": 200.0, "situacao": "Entregue"},
    ]
    details = {
        "1": {"itens": [
            {"id_produto": "10", "quantidade": 2.0},
            {"id_produto": "11", "quantidade": 1.0},
        ]},
        "2": {"itens": [
            {"id_produto": "10", "quantidade": 3.0},
        ]},
    }
    rows = tabela_vendas_por_mes(orders, details, products)

    assert rows[0]["Mês"] == "2026-01"
    assert rows[0]["Pedidos"] == 1
    assert rows[0]["Vendas (R$)"] == 100.0
    assert rows[0]["Custo dos produtos (R$)"] == 50.0   # 20*2 + 10*1
    assert rows[0]["Lucro (R$)"] == 50.0
    assert rows[0]["Lucro (%)"] == 50.0

    assert rows[1]["Mês"] == "2026-02"
    assert rows[1]["Vendas (R$)"] == 200.0
    assert rows[1]["Custo dos produtos (R$)"] == 60.0   # 20*3
    assert rows[1]["Lucro (R$)"] == 140.0


def test_tabela_pagamentos_por_mes():
    orders = [
        {"id": "1", "data_pedido": "05/01/2026", "valor": 100.0, "situacao": "Aprovado"},
        {"id": "2", "data_pedido": "05/01/2026", "valor": 50.0, "situacao": "Aprovado"},
    ]
    details = {
        "1": {"forma_pagamento": "cartao", "meio_pagamento": ""},
        "2": {"forma_pagamento": "pix", "meio_pagamento": ""},
    }
    rows = tabela_pagamentos_por_mes(orders, details)

    assert len(rows) == 2
    assert rows[0]["Forma de pagamento"] == "cartao"
    assert rows[0]["Valor (R$)"] == 100.0
    assert rows[0]["Pedidos"] == 1
    assert rows[1]["Forma de pagamento"] == "pix"
    assert rows[1]["Valor (R$)"] == 50.0


def test_tabela_media_dia_semana():
    # 05/01/2026 = segunda (0); 06/01/2026 = terça (1). Janeiro/2026 tem 31 dias.
    orders = [
        {"data_pedido": "05/01/2026", "valor": 100.0},
        {"data_pedido": "05/01/2026", "valor": 200.0},
        {"data_pedido": "06/01/2026", "valor": 300.0},
    ]
    rows = tabela_media_dia_semana(orders)

    assert len(rows) == 1
    row = rows[0]
    assert row["Mês"] == "2026-01"
    # Segunda: 4 dias em jan/2026 -> (100+200)/4 = 75.0
    assert row["Segunda (R$)"] == 75.0
    # Terça: 4 dias -> 300/4 = 75.0
    assert row["Terça (R$)"] == 75.0
    # Quinta (sem vendas) = 0.0
    assert row["Quinta (R$)"] == 0.0


def test_tabela_media_semana():
    # Semana 1 = dias 1-7 (7 dias); Semana 2 = dias 8-14 (7 dias).
    orders = [
        {"data_pedido": "05/01/2026", "valor": 100.0},  # semana 1
        {"data_pedido": "10/01/2026", "valor": 200.0},  # semana 2
    ]
    rows = tabela_media_semana(orders)

    assert len(rows) == 1
    row = rows[0]
    assert row["Mês"] == "2026-01"
    assert row["Semana 1 (R$)"] == round(100.0 / 7, 2)
    assert row["Semana 2 (R$)"] == round(200.0 / 7, 2)
    assert row["Semana 3 (R$)"] == 0.0
    assert row["Semana 4 (R$)"] == 0.0


def test_tabela_estoque():
    products = {
        "10": {"nome": "Produto A", "codigo": "A1", "preco": 50.0, "preco_promocional": 0.0,
               "preco_custo": 20.0, "preco_custo_medio": 0.0},
        "20": {"nome": "Produto B", "codigo": "B2", "preco": 30.0, "preco_promocional": 0.0,
               "preco_custo": 10.0, "preco_custo_medio": 0.0},
    }
    estoque = {"10": 3.0, "20": -1.0}  # apenas "10" tem saldo > 0

    resumo, detalhe = tabela_estoque(products, estoque)

    assert len(detalhe) == 1
    assert detalhe[0]["Produto"] == "Produto A"
    assert detalhe[0]["Estoque"] == 3.0

    # resumo = [n_produtos, custo_total, venda_total, lucro, lucro%]
    assert resumo[0]["Valor"] == 1
    assert resumo[1]["Valor"] == 60.0   # 20 * 3
    assert resumo[2]["Valor"] == 150.0  # 50 * 3
    assert resumo[3]["Valor"] == 90.0
    assert resumo[4]["Valor"] == 60.0
