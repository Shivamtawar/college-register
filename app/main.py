import logging
import time

from fastapi import FastAPI, Request

from app.api.v1 import admin, events, registrations, users
from app.core.config import API_PREFIX, SEED_DATA
from app.core.errors import register_error_handlers
from app.storage.memory import MemoryStore
from app.storage.seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("fest.requests")


def create_app(seed_data: bool = SEED_DATA) -> FastAPI:
    app = FastAPI(title="College Fest Registration API", version="1.0.0")
    app.state.store = MemoryStore()
    if seed_data:
        seed(app.state.store)

    register_error_handlers(app)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        elapsed = (time.perf_counter() - started) * 1000
        log.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, elapsed)
        return response

    @app.get(f"{API_PREFIX}/health", tags=["system"])
    async def health():
        return {"status": "ok"}

    for module in (users, events, registrations, admin):
        app.include_router(module.router, prefix=API_PREFIX)
    return app


app = create_app()
