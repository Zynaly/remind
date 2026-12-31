import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from .core.errors import DomainError
from .db import ensure_tables

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(name: str) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        try:
            ensure_tables()
        except Exception:  # another service may be creating them at the same moment
            logging.getLogger(__name__).exception("Could not check the database tables")
        yield

    app = FastAPI(title=f"Mess Assistant - {name}", docs_url=None, redoc_url=None, openapi_url=None,
                  lifespan=lifespan)

    @app.exception_handler(DomainError)
    def domain_error(_: Request, exc: DomainError):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)

    @app.exception_handler(IntegrityError)
    def integrity_error(_: Request, exc: IntegrityError):
        return JSONResponse(
            {"detail": "Conflicts with existing data (duplicate name, or the record is in use)"},
            status_code=409)

    @app.get("/health")
    def health():
        return {"service": name, "status": "ok"}

    return app
