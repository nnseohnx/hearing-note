"""요청·응답 모양 (Pydantic v2).

계산은 하지 않는다 — hearing_note/pipeline.py 가 돌려주는 dict 모양을 그대로 옮겨 적은 것뿐이다.
필드를 바꾸면 hearing_note/pipeline.py 와 API_SPEC.md 도 같이 고쳐야 한다.
"""
from pydantic import BaseModel, Field


class TableResult(BaseModel):
    no: int
    rows: list[list[str]]
    row_header: bool
    title: str
    summary: str
    sentences: list[str]


class FigureResult(BaseModel):
    no: int
    caption: str
    inner_text: list[str]
    img: str  # data:image/png;base64,... (원본 그림)
    decorative: bool
    kind: str
    summary: str
    detail: str
    data: list[list[str]] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    warn: list[str] = Field(default_factory=list)  # 원본 글에 없는 숫자 (확인 필요)
    note: str | None = None


class FormulaResult(BaseModel):
    no: int
    source: str
    latex: str
    reading: str
    mathml: str
    unknown: list[str] = Field(default_factory=list)
    ok: bool
    error: str | None = None


class PageResult(BaseModel):
    number: int
    title: str
    tables: list[TableResult] = Field(default_factory=list)
    figures: list[FigureResult] = Field(default_factory=list)
    formulas: list[FormulaResult] = Field(default_factory=list)


class ConvertResult(BaseModel):
    lecture: str
    pages: list[PageResult] = Field(default_factory=list)
    n_tables: int
    n_figures: int
    n_formulas: int
    n_pages: int
