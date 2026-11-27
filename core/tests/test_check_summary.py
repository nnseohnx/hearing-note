"""결과 맨 위 '확인 필요' 요약: 쪽 알림만이 아니라 그림·수식·장식 그림의 '확인 필요'도 링크로 모은다.

NVDA 테스트(2026-11-26 프론트엔드)에서 그림의 '확인 필요'가 맨 위 요약에 빠져, 그림을 다 읽어야 경고를 찾을 수 있었다.
화면(frontend/src/utils/checks.ts)과 내려받기 HTML이 같은 규칙을 쓴다.
"""
from app.schemas.convert import ConvertResult
from app.services import export_html


def _fig(no, **extra):
    return {"no": no, "kind": "막대그래프", "summary": f"그림{no}", "detail": "설명", "data": [],
            "data_source": "none", **extra}


def _result(pages):
    r = {"lecture": "시험", "n_pages": len(pages), "n_tables": 0, "n_figures": 3, "n_formulas": 1, "pages": pages}
    return ConvertResult(**r).model_dump()


def _pages():
    return [
        {"number": 1, "title": "가", "figures": [_fig(1), _fig(2, warn=["12"])]},
        {"number": 2, "title": "나", "figures": [_fig(3, checks=["설명과 값 표가 다릅니다"])],
         "formulas": [{"no": 1, "source": "x", "latex": "x", "reading": "엑스", "mathml": "", "unknown": ["∮"],
                       "ok": True}],
         "notices": [{"level": "check", "message": "확인", "items": []}]},
    ]


def test_check_targets_count_figures_formulas_and_page_notices():
    targets = export_html._check_targets(_result(_pages()))
    assert targets == [
        {"href": "#f2", "label": "1쪽 그림 2"},
        {"href": "#p2", "label": "2쪽"},
        {"href": "#f3", "label": "2쪽 그림 3"},
        {"href": "#m1", "label": "2쪽 수식 1"},
    ]


def test_figure_warning_appears_in_top_summary_of_download_html():
    html = export_html.render(_result(_pages()), "Claude")
    top = html.split('<h1>', 1)[1].split('id="p1"', 1)[0]  # h1부터 첫 쪽 제목 전까지 = 맨 위 요약
    assert "확인 필요 4곳:" in top
    assert '<a href="#f2">1쪽 그림 2</a>' in top
    assert '<a href="#m1">2쪽 수식 1</a>' in top


def test_no_check_summary_when_nothing_needs_checking():
    html = export_html.render(_result([{"number": 1, "title": "가", "figures": [_fig(1)]}]), "Claude")
    assert "곳:</strong>" not in html


def test_formula_choices_failed_formula_and_decoration_are_counted_like_the_screen():
    # 화면 시험(frontend/tests/checks.test.ts)과 같은 경우: 변환 실패, 고르지 못한 뜻, 맥락으로 고른 뜻(세지 않음), 장식 그림
    choice = {"symbol": "|A|", "neutral": "절댓값 A",
              "candidates": [{"meaning": "원소 개수", "part": "A 의 원소 개수", "reading": "A 의 원소 개수"}], "evidence": "", "reason": ""}
    base = {"source": "x", "latex": "x", "reading": "엑스", "mathml": "", "unknown": []}
    pages = [{"number": 1, "title": "가", "formulas": [
        {"no": 1, **base, "ok": False},
        {"no": 2, **base, "ok": True, "choices": [{**choice, "chosen": None, "chosen_by": "neutral"}]},
        {"no": 3, **base, "ok": True, "choices": [{**choice, "chosen": 0, "chosen_by": "context"}]},
    ], "decorations": [{"no": 1, "kind": "사진", "summary": "로고", "img": "", "warn": ["3"]}]}]
    result = _result(pages)
    assert [t["href"] for t in export_html._check_targets(result)] == ["#m1", "#m2", "#d1"]
    html = export_html.render(result, "Claude")
    assert '<details class="deco" open>' in html       # 확인 필요가 있는 장식 목록은 펼쳐 둔다
    assert '<li id="d1">' in html                       # 맨 위 링크(#d1)가 가는 곳
