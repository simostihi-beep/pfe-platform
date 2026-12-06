"""Middleware HTTP : request_id et log d'accès structuré."""

import logging
import time

from fastapi import Request

from app.core.logging import new_request_id, request_id_ctx

logger = logging.getLogger("app.access")

# Sondes appelées en boucle (Docker, Prometheus) : journalisées en DEBUG seulement
QUIET_PATHS = {"/health", "/ready", "/metrics"}


async def request_context_middleware(request: Request, call_next):
    request_id = new_request_id(request.headers.get("X-Request-ID"))
    token = request_id_ctx.set(request_id)
    start = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        if request.url.path in QUIET_PATHS and status_code < 500:
            level = logging.DEBUG
        elif status_code >= 500:
            level = logging.ERROR
        elif status_code >= 400:
            level = logging.WARNING
        else:
            level = logging.INFO
        logger.log(
            level,
            "%s %s %s",
            request.method,
            request.url.path,
            status_code,
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else None,
            },
        )
        request_id_ctx.reset(token)
