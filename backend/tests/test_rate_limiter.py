# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later

"""
EN: Tests that rate limiting works on Python versions without asyncio.iscoroutinefunction (3.16 and later).
JA: asyncio.iscoroutinefunction のない Python（3.16 以降）でも、レート制限が動くことを検証する。
"""

import asyncio
import warnings

from core.rate_limiter import limiter
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded


def test_limits_without_the_function_removed_from_asyncio(monkeypatch):
    monkeypatch.delattr(asyncio, "iscoroutinefunction", raising=False)
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)

        @app.get("/async")
        @limiter.limit("2/minute")
        async def limited_async(request: Request):
            return "async"

        @app.get("/sync")
        @limiter.limit("2/minute")
        def limited_sync(request: Request):
            return "sync"

    client = TestClient(app)
    for path in ("/async", "/sync"):
        assert [client.get(path).status_code for _ in range(3)] == [200, 200, 429]
