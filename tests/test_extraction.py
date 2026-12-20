"""Testes da fase de extração (sem acesso à rede)."""

import tiny_erp_analytics.extraction as ext
from tiny_erp_analytics.extraction import coletar_estoque, detalhe_do_retorno


class FakeAPI:
    def __init__(self, saldos):
        self.saldos = saldos

    def call(self, method, endpoint, params, cache_file=None):
        pid = params["id"]
        saldo = self.saldos.get(pid, 0.0)
        return {"retorno": {"status": "OK", "produto": {"saldo": saldo}}}


def test_detalhe_do_retorno():
    raw = {
        "retorno": {
            "pedido": {
                "id": 123,
                "forma_pagamento": "cartao",
                "meio_pagamento": "visa",
                "total_pedido": "58.93",
                "itens": [
                    {"item": {
                        "id_produto": 10,
                        "codigo": "ABC",
                        "descricao": "Produto X",
                        "quantidade": "2",
                        "valor_unitario": "9.99",
                    }},
                ],
            }
        }
    }
    result = detalhe_do_retorno(raw)

    assert result["id"] == "123"
    assert result["forma_pagamento"] == "cartao"
    assert result["meio_pagamento"] == "visa"
    assert result["total_pedido"] == 58.93
    assert len(result["itens"]) == 1
    assert result["itens"][0]["id_produto"] == "10"
    assert result["itens"][0]["quantidade"] == 2.0
    assert result["itens"][0]["valor_unitario"] == 9.99


def test_coletar_estoque(monkeypatch, tmp_path):
    monkeypatch.setattr(ext, "CACHE_DIR", tmp_path)
    api = FakeAPI({"1": 5.0, "2": -2.0})

    saldos = coletar_estoque(api, ["1", "2"])

    assert saldos == {"1": 5.0, "2": -2.0}
