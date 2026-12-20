"""Fase 1 (extração): consome a API v2 do Tiny e grava os dados brutos.

Pipeline:
    1. lista os pedidos do período           (pedidos.pesquisa.php)
    2. detalha cada pedido de venda          (pedido.obter.php)
    3. baixa o catálogo de produtos          (produtos.pesquisa.php)
    4. consulta o saldo de estoque           (produto.obter.estoque.php)

Cada resposta é cacheada em disco (./cache), tornando a extração retomável.
Ao final, os dados consolidados são gravados em ./dados_brutos/.
"""

import json

from .api import TinyAPI, retorno_ok
from .config import CACHE_DIR, RAW_DIR
from .helpers import load_json, log, save_json, to_float
from .transformation import filtrar_vendas


def coletar_pedidos(api: TinyAPI, data_inicial: str, data_final: str):
    """Baixa a lista de pedidos do período, página por página."""
    log(f"Coletando lista de pedidos ({data_inicial} a {data_final})...")
    page1 = api.call(
        "GET", "pedidos.pesquisa.php",
        {"dataInicial": data_inicial, "dataFinal": data_final, "pagina": 1},
        CACHE_DIR / "pedidos_p1.json",
    )
    if not retorno_ok(page1):
        log("ERRO ao consultar pedidos: " + json.dumps(page1.get("retorno", {}), ensure_ascii=False))
        return []

    num_paginas = int(page1["retorno"].get("numero_paginas", 1))
    log(f"  {num_paginas} página(s) de pedidos.")

    orders = []
    for page in range(1, num_paginas + 1):
        if page == 1:
            data = page1
        else:
            data = api.call(
                "GET", "pedidos.pesquisa.php",
                {"dataInicial": data_inicial, "dataFinal": data_final, "pagina": page},
                CACHE_DIR / f"pedidos_p{page}.json",
            )
        if not retorno_ok(data):
            log(f"  ERRO na página {page}: {data.get('retorno', {})}")
            continue
        for p in data["retorno"].get("pedidos", []):
            ped = p.get("pedido", {})
            orders.append({
                "id": str(ped.get("id")),
                "numero": ped.get("numero"),
                "data_pedido": ped.get("data_pedido"),
                "valor": to_float(ped.get("valor")),
                "situacao": ped.get("situacao"),
            })
    log(f"  Total: {len(orders)} pedidos.")
    return orders


def detalhe_do_retorno(cached):
    """Converte o retorno bruto de `pedido.obter` para o formato simplificado."""
    ped = cached.get("retorno", {}).get("pedido", {})
    itens = [{
        "id_produto": str(it.get("item", {}).get("id_produto", "")),
        "codigo": it.get("item", {}).get("codigo"),
        "descricao": it.get("item", {}).get("descricao"),
        "quantidade": to_float(it.get("item", {}).get("quantidade")),
        "valor_unitario": to_float(it.get("item", {}).get("valor_unitario")),
    } for it in (ped.get("itens") or [])]
    return {
        "id": str(ped.get("id")),
        "forma_pagamento": (ped.get("forma_pagamento") or "").strip(),
        "meio_pagamento": (ped.get("meio_pagamento") or "").strip(),
        "itens": itens,
        "total_pedido": to_float(ped.get("total_pedido")),
    }


def coletar_detalhes_pedidos(api: TinyAPI, ids_a_detalhar):
    """Baixa o detalhe de cada pedido, reaproveitando o cache."""
    detalhe_dir = CACHE_DIR / "detalhe"
    detalhe_dir.mkdir(parents=True, exist_ok=True)

    detalhes = {}
    for pid in ids_a_detalhar:
        cached = load_json(detalhe_dir / f"{pid}.json")
        if cached is not None and retorno_ok(cached):
            detalhes[pid] = detalhe_do_retorno(cached)

    pendentes = [pid for pid in ids_a_detalhar if pid not in detalhes]
    log(f"  Detalhando {len(pendentes)} pedidos (já em cache: {len(detalhes)})...")
    for i, pid in enumerate(pendentes, 1):
        data = api.call("POST", "pedido.obter.php", {"id": pid}, detalhe_dir / f"{pid}.json")
        if retorno_ok(data):
            detalhes[pid] = detalhe_do_retorno(data)
        if i % 50 == 0 or i == len(pendentes):
            log(f"    detalhe: {i}/{len(pendentes)}")
    log(f"  Detalhes obtidos: {len(detalhes)} de {len(ids_a_detalhar)}.")
    return detalhes


def coletar_produtos(api: TinyAPI):
    """Baixa o catálogo de produtos (paginado)."""
    log("Coletando catálogo de produtos...")
    page1 = api.call(
        "GET", "produtos.pesquisa.php", {"pesquisa": "", "pagina": 1},
        CACHE_DIR / "produtos_p1.json",
    )
    if not retorno_ok(page1):
        log("ERRO ao consultar produtos: " + json.dumps(page1.get("retorno", {}), ensure_ascii=False))
        return {}

    num_paginas = int(page1["retorno"].get("numero_paginas", 1))
    log(f"  {num_paginas} página(s) de produtos.")

    products = {}
    for page in range(1, num_paginas + 1):
        if page == 1:
            data = page1
        else:
            data = api.call(
                "GET", "produtos.pesquisa.php", {"pesquisa": "", "pagina": page},
                CACHE_DIR / f"produtos_p{page}.json",
            )
        if not retorno_ok(data):
            continue
        for p in data["retorno"].get("produtos", []):
            prod = p.get("produto", {})
            pid = str(prod.get("id", ""))
            products[pid] = {
                "nome": prod.get("nome"),
                "codigo": prod.get("codigo"),
                "preco": to_float(prod.get("preco")),
                "preco_promocional": to_float(prod.get("preco_promocional")),
                "preco_custo": to_float(prod.get("preco_custo")),
                "preco_custo_medio": to_float(prod.get("preco_custo_medio")),
                "tipoVariacao": prod.get("tipoVariacao"),  # N, P (pai) ou V (variação)
                "situacao": prod.get("situacao"),          # A (ativo) ou I (inativo)
            }
    log(f"  Total: {len(products)} produtos.")
    return products


def coletar_estoque(api: TinyAPI, ids_estoque):
    """Consulta o saldo de estoque de cada produto."""
    estoque_dir = CACHE_DIR / "estoque"
    estoque_dir.mkdir(parents=True, exist_ok=True)
    log(f"Consultando estoque de {len(ids_estoque)} produtos...")
    saldos = {}
    for i, pid in enumerate(ids_estoque, 1):
        data = api.call("POST", "produto.obter.estoque.php", {"id": pid}, estoque_dir / f"{pid}.json")
        saldos[pid] = to_float(data.get("retorno", {}).get("produto", {}).get("saldo")) if retorno_ok(data) else 0.0
        if i % 100 == 0 or i == len(ids_estoque):
            log(f"    estoque: {i}/{len(ids_estoque)}")
    return saldos


def extrair(args, api):
    """Fase 1 completa: baixa tudo e grava os brutos consolidados em dados_brutos/."""
    pedidos = coletar_pedidos(api, args.data_inicial, args.data_final)
    produtos = coletar_produtos(api)

    vendas = filtrar_vendas(pedidos)
    log(f"  Pedidos considerados nas vendas: {len(vendas)} "
        f"(ignorados {len(pedidos) - len(vendas)} por situação).")

    ids_a_detalhar = [o["id"] for o in vendas]
    if args.limit is not None:
        ids_a_detalhar = ids_a_detalhar[: args.limit]
        log(f"  (modo teste) detalhando apenas {len(ids_a_detalhar)} pedidos.")
    detalhes = coletar_detalhes_pedidos(api, ids_a_detalhar)

    ids_estoque = [pid for pid, p in produtos.items() if p.get("tipoVariacao") != "P"]
    if args.limit_estoque is not None:
        ids_estoque = ids_estoque[: args.limit_estoque]
        log(f"  (modo teste) consultando estoque de {len(ids_estoque)} produtos.")
    estoque = coletar_estoque(api, ids_estoque)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    save_json(RAW_DIR / "pedidos.json", pedidos)
    save_json(RAW_DIR / "pedidos_detalhes.json", detalhes)
    save_json(RAW_DIR / "produtos.json", produtos)
    save_json(RAW_DIR / "estoque.json", estoque)
    log(f"Dados brutos salvos em {RAW_DIR}/")

    return pedidos, detalhes, produtos, estoque
