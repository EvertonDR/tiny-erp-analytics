"""Fase 2 (transformação): agregações puras em memória.

Estas funções recebem os dados brutos já consolidados (pedidos, detalhes,
produtos e estoque) e devolvem listas de dicionários prontas para virar linhas
de DataFrame / planilha. Não fazem acesso à API nem I/O de arquivo.
"""

import calendar
from collections import defaultdict
from datetime import date

from .config import SITUACOES_INCLUIDAS, WEEKDAYS_PT
from .helpers import parse_dt, round2


def filtrar_vendas(pedidos):
    """Mantém apenas os pedidos cuja situação entra nas métricas de venda."""
    return [o for o in pedidos if o.get("situacao") in SITUACOES_INCLUIDAS]


def produto_custo(produto: dict) -> float:
    """Custo unitário do produto: `preco_custo`, com fallback para `preco_custo_medio`."""
    if not produto:
        return 0.0
    custo = produto.get("preco_custo", 0.0) or 0.0
    if custo <= 0:
        custo = produto.get("preco_custo_medio", 0.0) or 0.0
    return custo


def produto_preco_venda(produto: dict) -> float:
    """Preço de venda: `preco`, com fallback para `preco_promocional`."""
    if not produto:
        return 0.0
    preco = produto.get("preco", 0.0) or 0.0
    if preco <= 0:
        preco = produto.get("preco_promocional", 0.0) or 0.0
    return preco


def tabela_vendas_por_mes(orders, order_details, products):
    """Por mês: nº de pedidos, vendas (R$), custo dos produtos, lucro (R$) e (%)."""
    agg = defaultdict(lambda: {"pedidos": 0, "vendas": 0.0, "custo": 0.0})
    for o in orders:
        dt = parse_dt(o["data_pedido"])
        if dt is None:
            continue
        mes = f"{dt.year:04d}-{dt.month:02d}"
        agg[mes]["pedidos"] += 1
        agg[mes]["vendas"] += o["valor"]

        detalhe = order_details.get(str(o["id"]))
        if detalhe:
            custo = 0.0
            for item in detalhe["itens"]:
                custo += produto_custo(products.get(item["id_produto"])) * item["quantidade"]
            agg[mes]["custo"] += custo

    rows = []
    for mes in sorted(agg):
        v = agg[mes]
        lucro = v["vendas"] - v["custo"]
        pct = (lucro / v["vendas"] * 100.0) if v["vendas"] else 0.0
        rows.append({
            "Mês": mes,
            "Pedidos": v["pedidos"],
            "Vendas (R$)": round2(v["vendas"]),
            "Custo dos produtos (R$)": round2(v["custo"]),
            "Lucro (R$)": round2(lucro),
            "Lucro (%)": round(pct, 2),
        })
    return rows


def tabela_pagamentos_por_mes(orders, order_details):
    """Por mês e forma de pagamento: valor (R$) e nº de pedidos."""
    agg = defaultdict(lambda: {"valor": 0.0, "pedidos": 0})
    for o in orders:
        dt = parse_dt(o["data_pedido"])
        if dt is None:
            continue
        mes = f"{dt.year:04d}-{dt.month:02d}"
        detalhe = order_details.get(str(o["id"]))
        forma = "Não informado"
        if detalhe:
            forma = detalhe["forma_pagamento"] or detalhe["meio_pagamento"] or "Não informado"
        key = (mes, forma)
        agg[key]["valor"] += o["valor"]
        agg[key]["pedidos"] += 1

    rows = []
    for (mes, forma) in sorted(agg, key=lambda k: (k[0], k[1].lower())):
        v = agg[(mes, forma)]
        rows.append({
            "Mês": mes,
            "Forma de pagamento": forma,
            "Valor (R$)": round2(v["valor"]),
            "Pedidos": v["pedidos"],
        })
    return rows


def tabela_media_dia_semana(orders):
    """Média de vendas por dia da semana, dentro de cada mês."""
    soma = defaultdict(float)
    for o in orders:
        dt = parse_dt(o["data_pedido"])
        if dt is None:
            continue
        soma[(dt.year, dt.month, dt.weekday())] += o["valor"]

    meses = sorted({(parse_dt(o["data_pedido"]).year, parse_dt(o["data_pedido"]).month)
                    for o in orders if parse_dt(o["data_pedido"]) is not None})
    contagem = defaultdict(int)
    for (y, m) in meses:
        total_dias = calendar.monthrange(y, m)[1]
        for d in range(1, total_dias + 1):
            contagem[(y, m, date(y, m, d).weekday())] += 1

    rows = []
    for (y, m) in meses:
        row = {"Mês": f"{y:04d}-{m:02d}"}
        for wd in range(7):
            total = soma[(y, m, wd)]
            dias = contagem[(y, m, wd)]
            media = (total / dias) if dias else 0.0
            row[WEEKDAYS_PT[wd] + " (R$)"] = round2(media)
        rows.append(row)
    return rows


def tabela_media_semana(orders):
    """Média de vendas por dia, dentro de cada semana do mês.

    O mês é dividido em 4 semanas fixas: dias 1-7, 8-14, 15-21 e 22-fim.
    A média é o total de vendas da semana / nº de dias daquela semana, para
    manter a comparabilidade entre semanas (mesma lógica da aba de dias da
    semana).
    """
    soma = defaultdict(float)
    dias = defaultdict(int)
    for o in orders:
        dt = parse_dt(o["data_pedido"])
        if dt is None:
            continue
        semana = min((dt.day - 1) // 7, 3)
        soma[(dt.year, dt.month, semana)] += o["valor"]

    meses = sorted({(parse_dt(o["data_pedido"]).year, parse_dt(o["data_pedido"]).month)
                    for o in orders if parse_dt(o["data_pedido"]) is not None})

    for (y, m) in meses:
        total_dias = calendar.monthrange(y, m)[1]
        for d in range(1, total_dias + 1):
            semana = min((d - 1) // 7, 3)
            dias[(y, m, semana)] += 1

    rows = []
    for (y, m) in meses:
        row = {"Mês": f"{y:04d}-{m:02d}"}
        for s in range(4):
            total = soma[(y, m, s)]
            d = dias[(y, m, s)]
            media = (total / d) if d else 0.0
            row[f"Semana {s + 1} (R$)"] = round2(media)
        rows.append(row)
    return rows


def tabela_estoque(products, estoque_saldos):
    """Resumo e detalhe do estoque (produtos com saldo > 0).

    Devolve uma tupla `(resumo, detalhe)`:
        * `resumo` : indicadores agregados (nº de itens, custo/venda/lucro totais).
        * `detalhe`: uma linha por produto com saldo > 0.
    """
    detalhe = []
    for pid, saldo in estoque_saldos.items():
        if saldo <= 0:
            continue
        prod = products.get(pid)
        if not prod:
            continue
        custo_unit = produto_custo(prod)
        venda_unit = produto_preco_venda(prod)
        custo_total = custo_unit * saldo
        venda_total = venda_unit * saldo
        lucro = venda_total - custo_total
        pct = (lucro / venda_total * 100.0) if venda_total else 0.0
        detalhe.append({
            "Produto": prod.get("nome"),
            "Código": prod.get("codigo"),
            "Estoque": saldo,
            "Custo unit. (R$)": round2(custo_unit),
            "Venda unit. (R$)": round2(venda_unit),
            "Custo total (R$)": round2(custo_total),
            "Venda total (R$)": round2(venda_total),
            "Lucro (R$)": round2(lucro),
            "Lucro (%)": round(pct, 2),
        })

    detalhe.sort(key=lambda r: (r["Produto"] or "").lower())

    n_produtos = len(detalhe)
    custo_total = round2(sum(r["Custo total (R$)"] for r in detalhe))
    venda_total = round2(sum(r["Venda total (R$)"] for r in detalhe))
    lucro = round2(venda_total - custo_total)
    pct = round((lucro / venda_total * 100.0), 2) if venda_total else 0.0

    resumo = [
        {"Indicador": "Produtos com estoque > 0", "Valor": n_produtos},
        {"Indicador": "Valor total de custo (R$)", "Valor": custo_total},
        {"Indicador": "Valor total de venda (R$)", "Valor": venda_total},
        {"Indicador": "Lucro (R$)", "Valor": lucro},
        {"Indicador": "Lucro (%)", "Valor": pct},
    ]
    return resumo, detalhe
