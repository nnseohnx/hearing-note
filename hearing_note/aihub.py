"""AI Hub 「차트 이미지-텍스트 쌍 데이터」 읽기 + AI 설명 채점.

데이터 위치(셋 중 아무 곳이나): data/charts/, data/aihub/, 또는 저장소 맨 위 폴더
  목록.csv, 선형/, 원형/, 가로 막대형_일반 가로 막대형/, 세로 막대형_일반 세로 막대형/
각 차트는 C_Source_*.jpg(그림) + C_Label_*.json(정답: 제목, 축, 값, 설명문, 요약문) 한 쌍이다.
"""
import csv, json, pathlib, re
from functools import lru_cache

ROOT = pathlib.Path(__file__).resolve().parent.parent
CANDIDATES = [ROOT / "data" / "charts", ROOT / "data" / "aihub", ROOT]
TYPE_NAMES = {"선형": "꺾은선그래프", "원형": "원그래프",
              "가로 막대형_일반 가로 막대형": "가로 막대그래프", "세로 막대형_일반 세로 막대형": "세로 막대그래프"}
NUM = re.compile(r"\d+(?:[.,]\d+)*")


def base_dir():
    for d in CANDIDATES:
        if (d / "목록.csv").exists():
            return d
    return None


def _table(ann: dict) -> list[list[str]]:
    """정답 라벨의 축 이름·범례·값으로 표를 만든다. 첫 행은 머리글."""
    xs = ann.get("axis_label", {}).get("x_axis") or []
    data = ann.get("data_label") or []
    legend = ann.get("legend") or []
    unit = ann.get("unit") or ""
    if not data:
        return []
    series = legend if len(legend) == len(data) else [f"값{i + 1}" if len(data) > 1 else "값" for i in range(len(data))]
    if unit:
        series = [f"{s}({unit})" for s in series]
    first = ann.get("axis_title", {}).get("x_axis") or "항목"
    rows = [[first] + series]
    n = max(len(xs), max(len(d) for d in data))
    for i in range(n):
        label = xs[i] if i < len(xs) else f"{i + 1}번째"
        rows.append([label] + [d[i] if i < len(d) else "" for d in data])
    return rows


@lru_cache(maxsize=1)
def load() -> list[dict]:
    d = base_dir()
    if d is None:
        return []
    items = []
    with open(d / "목록.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            folder = d / r["유형"]
            img, lab = folder / r["이미지"], folder / r["라벨"]
            if not (img.exists() and lab.exists()):
                continue
            j = json.loads(lab.read_text(encoding="utf-8"))
            ann = (j.get("annotations") or [{}])[0]
            cid = str(j["image"][0]["id"])
            items.append({
                "id": cid, "folder": r["유형"], "kind": TYPE_NAMES.get(r["유형"], r["유형"]),
                "title": ann.get("title") or r.get("차트 제목", ""), "img": img,
                "category": j.get("metadata", {}).get("data_category", ""),
                "description": j.get("description", ""), "summary": j.get("summary", []),
                "table": _table(ann),
                "numbers": [n for row in (ann.get("data_label") or []) for n in row if NUM.search(n)],
            })
    return items


def get(cid: str):
    return next((x for x in load() if x["id"] == cid), None)


def png_bytes(path) -> bytes:
    import pymupdf
    return pymupdf.Pixmap(str(path)).tobytes("png")


def _norm(n: str) -> str:
    n = n.replace(",", "")
    return n.rstrip("0").rstrip(".") if "." in n else n


def score(ai_text: str, item: dict) -> dict:
    """간단 채점: 정답 값(숫자) 중 AI 설명에 나온 비율 + 정답에 없는 숫자."""
    said = {_norm(n) for n in NUM.findall(ai_text)}
    truth = [_norm(n) for n in item["numbers"]]
    hit = [n for n in truth if n in said]
    truth_all = {_norm(n) for n in NUM.findall(item["description"] + " " + item["title"])} | set(truth)
    extra = sorted({n for n in said if n not in truth_all})
    kind_ok = any(k in ai_text for k in [item["kind"].replace("그래프", ""), item["folder"].split("_")[0]])
    return {"value_recall": round(len(set(hit)) / len(set(truth)), 2) if truth else None,
            "found": sorted(set(hit)), "missed": sorted(set(truth) - set(hit)),
            "extra_numbers": extra, "kind_ok": kind_ok}
