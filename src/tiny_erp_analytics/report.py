"""Fase 2 (final): escrita do arquivo Excel (.xlsx) e geração dos gráficos.

Recebe os dados já transformados (DataFrames e agregações) e produz o arquivo
final com as abas:
    Gráficos, Vendas por Mes, Estoque Resumo, Estoque Detalhado,
    Pagamentos por Mes, Media Dia da Semana, Media por Semana e Notas.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd

from .config import SITUACOES_INCLUIDAS
from .helpers import log, round2
from .transformation import (
    filtrar_vendas,
    tabela_estoque,
    tabela_media_dia_semana,
    tabela_media_semana,
    tabela_pagamentos_por_mes,
    tabela_vendas_por_mes,
)


def formatar_excel(path: Path) -> None:
    """Aplica formatação visual (larguras, cabeçalhos, moeda, freeze) ao .xlsx."""
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = load_workbook(path)
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="4472C4")

    for ws in wb.worksheets:
        for col_cells in ws.columns:
            max_len = 0
            col_letter = None
            for cell in col_cells:
                col_letter = cell.column_letter
                if cell.value is not None:
                    max_len = max(max_len, len(str(cell.value)))
            if col_letter:
                ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 60)

        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")

        headers = [c.value for c in ws[1]]
        for col_idx, h in enumerate(headers, start=1):
            if not isinstance(h, str):
                continue
            if h.endswith("(R$)"):
                for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx):
                    for cell in row:
                        cell.number_format = 'R$ #,##0.00'
            elif h.endswith("(%)"):
                for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx):
                    for cell in row:
                        cell.number_format = '0.00"%"'
        ws.freeze_panes = "A2"

    if "Estoque Resumo" in wb.sheetnames:
        ws = wb["Estoque Resumo"]
        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 22
        # Linha 2 = contagem de produtos (número inteiro, não dinheiro).
        ws.cell(row=2, column=2).number_format = '0'
        for r in range(3, 6):
            ws.cell(row=r, column=2).number_format = 'R$ #,##0.00'
        ws.cell(row=6, column=2).number_format = '0.00"%"'

    wb.save(path)


def adicionar_graficos(path: Path, g: dict) -> None:
    """Cria a aba 'Gráficos' (primeira aba) com um painel visual.

    Recebe em `g` os dados já agregados em Python:
        pagamentos   : [(forma, valor), ...]
        top10        : [(produto, venda_total), ...]
        dia_semana   : [(dia, media), ...]
        semana       : [(semana, media), ...]
        custo_lucro  : [(componente, valor), ...]
        periodo      : str
    """
    from openpyxl import load_workbook
    from openpyxl.chart import BarChart, DoughnutChart, LineChart, PieChart, Reference
    from openpyxl.chart.label import DataLabelList
    from openpyxl.styles import Font

    wb = load_workbook(path)

    # Folha auxiliar oculta com os dados agregados dos gráficos.
    aux = wb.create_sheet("AuxDados")
    aux.sheet_state = "hidden"
    aux_row = 1

    def bloco(header, rows):
        nonlocal aux_row
        hdr = aux_row
        for j, h in enumerate(header, start=1):
            aux.cell(row=aux_row, column=j, value=h)
        aux_row += 1
        start = aux_row
        for r in rows:
            for j, v in enumerate(r, start=1):
                aux.cell(row=aux_row, column=j, value=v)
            aux_row += 1
        end = aux_row - 1
        aux_row += 1
        return hdr, start, end

    pay_h, pay_s, pay_e = bloco(["Forma de pagamento", "Valor (R$)"],
                                [[f, v] for f, v in g["pagamentos"]])
    top_h, top_s, top_e = bloco(["Produto", "Venda total (R$)"],
                                [[p, v] for p, v in g["top10"]])
    dia_h, dia_s, dia_e = bloco(["Dia da semana", "Média (R$)"],
                                [[d, v] for d, v in g["dia_semana"]])
    sem_h, sem_s, sem_e = bloco(["Semana", "Média (R$)"],
                                [[s, v] for s, v in g["semana"]])
    cl_h, cl_s, cl_e = bloco(["Componente", "Valor (R$)"],
                             [[c, v] for c, v in g["custo_lucro"]])

    ws_v = wb["Vendas por Mes"]
    last_v = ws_v.max_row
    cats_v = Reference(ws_v, min_col=1, min_row=2, max_row=last_v)

    graf = wb.create_sheet("Gráficos")

    graf.merge_cells("A1:J1")
    tit = graf["A1"]
    tit.value = "Painel de Indicadores — Vendas e Estoque"
    tit.font = Font(bold=True, size=16, color="1F3864")
    graf.merge_cells("A2:J2")
    sub = graf["A2"]
    sub.value = (f"Período: {g['periodo']}   •   Fonte: Tiny ERP (API v2)   •   "
                 f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    sub.font = Font(italic=True, size=10, color="595959")

    charts = []

    # 1) Vendas, custo e lucro por mês (colunas agrupadas).
    ch1 = BarChart()
    ch1.type = "col"; ch1.grouping = "clustered"
    ch1.title = "Vendas, Custo e Lucro por Mês (R$)"
    ch1.y_axis.title = "R$"; ch1.x_axis.title = "Mês"
    ch1.add_data(Reference(ws_v, min_col=3, max_col=5, min_row=1, max_row=last_v),
                 titles_from_data=True)
    ch1.set_categories(cats_v)
    ch1.style = 10
    charts.append(ch1)

    # 2) Margem de lucro por mês (linha).
    ch2 = LineChart()
    ch2.title = "Margem de Lucro (%) por Mês"
    ch2.y_axis.title = "Lucro (%)"; ch2.x_axis.title = "Mês"
    ch2.add_data(Reference(ws_v, min_col=6, max_col=6, min_row=1, max_row=last_v),
                 titles_from_data=True)
    ch2.set_categories(cats_v)
    ch2.legend = None
    charts.append(ch2)

    # 3) Pedidos por mês (colunas).
    ch3 = BarChart()
    ch3.type = "col"; ch3.grouping = "clustered"
    ch3.title = "Pedidos por Mês"
    ch3.y_axis.title = "Pedidos"; ch3.x_axis.title = "Mês"
    ch3.add_data(Reference(ws_v, min_col=2, max_col=2, min_row=1, max_row=last_v),
                 titles_from_data=True)
    ch3.set_categories(cats_v)
    ch3.legend = None
    ch3.style = 11
    charts.append(ch3)

    # 4) Forma de pagamento (pizza).
    ch4 = PieChart()
    ch4.title = "Distribuição de Vendas por Forma de Pagamento"
    ch4.add_data(Reference(aux, min_col=2, min_row=pay_h, max_row=pay_e),
                 titles_from_data=True)
    ch4.set_categories(Reference(aux, min_col=1, min_row=pay_s, max_row=pay_e))
    ch4.dataLabels = DataLabelList(); ch4.dataLabels.showPercent = True
    charts.append(ch4)

    # 5) Estoque: custo x venda x lucro (barras horizontais).
    wsr = wb["Estoque Resumo"]
    ch5 = BarChart()
    ch5.type = "bar"; ch5.grouping = "clustered"
    ch5.title = "Estoque: Custo, Venda e Lucro (R$)"
    ch5.add_data(Reference(wsr, min_col=2, min_row=3, max_row=5), titles_from_data=False)
    ch5.set_categories(Reference(wsr, min_col=1, min_row=3, max_row=5))
    ch5.legend = None
    ch5.dataLabels = DataLabelList(); ch5.dataLabels.showVal = True
    ch5.style = 12
    charts.append(ch5)

    # 6) Composição do valor em estoque (rosca).
    ch6 = DoughnutChart()
    ch6.title = "Composição do Valor em Estoque: Custo × Lucro"
    ch6.add_data(Reference(aux, min_col=2, min_row=cl_h, max_row=cl_e),
                 titles_from_data=True)
    ch6.set_categories(Reference(aux, min_col=1, min_row=cl_s, max_row=cl_e))
    ch6.dataLabels = DataLabelList(); ch6.dataLabels.showPercent = True
    charts.append(ch6)

    # 7) Top 10 produtos por venda total (barras horizontais).
    ch7 = BarChart()
    ch7.type = "bar"; ch7.grouping = "clustered"
    ch7.title = "Top 10 Produtos por Venda Total (R$)"
    ch7.add_data(Reference(aux, min_col=2, min_row=top_h, max_row=top_e),
                 titles_from_data=True)
    ch7.set_categories(Reference(aux, min_col=1, min_row=top_s, max_row=top_e))
    ch7.legend = None
    ch7.dataLabels = DataLabelList(); ch7.dataLabels.showVal = True
    ch7.style = 12
    charts.append(ch7)

    # 8) Média por dia da semana (colunas).
    ch8 = BarChart()
    ch8.type = "col"; ch8.grouping = "clustered"
    ch8.title = "Vendas Médias por Dia da Semana (R$)"
    ch8.y_axis.title = "R$ (média/dia)"
    ch8.add_data(Reference(aux, min_col=2, min_row=dia_h, max_row=dia_e),
                 titles_from_data=True)
    ch8.set_categories(Reference(aux, min_col=1, min_row=dia_s, max_row=dia_e))
    ch8.legend = None
    ch8.style = 13
    charts.append(ch8)

    # 9) Média por semana do mês (colunas).
    ch9 = BarChart()
    ch9.type = "col"; ch9.grouping = "clustered"
    ch9.title = "Vendas Médias por Semana do Mês (R$)"
    ch9.y_axis.title = "R$ (média/dia)"
    ch9.add_data(Reference(aux, min_col=2, min_row=sem_h, max_row=sem_e),
                 titles_from_data=True)
    ch9.set_categories(Reference(aux, min_col=1, min_row=sem_s, max_row=sem_e))
    ch9.legend = None
    ch9.style = 13
    charts.append(ch9)

    for c in charts:
        c.width = 14
        c.height = 7.6

    graf.add_chart(ch1, "A4")
    graf.add_chart(ch2, "J4")
    graf.add_chart(ch3, "A20")
    graf.add_chart(ch4, "J20")
    graf.add_chart(ch5, "A36")
    graf.add_chart(ch6, "J36")
    graf.add_chart(ch7, "A52")
    graf.add_chart(ch8, "J52")
    graf.add_chart(ch9, "A68")

    nota = ("Leitura rápida: 'Vendas' = valor total dos pedidos aprovados/entregues; "
            "'Custo' = custo dos produtos (custo atual do cadastro); 'Lucro' = Vendas - Custo. "
            "As médias por dia/semana são por dia dentro daquele recorte.")
    graf.cell(row=84, column=1, value=nota).font = Font(italic=True, size=9, color="595959")

    idx = wb.sheetnames.index("Gráficos")
    wb.move_sheet("Gráficos", offset=-idx)

    wb.save(path)


def transformar(args, pedidos, detalhes, produtos, estoque):
    """Fase 2: lê os dados (locais) e gera o .xlsx."""
    vendas = filtrar_vendas(pedidos)
    log(f"Transformando {len(vendas)} pedidos de venda...")

    df_vendas = pd.DataFrame(tabela_vendas_por_mes(vendas, detalhes, produtos))
    df_pagamentos = pd.DataFrame(tabela_pagamentos_por_mes(vendas, detalhes))
    df_dia_semana = pd.DataFrame(tabela_media_dia_semana(vendas))
    df_semana = pd.DataFrame(tabela_media_semana(vendas))

    resumo_estoque, detalhe_estoque = tabela_estoque(produtos, estoque)
    df_resumo_estoque = pd.DataFrame(resumo_estoque)
    df_detalhe_estoque = pd.DataFrame(detalhe_estoque)

    notas = pd.DataFrame({
        "Nota": [
            "Chave utilizada é um token da API v2 do Tiny (a v3 exige OAuth2).",
            f"Período analisado: {args.data_inicial} a {args.data_final}.",
            f"Situações consideradas nas vendas: {', '.join(sorted(SITUACOES_INCLUIDAS))} (as demais são ignoradas).",
            "Custo do produto vendido = custo ATUAL do cadastro (preco_custo; se zerado, preco_custo_medio).",
            "A API não devolve custo histórico por item; muitos produtos estão com custo zerado.",
            "'Vendas' = valor total do pedido. 'Custo' = somente custo dos produtos (sem frete/despesas).",
            "Estoque: produtos 'pai' (com variações) são ignorados; valem apenas as variações/produtos simples.",
            "Média por dia da semana = soma das vendas no dia / nº de dias corridos daquele dia no mês.",
            "Média por semana = vendas da semana / nº de dias dela; mês dividido em 4 semanas fixas (dias 1-7, 8-14, 15-21, 22-fim).",
            "Aba 'Gráficos' (primeira aba): consolida visualmente todas as demais abas.",
        ]
    })

    out_path = Path(args.out)
    log(f"Gravando {out_path.name}...")
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        df_vendas.to_excel(writer, sheet_name="Vendas por Mes", index=False)
        df_resumo_estoque.to_excel(writer, sheet_name="Estoque Resumo", index=False)
        df_detalhe_estoque.to_excel(writer, sheet_name="Estoque Detalhado", index=False)
        df_pagamentos.to_excel(writer, sheet_name="Pagamentos por Mes", index=False)
        df_dia_semana.to_excel(writer, sheet_name="Media Dia da Semana", index=False)
        df_semana.to_excel(writer, sheet_name="Media por Semana", index=False)
        notas.to_excel(writer, sheet_name="Notas", index=False)

    formatar_excel(out_path)

    # ---- Dados agregados para a aba de gráficos ----
    def media_col(s):
        m = s.mean()
        return round2(0.0 if pd.isna(m) else m)

    g = {"periodo": f"{args.data_inicial} a {args.data_final}"}
    g["pagamentos"] = sorted(
        df_pagamentos.groupby("Forma de pagamento")["Valor (R$)"].sum().items(),
        key=lambda kv: kv[1], reverse=True,
    )
    dias_cols = [c for c in df_dia_semana.columns if c != "Mês"]
    g["dia_semana"] = [(c.replace(" (R$)", ""), media_col(df_dia_semana[c])) for c in dias_cols]
    sem_cols = [c for c in df_semana.columns if c != "Mês"]
    g["semana"] = [(c.replace(" (R$)", ""), media_col(df_semana[c])) for c in sem_cols]
    top = df_detalhe_estoque.nlargest(10, "Venda total (R$)")
    g["top10"] = [(r["Produto"], round2(float(r["Venda total (R$)"]))) for _, r in top.iterrows()]
    custo = float(df_resumo_estoque.loc[df_resumo_estoque["Indicador"] == "Valor total de custo (R$)", "Valor"].iloc[0])
    lucro = float(df_resumo_estoque.loc[df_resumo_estoque["Indicador"] == "Lucro (R$)", "Valor"].iloc[0])
    g["custo_lucro"] = [("Custo (R$)", round2(custo)), ("Lucro (R$)", round2(lucro))]

    adicionar_graficos(out_path, g)
    log(f"Concluído! Arquivo salvo em: {out_path.resolve()}")
