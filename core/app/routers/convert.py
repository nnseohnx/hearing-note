"""PDF 변환 주소. 여기서는 주소만 정의하고, 실제 일은 services가 한다."""
import logging
import re
import tempfile
import uuid
import pathlib

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse

from .. import config
from ..errors import ApiError
from ..schemas.convert import ConvertResponse, ConvertResult, Provider
from ..services import export_html, figure_describe
from ..services.pipeline import ai_budget_for, lecture_title, run

log = logging.getLogger("hearing_note")
router = APIRouter(prefix="/v1", tags=["변환"])
JOB = re.compile(r"[0-9a-f]{10}")
CHUNK = 1024 * 1024


@router.get("/provider", response_model=Provider)
def provider():
    """지금 그림 설명에 쓰는 방식(Claude / AI 없음)."""
    return Provider(provider=figure_describe.provider_name(),
                    ai_enabled=figure_describe._provider() is not None)


def _save_upload(pdf: UploadFile, folder: str) -> pathlib.Path:
    """올라온 파일을 임시 폴더에 저장한다. 한도를 넘으면 바로 멈춘다."""
    path = pathlib.Path(folder) / "upload.pdf"
    limit, size = config.max_upload_bytes(), 0
    with open(path, "wb") as out:
        while chunk := pdf.file.read(CHUNK):
            size += len(chunk)
            if size > limit:
                raise ApiError(413, "FILE_TOO_LARGE", "파일이 너무 큽니다. 250MB 이하의 PDF를 올려 주세요.")
            out.write(chunk)
    return path


@router.post("/convert", response_model=ConvertResponse)
def convert(pdf: UploadFile | None = File(None), lecture: str = Form("")):
    """PDF를 받아 표·그림·수식 설명을 만든다. 그래프가 많으면 1~2분 걸릴 수 있다."""
    if pdf is None or not (pdf.filename or "").lower().endswith(".pdf"):
        raise ApiError(400, "INVALID_REQUEST", "PDF 파일을 선택해 주세요.")
    lecture = lecture_title(lecture, pdf.filename or "")   # 비워 두면 파일 이름
    job = uuid.uuid4().hex[:10]

    # 저작권 보호: 원본 PDF는 임시 폴더에만 두고, 변환이 끝나면 폴더째 지운다.
    raw = None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = _save_upload(pdf, folder)
        try:
            # Backend가 기다리는 시간 안에 끝나도록 AI 시간 한도를 정한다
            raw = run(str(path), lecture, ai_budget_for(config.core_timeout_seconds()))
        except Exception as e:
            log.warning("PDF 변환 실패: %s", type(e).__name__)
    # 오류 응답은 임시 폴더를 지운 뒤에 보낸다.
    # (오류가 살아 있는 동안에는 윈도우가 PDF 파일을 잠가서 지우지 못하기 때문)
    if raw is None:
        raise ApiError(422, "PDF_READ_FAILED", "PDF를 읽지 못했습니다. 글자를 선택할 수 있는 PDF인지 확인해 주세요.")

    raw["report_to"] = config.report_email()   # 화면과 내려받기 HTML의 오류 신고 링크가 같은 주소로 가게
    result = ConvertResult.model_validate(raw)
    name = figure_describe.provider_name()
    html = export_html.render(result.model_dump(), name)
    folder = config.output_dir()
    export_html.remove_old_results(folder)   # 하루가 지난 결과 HTML은 지운다 (강의자료 내용을 오래 남기지 않게)
    (folder / f"{job}.html").write_text(html, encoding="utf-8")
    return ConvertResponse(job=job, provider=name, result=result)


@router.get("/results/{job}/html")
def result_html(job: str):
    """변환 결과를 HTML 파일 하나로 내려받는다."""
    if not JOB.fullmatch(job):
        raise ApiError(400, "INVALID_REQUEST", "결과 번호 형식이 올바르지 않습니다.")
    path = config.output_dir() / f"{job}.html"
    if not path.exists():
        raise ApiError(404, "NOT_FOUND", "결과 파일이 없습니다. 결과는 하루가 지나면 지워지니 다시 변환해 주세요.")
    return FileResponse(path, media_type="text/html; charset=utf-8", filename="들리는강의노트_결과.html")
