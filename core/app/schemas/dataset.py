"""AI Hub 차트 데이터 시범 화면의 응답 모양(스키마). API_SPEC.md 3.1과 같아야 한다."""
from pydantic import BaseModel

from .convert import Grid, Text


class DatasetListItem(BaseModel):
    id: str
    title: Text = ""
    category: Text = ""


class DatasetGroup(BaseModel):
    kind: str
    items: list[DatasetListItem]


class DatasetList(BaseModel):
    total: int
    provider: str
    groups: list[DatasetGroup]


class DatasetItem(BaseModel):
    id: str
    kind: str
    title: Text = ""
    category: Text = ""
    description: Text = ""
    summary: list[Text] = []
    table: Grid = []


class DatasetNav(BaseModel):
    prev: str | None = None
    next: str | None = None


class DatasetDetail(BaseModel):
    provider: str
    item: DatasetItem
    nav: DatasetNav


class AiDescription(BaseModel):
    kind: Text = "기타"
    summary: Text = ""
    detail: Text = ""
    data: Grid = []
    note: str | None = None


class Score(BaseModel):
    value_recall: float | None = None   # 정답 값 중 AI가 맞힌 비율(0~1). 정답 값이 없으면 None
    kind_ok: bool = False
    found: list[str] = []
    missed: list[str] = []
    extra_numbers: list[str] = []       # 정답에 없는 숫자 → 화면에 "확인 필요"


class DatasetDescribe(BaseModel):
    error: str | None = None
    ai: AiDescription | None = None
    score: Score | None = None
