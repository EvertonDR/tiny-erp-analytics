"""Funções utilitárias: log, conversões numéricas/de data e I/O JSON."""

import json
from datetime import datetime
from pathlib import Path


def log(msg: str) -> None:
    """Imprime uma linha de log com carimbo de horário."""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def to_float(value) -> float:
    """Converte um valor para float de forma segura (0.0 em caso de erro)."""
    if value is None or value == "":
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def parse_dt(value: str):
    """Converte 'dd/mm/aaaa' em `datetime.date`; retorna None se inválido."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%d/%m/%Y").date()
    except (TypeError, ValueError):
        return None


def round2(value: float) -> float:
    """Arredonda para 2 casas decimais."""
    return round(float(value), 2)


def load_json(path: Path, default=None):
    """Carrega um JSON; devolve `default` se o arquivo não existir/for inválido."""
    if path.exists():
        try:
            with path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return default
    return default


def save_json(path: Path, data) -> None:
    """Grava um JSON de forma atômica (via arquivo temporário + rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    tmp.replace(path)
