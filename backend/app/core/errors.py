"""统一业务错误与异常处理，响应结构与 docs/API.md 1.6 一致。"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("worldforge")


class AppError(Exception):
    """可预期的业务错误，由全局处理器转换为统一错误响应。"""

    def __init__(self, status_code: int, code: str, message: str, details=None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []
        super().__init__(message)


def error_response(status_code: int, code: str, message: str, details=None) -> JSONResponse:
    payload = {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
        }
    }
    return JSONResponse(status_code=status_code, content=payload)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        return error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError):
        details = []
        for item in exc.errors():
            location = [str(part) for part in item.get("loc", []) if part != "body"]
            details.append(
                {
                    "field": ".".join(location) or "body",
                    "message": item.get("msg", "字段校验失败"),
                }
            )
        return error_response(422, "VALIDATION_ERROR", "请求参数不合法", details)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception):
        logger.exception("未处理的服务端错误", exc_info=exc)
        return error_response(500, "INTERNAL_ERROR", "服务端发生未预期错误")
