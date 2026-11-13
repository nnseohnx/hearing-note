"""오류 응답을 한 가지 모양으로 맞춘다: HTTP 상태 + {"code": ..., "message": ...}

Backend가 이 code와 message를 그대로 받아 화면에 전달한다. (API_SPEC.md 4장, 5장)
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("hearing_note")


class ApiError(Exception):
    """우리가 일부러 내는 오류. 예: ApiError(404, "NOT_FOUND", "결과 파일이 없습니다.")"""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _body(code: str, message: str) -> dict:
    return {"code": code, "message": message}


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, e: ApiError):
        return JSONResponse(_body(e.code, e.message), status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def _bad_request(request: Request, e: RequestValidationError):
        return JSONResponse(_body("INVALID_REQUEST", "요청 형식이 올바르지 않습니다."), status_code=400)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, e: StarletteHTTPException):
        if e.status_code == 404:
            return JSONResponse(_body("NOT_FOUND", "요청한 주소를 찾지 못했습니다."), status_code=404)
        return JSONResponse(_body("INVALID_REQUEST", "처리할 수 없는 요청입니다."), status_code=e.status_code)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, e: Exception):
        # 자세한 내용은 서버 기록에만 남기고, 밖으로는 일반적인 안내만 보낸다.
        log.exception("처리 중 예상하지 못한 오류")
        return JSONResponse(_body("INTERNAL_ERROR", "처리 중 오류가 발생했습니다."), status_code=500)
