import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from .core.errors import DomainError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(name: str) -> FastAPI:
    app = FastAPI(title=f"Mess Assistant - {name}", docs_url=None, redoc_url=None, openapi_url=None)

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
