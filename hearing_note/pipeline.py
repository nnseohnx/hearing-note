"""전체 연결: PDF → 표·그림·수식 설명이 담긴 결과 데이터.  [담당: 송은아]"""
import base64
import re
from .pdf_extract import extract
from .table_describe import summarize
from .figure_describe import describe
from .math_describe import describe as describe_math
from .verify import unsupported_numbers


def _ctx(pages, i, lecture):
    get = lambda j: pages[j].text[:700] if 0 <= j < len(pages) else "(없음)"
    return {"lecture": lecture, "cur": get(i), "prev": get(i - 1), "next": get(i + 1)}


def run(pdf_path: str, lecture: str) -> dict:
    pages = extract(pdf_path)
    out_pages, n_tab, n_fig, n_math = [], 0, 0, 0
    for i, p in enumerate(pages):
        tables = []
        for t in p.tables:
            n_tab += 1
            info = summarize(t.rows, t.caption)
            tables.append({"no": n_tab, "rows": t.rows, **info})

        figures = []
        for f in p.figures:
            d = describe(f.png, _ctx(pages, i, lecture), f.inner_text, f.caption)
            if d.get("decorative"):
                continue
            n_fig += 1
            # "그림 1. 요약" → "요약" (번호는 화면에서 따로 붙임)
            d["summary"] = re.sub(r"^\s*(그림|Figure|Fig\.)\s*\d+\s*[.:)]?\s*", "",
                                  d.get("summary", ""), flags=re.I) or "설명 없음"
            said = f"{d.get('summary', '')} {d.get('detail', '')}"
            d["warn"] = unsupported_numbers(said, p.text, " ".join(f.inner_text))
            figures.append({"no": n_fig, "caption": f.caption, "inner_text": f.inner_text,
                            "img": "data:image/png;base64," + base64.b64encode(f.png).decode(), **d})

        formulas = []
        for m in p.formulas:
            n_math += 1
            formulas.append({"no": n_math, "source": m.source, **describe_math(m.latex)})

        if tables or figures or formulas:
            out_pages.append({"number": p.number, "title": p.title, "tables": tables,
                              "figures": figures, "formulas": formulas})

    return {"lecture": lecture, "pages": out_pages, "n_tables": n_tab, "n_figures": n_fig,
            "n_formulas": n_math, "n_pages": len(pages)}
