"""전체 연결: PDF → 표·그림·수식 설명이 담긴 결과 데이터.

빠진 것은 빠졌다고 알린다. (조용히 넘어가지 않는다)
  - 규칙으로 거른 그림은 이유별 개수를 result["filtered"] 에
  - 오류가 나서 찾지 못한 것, 읽지 않은 수식 조각은 그 쪽의 page["notices"] 에
  - AI가 장식으로 판단한 그림은 버리지 않고 page["decorations"] 에 한 줄 설명으로
같은 그림이 다시 나오면 AI를 다시 부르지 않고 앞 설명을 다시 쓰며, figure["same_as"] 로 처음 나온 곳을 알린다.
"""
import base64
import hashlib
import re
from collections import defaultdict

from .pdf_extract import extract
from .table_describe import summarize
from .figure_describe import describe
from .math_describe import describe as describe_math
from .verify import check_data_source, consistency_checks, unsupported_numbers

FRAGMENT_MESSAGE = ("수식처럼 보이지만 잘린 조각이라 읽지 않은 줄이 있습니다. "
                    "수식편집기로 만든 수식이 조각나 뽑혔을 수 있으니 원본에서 확인해 주세요.")


def _ctx(pages, i, lecture):
    get = lambda j: pages[j].text[:700] if 0 <= j < len(pages) else "(없음)"
    return {"lecture": lecture, "cur": get(i), "prev": get(i - 1), "next": get(i + 1)}


def _png_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


def _describe_figure(f, p, pages, i, lecture) -> dict:
    """그림 하나를 설명하고, 원본과 대조한 결과(warn·data_source·checks)를 붙인다."""
    d = describe(f.png, _ctx(pages, i, lecture), f.inner_text, f.caption)
    # "그림 1. 요약" → "요약" (번호는 화면에서 따로 붙임)
    d["summary"] = re.sub(r"^\s*(그림|Figure|Fig\.)\s*\d+\s*[.:)]?\s*", "",
                          d.get("summary", ""), flags=re.I) or "설명 없음"
    said = f"{d.get('summary', '')} {d.get('detail', '')}"
    sources = (p.text, " ".join(f.inner_text))   # 원본: 쪽 글 + 그림 속 글자
    d["warn"] = unsupported_numbers(said, *sources)
    d["data_source"] = check_data_source(d.get("data_source"), d.get("data", []), *sources)
    d["checks"] = consistency_checks(d.get("kind", ""), said, d.get("data", []))
    return d


def run(pdf_path: str, lecture: str) -> dict:
    pages = extract(pdf_path)
    out_pages, n_tab, n_fig, n_math, n_deco = [], 0, 0, 0, 0
    filtered = defaultdict(set)   # 이유 → 서로 다른 그림 열쇠 (같은 로고가 50쪽에 나와도 1개)
    seen_figures: dict[str, tuple[dict, dict | None]] = {}   # 그림 지문 → (설명, 처음 나온 곳)
    for i, p in enumerate(pages):
        for reason, keys in p.filtered.items():
            filtered[reason] |= keys
        tables = []
        for t in p.tables:
            n_tab += 1
            info = summarize(t.rows, t.caption)
            tables.append({"no": n_tab, "rows": t.rows, **info})

        figures, decorations = [], []
        for f in p.figures:
            key = hashlib.sha256(f.png).hexdigest()
            if key in seen_figures:   # 앞에서 본 것과 똑같은 그림: AI를 다시 부르지 않는다
                d, first = seen_figures[key]
                d = dict(d)
            else:
                d, first = _describe_figure(f, p, pages, i, lecture), None
            if d.get("decorative"):
                n_deco += 1
                decorations.append({"no": n_deco, "kind": d.get("kind", "기타"),
                                    "summary": d.get("summary", ""), "img": _png_url(f.png)})
                seen_figures.setdefault(key, (d, None))
                continue
            n_fig += 1
            if first is None:
                seen_figures[key] = (d, {"page": p.number, "no": n_fig})
            figures.append({"no": n_fig, "caption": f.caption, "inner_text": f.inner_text,
                            "img": _png_url(f.png), **d, "same_as": first})

        formulas = []
        for m in p.formulas:
            n_math += 1
            formulas.append({"no": n_math, "source": m.source, **describe_math(m.latex)})

        notices = [{"level": "error", "message": e, "items": []} for e in p.errors]
        if p.fragments:
            notices.append({"level": "check", "message": FRAGMENT_MESSAGE, "items": p.fragments})

        if tables or figures or formulas or decorations or notices:
            out_pages.append({"number": p.number, "title": p.title, "tables": tables,
                              "figures": figures, "formulas": formulas,
                              "decorations": decorations, "notices": notices})

    return {"lecture": lecture, "pages": out_pages, "n_tables": n_tab, "n_figures": n_fig,
            "n_formulas": n_math, "n_decorations": n_deco, "n_pages": len(pages),
            "filtered": [{"reason": r, "count": len(k)}
                         for r, k in sorted(filtered.items(), key=lambda x: -len(x[1]))]}
