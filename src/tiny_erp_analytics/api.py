"""Cliente da API v2 do Tiny ERP.

Responsável por:
    * controlar o limite de requisições por minuto (RateLimiter);
    * fazer chamadas HTTP com retry e backoff exponencial;
    * cachear respostas em disco para extração retomável;
    * padronizar o envelope de erro quando a chamada falha.
"""

import time
from collections import deque
from pathlib import Path

import requests

from .config import BASE_URL, MAX_RETRIES, REQUEST_TIMEOUT
from .helpers import load_json, log, save_json, to_float


class RateLimiter:
    """Garante no máximo `max_per_minute` chamadas em qualquer janela de 60s."""

    def __init__(self, max_per_minute: int):
        self.max_per_minute = max_per_minute
        self.timestamps = deque()

    def wait(self) -> None:
        """Bloqueia, se necessário, para respeitar o limite de requisições."""
        now = time.monotonic()
        while self.timestamps and now - self.timestamps[0] >= 60.0:
            self.timestamps.popleft()
        if len(self.timestamps) >= self.max_per_minute:
            sleep_for = 60.0 - (now - self.timestamps[0]) + 0.3
            log(f"    aguardando limite de requisições ({sleep_for:.0f}s)...")
            time.sleep(sleep_for)
            now = time.monotonic()
            while self.timestamps and now - self.timestamps[0] >= 60.0:
                self.timestamps.popleft()
        self.timestamps.append(now)


class TinyAPI:
    """Faz chamadas autenticadas à API v2 do Tiny, com cache e retry."""

    def __init__(self, token: str, limiter: RateLimiter):
        self.token = token
        self.limiter = limiter
        self.session = requests.Session()

    def call(self, method: str, endpoint: str, params: dict, cache_file: Path = None):
        """Executa uma chamada e devolve o JSON (lendo do cache se disponível)."""
        if cache_file is not None and cache_file.exists():
            cached = load_json(cache_file)
            if cached is not None:
                return cached

        payload = dict(params)
        payload["token"] = self.token
        payload["formato"] = "json"

        url = f"{BASE_URL}/{endpoint}"
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            self.limiter.wait()
            try:
                if method.upper() == "GET":
                    resp = self.session.get(url, params=payload, timeout=REQUEST_TIMEOUT)
                else:
                    resp = self.session.post(url, data=payload, timeout=REQUEST_TIMEOUT)
            except requests.RequestException as exc:
                last_error = exc
                time.sleep(min(2 ** attempt, 30))
                continue

            if resp.status_code == 429:
                retry_after = to_float(resp.headers.get("Retry-After"))
                time.sleep(retry_after if retry_after > 0 else min(2 ** attempt, 60))
                continue

            if resp.status_code >= 500:
                time.sleep(min(2 ** attempt, 30))
                continue

            if resp.status_code == 200:
                try:
                    data = resp.json()
                except ValueError:
                    last_error = ValueError("resposta não-JSON")
                    continue
                if cache_file is not None:
                    save_json(cache_file, data)
                return data

            return {
                "retorno": {
                    "status_processamento": 1,
                    "status": "Erro",
                    "codigo_erro": resp.status_code,
                    "erros": [{"erro": f"HTTP {resp.status_code}"}],
                }
            }

        return {
            "retorno": {
                "status_processamento": 1,
                "status": "Erro",
                "codigo_erro": -1,
                "erros": [{"erro": f"Falha após {MAX_RETRIES} tentativas: {last_error}"}],
            }
        }


def retorno_ok(data) -> bool:
    """Indica se uma resposta da API tem status 'OK'."""
    return data.get("retorno", {}).get("status") == "OK"
