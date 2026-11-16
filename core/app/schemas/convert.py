"""PDF 변환 결과의 모양(스키마). API_SPEC.md 3.1과 같아야 한다.

필드를 추가·삭제하면 API_SPEC.md, frontend/src/types, 내려받기용 templates/result.html 도 같이 고친다.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator


def _to_text(value) -> str:
    """AI가 숫자(10)나 빈 값(None)을 줄 때도 글자("10", "")로 통일한다."""
    return "" if value is None else str(value)


Text = Annotated[str, BeforeValidator(_to_text)]
Grid = list[list[Text]]   # 표: 첫 행은 머리글


class TableItem(BaseModel):
    no: int
    title: Text = ""
    summary: Text = ""
    row_header: bool = False
    is_large: bool = False
    sentences: list[Text] = []
    rows: Grid = []


class SameAs(BaseModel):
    """같은 그림이 처음 나온 곳."""
    page: int
    no: int


class FigureItem(BaseModel):
    no: int
    kind: Text = "기타"
    summary: Text = ""
    detail: Text = ""
    caption: Text = ""
    inner_text: list[Text] = []
    data: Grid = []
    # data 값을 얻은 방법 (코드가 원본과 대조해 정한다): label=원본 글자로 확인, estimate=AI 어림값, none=값 없음
    data_source: Literal["label", "estimate", "none"] = "none"
    evidence: list[Text] = []
    note: str | None = None
    warn: list[Text] = []      # 원본 글에서 찾지 못한 숫자 → 화면에 "확인 필요"
    checks: list[Text] = []    # 설명 글과 값 표가 서로 맞지 않는 점 → 화면에 "확인 필요"
    img: str = ""              # data:image/png;base64,...
    same_as: SameAs | None = None   # 앞에서 나온 그림과 똑같으면 처음 나온 곳 (설명은 그때 것을 다시 씀)


class DecorationItem(BaseModel):
    """AI가 장식(로고·배경·꾸밈 사진)으로 판단한 그림. 버리지 않고 한 줄 설명으로 남긴다."""
    no: int
    kind: Text = "기타"
    summary: Text = ""
    detail: Text = ""          # AI의 자세한 설명 (장식 판단이 틀렸을 때를 위해 버리지 않는다)
    warn: list[Text] = []      # 원본 글에서 찾지 못한 숫자 → 화면에 "확인 필요"
    same_as: SameAs | None = None   # 앞에서 나온 장식 그림과 똑같으면 처음 나온 곳 (no 는 장식 그림 번호)
    img: str = ""              # 같은 장식 그림이 다시 나오면 빈 글자 (이미지를 다시 싣지 않음)


class Notice(BaseModel):
    """그 쪽에서 빠졌거나 확인이 필요한 것. error=오류가 나서 처리하지 못함, check=확인 필요"""
    level: Literal["error", "check"]
    message: Text
    items: list[Text] = []     # 예: 읽지 않은 수식 조각의 원문


class FilterCount(BaseModel):
    """규칙으로 거른 그림의 이유와 개수(서로 다른 그림 수), 나온 쪽."""
    reason: Text
    count: int
    pages: list[int] = []


class FormulaItem(BaseModel):
    no: int
    source: Text = ""
    latex: Text = ""
    reading: Text = ""
    mathml: str = ""
    unknown: list[Text] = []
    ok: bool = True


class PageItem(BaseModel):
    number: int
    title: Text = ""
    tables: list[TableItem] = []
    figures: list[FigureItem] = []
    formulas: list[FormulaItem] = []
    decorations: list[DecorationItem] = []
    notices: list[Notice] = []


class ConvertResult(BaseModel):
    lecture: str
    n_pages: int
    n_tables: int
    n_figures: int
    n_formulas: int
    n_decorations: int = 0
    filtered: list[FilterCount] = []
    pages: list[PageItem] = []


class ConvertResponse(BaseModel):
    job: str
    provider: str
    result: ConvertResult


class Provider(BaseModel):
    provider: str
    ai_enabled: bool
