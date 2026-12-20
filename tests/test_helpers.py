"""Testes das funções utilitárias (helpers)."""

from datetime import date

from tiny_erp_analytics.helpers import load_json, parse_dt, round2, save_json, to_float


def test_to_float():
    assert to_float(None) == 0.0
    assert to_float("") == 0.0
    assert to_float("abc") == 0.0
    assert to_float("12.5") == 12.5
    assert to_float(3) == 3.0
    assert to_float("0") == 0.0


def test_parse_dt():
    assert parse_dt("05/01/2026") == date(2026, 1, 5)
    assert parse_dt("") is None
    assert parse_dt(None) is None
    assert parse_dt("2026-01-05") is None  # formato errado
    assert parse_dt("31/12/2026") == date(2026, 12, 31)


def test_round2():
    assert round2(1.234) == 1.23
    assert round2(3) == 3.0
    assert round2(0.0) == 0.0
    assert round2(-2.5) == -2.5


def test_save_and_load_json_roundtrip(tmp_path):
    path = tmp_path / "sub" / "dados.json"
    data = {"a": [1, 2, 3], "b": "café", "c": {"x": True}}
    save_json(path, data)
    assert load_json(path) == data


def test_load_json_missing_returns_default(tmp_path):
    assert load_json(tmp_path / "nao_existe.json") is None
    assert load_json(tmp_path / "nao_existe.json", default={}) == {}
