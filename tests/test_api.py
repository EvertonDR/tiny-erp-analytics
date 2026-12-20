"""Testes do cliente da API (rate-limit, cache e tratamento de erros)."""

import json

import tiny_erp_analytics.api as api_mod
from tiny_erp_analytics.api import RateLimiter, TinyAPI, retorno_ok


class NoopLimiter:
    def wait(self):
        return None


class FakeResp:
    def __init__(self, status_code):
        self.status_code = status_code
        self.headers = {}


def test_retorno_ok():
    assert retorno_ok({"retorno": {"status": "OK"}}) is True
    assert retorno_ok({"retorno": {"status": "Erro"}}) is False
    assert retorno_ok({}) is False


def test_call_returns_cached_without_network(tmp_path):
    cache = tmp_path / "c.json"
    cache.write_text(
        json.dumps({"retorno": {"status": "OK", "pedidos": []}}),
        encoding="utf-8",
    )
    api = TinyAPI("token", NoopLimiter())
    data = api.call("GET", "pedidos.pesquisa.php", {}, cache)
    assert data["retorno"]["status"] == "OK"


def test_call_returns_error_envelope_on_http_status():
    api = TinyAPI("token", NoopLimiter())
    api.session.get = lambda *a, **k: FakeResp(404)
    data = api.call("GET", "x.php", {})
    assert data["retorno"]["status"] == "Erro"
    assert data["retorno"]["codigo_erro"] == 404


def test_rate_limiter_waits_when_full(monkeypatch):
    clock = iter([0.0, 0.0, 60.0])
    sleeps = []
    monkeypatch.setattr(api_mod.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(api_mod.time, "sleep", lambda s: sleeps.append(s))

    limiter = RateLimiter(max_per_minute=1)
    limiter.wait()   # 1ª chamada: não bloqueia
    limiter.wait()   # 2ª chamada: já atingiu o limite -> dorme ~60s

    assert len(sleeps) == 1
    assert sleeps[0] > 60
