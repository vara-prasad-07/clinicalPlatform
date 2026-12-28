"""Vercel entry point. The local uvicorn command never imports this module."""

from threading import Lock
from fastapi import FastAPI, Request
from backend.api import create_app
from backend.demo import build_demo

# Delay the first build until a request arrives, including on hosts without lifespan events.
_lock = Lock()
_store = None


def demo_path():
    global _store
    with _lock:
        if _store is None:
            _store = build_demo()
        return _store[1]


app: FastAPI = create_app(demo_provider=demo_path)


@app.middleware("http")
async def resolve_rewrite(request: Request, call_next):
    # Some adapters preserve the incoming path, others pass the rewrite destination.
    if request.url.path.rstrip("/") in ("/api", "/api/index", ""):
        endpoint = request.query_params.get("endpoint")
        if endpoint in {"overview", "count", "compare", "checks"}:
            request.scope["path"] = f"/api/{endpoint}"
    return await call_next(request)
