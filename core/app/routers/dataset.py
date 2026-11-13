"""AI Hub 차트 데이터 시범 주소: 목록, 차트 하나, 이미지, AI 설명 + 채점."""
import re

from fastapi import APIRouter
from fastapi.responses import FileResponse

from ..errors import ApiError
from ..schemas.dataset import (AiDescription, DatasetDescribe, DatasetDetail, DatasetGroup,
                               DatasetItem, DatasetList, DatasetListItem, DatasetNav, Score)
from ..services import aihub
from ..services import figure_describe as fd

router = APIRouter(prefix="/v1/dataset", tags=["차트 데이터 시범"])
CHART_ID = re.compile(r"[0-9]{1,12}")


def _find(cid: str) -> dict:
    if not CHART_ID.fullmatch(cid):
        raise ApiError(400, "INVALID_REQUEST", "차트 번호 형식이 올바르지 않습니다.")
    item = aihub.get(cid)
    if not item:
        raise ApiError(404, "NOT_FOUND", "차트를 찾지 못했습니다.")
    return item


@router.get("", response_model=DatasetList)
def dataset_list():
    items = aihub.load()
    groups: dict[str, list] = {}
    for it in items:
        groups.setdefault(it["kind"], []).append(DatasetListItem(**it))
    return DatasetList(total=len(items), provider=fd.provider_name(),
                       groups=[DatasetGroup(kind=k, items=v) for k, v in groups.items()])


@router.get("/{cid}", response_model=DatasetDetail)
def dataset_detail(cid: str):
    item = _find(cid)
    ids = [x["id"] for x in aihub.load()]
    i = ids.index(cid)
    nav = DatasetNav(prev=ids[i - 1] if i > 0 else None,
                     next=ids[i + 1] if i + 1 < len(ids) else None)
    return DatasetDetail(provider=fd.provider_name(), item=DatasetItem(**item), nav=nav)


@router.get("/{cid}/image")
def dataset_image(cid: str):
    return FileResponse(_find(cid)["img"])


@router.post("/{cid}/describe", response_model=DatasetDescribe)
def dataset_describe(cid: str):
    """AI가 차트 그림만 보고 설명을 만들고, 정답 값과 비교한다."""
    item = _find(cid)
    if fd._provider() is None:
        return DatasetDescribe(error="AI 키가 설정되지 않아 설명을 만들 수 없습니다. "
                                     "README의 '환경 변수'를 참고해 키를 넣어 주세요.")
    ctx = {"lecture": "(그래프만 보고 설명)", "cur": "(없음)", "prev": "(없음)", "next": "(없음)"}
    ai = AiDescription.model_validate(fd.describe(aihub.png_bytes(item["img"]), ctx, [], ""))
    said = f"{ai.summary} {ai.detail} {ai.data}"
    return DatasetDescribe(ai=ai, score=Score(**aihub.score(said, item)))
