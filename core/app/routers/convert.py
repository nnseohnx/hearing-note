"""도구 실행 API: PDF 1개 → 표·그림·수식 설명이 담긴 결과.

주소만 정의한다. 계산은 services/convert_service.py 가 한다.
"""
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..schemas.convert import ConvertResult
from ..services.convert_service import convert_pdf

router = APIRouter(prefix="/tools/hearing-note", tags=["hearing-note"])


@router.post("/convert", response_model=ConvertResult)
async def convert(
    pdf: UploadFile = File(..., description="강의자료 PDF"),
    lecture: str = Form("강의자료", description="강의 제목"),
) -> ConvertResult:
    if not (pdf.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="PDF 파일만 올릴 수 있습니다.")
    data = await pdf.read()
    try:
        result = convert_pdf(data, lecture)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"PDF를 읽지 못했습니다. ({type(e).__name__})")
    return result
