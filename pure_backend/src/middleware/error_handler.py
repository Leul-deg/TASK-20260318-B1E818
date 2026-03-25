import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


def error_response(code: int, msg: str, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=code,
        content={
            "code": code,
            "msg": msg,
            "detail": detail,
        },
    )


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except HTTPException as exc:
            return error_response(
                code=exc.status_code,
                msg="HTTP_ERROR",
                detail=str(exc.detail),
            )
        except Exception:
            logger.exception("Unhandled server error", extra={"path": request.url.path})
            return error_response(
                code=500,
                msg="INTERNAL_SERVER_ERROR",
                detail="An unexpected error occurred.",
            )


def add_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        return error_response(
            code=exc.status_code,
            msg="HTTP_ERROR",
            detail=str(exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_exception_handler(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        detail = "; ".join(
            [
                f"{' -> '.join(map(str, error['loc']))}: {error['msg']}"
                for error in exc.errors()
            ]
        )
        return error_response(
            code=422,
            msg="VALIDATION_ERROR",
            detail=detail,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error", exc_info=exc)
        return error_response(
            code=500,
            msg="INTERNAL_SERVER_ERROR",
            detail="An unexpected error occurred.",
        )
