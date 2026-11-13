"""들리는 강의노트 Core (FastAPI)

실행:  poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000
확인:  http://127.0.0.1:8000/health   (API 설명서는 /docs)

Core는 Backend만 부른다. 브라우저(Frontend)가 직접 부르지 않는다.
"""
from fastapi import FastAPI

from . import config  # noqa: F401  (.env 를 먼저 읽기 위해 가장 먼저 불러온다)
from . import errors
from .routers import convert, dataset

app = FastAPI(title="들리는 강의노트 Core", version="1.0.0",
              description="강의자료 PDF의 표·그림·수식을 스크린리더용 설명으로 바꾼다.")
errors.install(app)
app.include_router(convert.router)
app.include_router(dataset.router)


@app.get("/health", tags=["상태"])
def health():
    return {"status": "ok"}
