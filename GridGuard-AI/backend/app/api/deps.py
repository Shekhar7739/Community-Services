"""Shared API response helpers."""
from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse


def ok(data: Any, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    response: dict[str, Any] = {"status": "success", "data": data}
    if meta:
        response["meta"] = meta
    return response


def fail(message: str, status_code: int = 400, details: Any = None) -> JSONResponse:
    payload: dict[str, Any] = {"status": "error", "error": {"message": message}}
    if details is not None:
        payload["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=payload)
