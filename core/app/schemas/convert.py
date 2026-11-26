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
    """같은 그림(또는 같은 원본 이미지로 처음 설명한 그림)이 나온 곳."""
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
    # data 값을 얻은 방법 (코드가 원본과 대조해 정한다): label=원본 글자로 확인, estimate=AI 어림값,
    # image=글자 정보가 없는 이미지에서 AI가 읽어 옮긴 값(원본 글자로 확인 못함), none=값 없음
    data_source: Literal["label", "estimate", "image", "none"] = "none"
    evidence: list[Text] = []  # AI가 든 근거 문장 중 AI에게 준 글에서 실제로 찾은 것만
    evidence_dropped: int = 0  # AI가 근거라고 들었지만 그 글에서 찾지 못해 뺀 문장 수 (evidence_unfound 의 개수)
    evidence_unfound: list[Text] = []   # 그 뺀 문장들. 화면에 '참고'로 그대로 보여 준다 ('확인 필요'는 아니다)
    warn_sentences: list[Text] = []     # warn 숫자가 나온 설명 문장들. '확인 필요' 옆에 근거로 보여 준다
    missed_text: list[Text] = []        # 그림 속 글자 중 AI 설명에 빠진 것 (원본 글자 그대로). 설명 뒤에 덧붙여 보여 준다
    note: str | None = None
    warn: list[Text] = []      # 원본 글에서 찾지 못한 숫자 → 화면에 "확인 필요"
    checks: list[Text] = []    # 설명 글과 값 표가 서로 맞지 않는 점 → 화면에 "확인 필요"
    img: str = ""              # data:image/png;base64,...
    same_as: SameAs | None = None   # 앞에서 나온 그림과 똑같으면 처음 나온 곳 (설명은 그때 것을 다시 씀)
    # 같은 원본 이미지 위에 표시(화살표·강조 상자)를 더해 잘라 낸 그림이 달라졌으면, 그 원본으로 처음 설명한 그림
    based_on: SameAs | None = None
    changes: Text = ""         # based_on 그림과 달라진 점 (AI가 이 그림에서 보이는 것만). 없으면 빈 글자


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
    """그 쪽에서 빠졌거나 확인이 필요한 것. error=오류가 나서 처리하지 못함, check=확인 필요,
    limit=변환 시간 한도를 넘어 AI 없이 처리함 (이유와 할 일은 ConvertResult.ai_time_limit 에 한 번만)"""
    level: Literal["error", "check", "limit"]
    message: Text
    items: list[Text] = []     # 예: 읽지 않은 수식 조각의 원문


class FilterCount(BaseModel):
    """규칙으로 거른 그림의 이유와 개수(서로 다른 그림 수), 나온 쪽."""
    reason: Text
    count: int
    pages: list[int] = []


class FormulaCandidate(BaseModel):
    """뜻이 갈리는 자리의 후보 하나. 문장은 규칙 사전이 만든다(AI가 쓰지 않는다)."""
    meaning: Text = ""         # 뜻 이름 (예: "원소 개수")
    part: Text = ""            # 그 자리의 읽기 (예: "A 의 원소 개수")
    reading: Text = ""         # 이 후보로 읽은 수식 전체 (예: "A 의 원소 개수 이퀄 3")


class FormulaChoice(BaseModel):
    """수식에서 뜻이 갈리는 자리 하나와, 무엇을 누가 골랐는지."""
    symbol: Text = ""          # 뜻이 갈리는 기호 (예: "|A|", "≡")
    neutral: Text = ""         # 그 자리의 기본(중립) 읽기 (예: "절댓값 A")
    candidates: list[FormulaCandidate] = []
    chosen: int | None = None  # 고른 후보의 순서(0부터). 고르지 못했으면 null → reading 은 기본 읽기
    chosen_by: Literal["context", "neutral"] = "neutral"   # context=쪽 글을 보고 AI가 고름, neutral=고르지 못함
    evidence: Text = ""        # 고른 근거로 쪽 글에서 그대로 옮긴 구절 (쪽 글에 있는지 코드가 확인한 것만)
    reason: Text = ""          # 고르지 못한 이유 → 화면에 "확인 필요"와 함께


class FormulaItem(BaseModel):
    no: int
    source: Text = ""
    label: Text = ""           # 수식 바로 위에 적힌 이름 ('버블 정렬의 비교 횟수'). 없으면 빈 글자 → 제목에 넣는다
    latex: Text = ""
    reading: Text = ""         # 최종 읽기 (맥락으로 고른 후보가 있으면 반영된 것)
    mathml: str = ""           # 구조만 담는다. alttext 는 최종 읽기
    unknown: list[Text] = []
    ok: bool = True
    choices: list[FormulaChoice] = []   # 뜻이 갈리는 자리 (없으면 빈 목록)
    # rule=뜻이 갈리는 자리가 없어 규칙만으로 읽음, context=모든 자리를 맥락으로 고름, neutral=고르지 못한 자리가 있음(확인 필요)
    chosen_by: Literal["rule", "context", "neutral"] = "rule"


class GlossaryTerm(BaseModel):
    """스크린리더가 잘못 읽기 쉬운 약어·그리스 문자 하나의 읽는 법과 뜻."""
    term: Text
    reading: Text = ""         # 한글 읽는 법 (예: "알엔엔")
    meaning: Text = ""         # 짧은 뜻. 모르면 빈 글자
    # dict=사전, ai=AI가 강의 맥락으로 붙임, spell=글자를 하나씩 읽은 것(뜻 없음)
    source: Literal["dict", "ai", "spell"] = "dict"
    pages: list[int] = []      # 나온 쪽


class PageItem(BaseModel):
    number: int
    title: Text = ""
    terms: list[Text] = []     # 이 쪽에 나온 용어 (glossary 의 term)
    tables: list[TableItem] = []
    figures: list[FigureItem] = []
    formulas: list[FormulaItem] = []
    decorations: list[DecorationItem] = []
    notices: list[Notice] = []


class AiTimeLimit(BaseModel):
    """변환 시간 한도를 넘어 AI 없이 처리한 그림·수식이 있을 때: 이유와 할 일(message), 그런 쪽(pages)."""
    message: Text
    pages: list[int] = []


class ConvertResult(BaseModel):
    lecture: str
    n_pages: int
    n_tables: int
    n_figures: int
    n_formulas: int
    n_decorations: int = 0
    ai_time_limit: AiTimeLimit | None = None
    filtered: list[FilterCount] = []
    glossary: list[GlossaryTerm] = []     # 강의 전체의 용어 읽기 도우미 (처음 나온 순서)
    glossary_notice: str | None = None    # 용어 뜻을 AI로 찾지 못했을 때 그 이유
    pages: list[PageItem] = []
    # 오류 신고 메일을 받을 주소(환경변수 HEARING_NOTE_REPORT_EMAIL). 비어 있으면 받는 사람 없이 메일 창이 열린다
    report_to: str = ""


class ConvertResponse(BaseModel):
    job: str
    provider: str
    result: ConvertResult


class Provider(BaseModel):
    provider: str
    ai_enabled: bool
