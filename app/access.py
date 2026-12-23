import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app import gate

_hits: dict[str, deque[float]] = defaultdict(deque)


def require_session(request: Request) -> None:
    try:
        ok = gate.session_valid(request)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, "O banco de dados ainda não está disponível.") from exc
    if not ok:
        raise HTTPException(401, "Digite a senha para usar este app.")


def limit(bucket: str, *, max_calls: int, window_seconds: int) -> None:
    now = time.monotonic()
    hits = _hits[bucket]
    while hits and now - hits[0] > window_seconds:
        hits.popleft()
    if len(hits) >= max_calls:
        raise HTTPException(429, "Espere um pouco antes de repetir esta ação.")
    hits.append(now)
