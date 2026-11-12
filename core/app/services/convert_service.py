"""PDF 변환 Core 서비스.

실제 일(PDF 뽑기, 표 요약, 그림 설명, 수식 읽기, 숫자 검증)은 전부 hearing_note/ 안에 있다.
여기서는 업로드된 파일을 임시로 저장했다가 hearing_note.pipeline.run() 을 부르고,
끝나면 바로 지우는 일만 한다 (app.py 의 /convert 와 같은 방식 — 저작권 보호를 위해 원본을 남기지 않는다).
"""
import pathlib
import tempfile

from hearing_note.pipeline import run as run_pipeline


def convert_pdf(pdf_bytes: bytes, lecture: str) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(pdf_bytes)
        path = f.name
    try:
        return run_pipeline(path, lecture)
    finally:
        pathlib.Path(path).unlink(missing_ok=True)
