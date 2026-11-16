"""빠진 것을 결과에 알리는지 확인하는 시험. 실행(core 폴더에서): poetry run pytest tests/test_report.py

원칙: 자동 처리에서 빠진 것은 빠졌다고, 실패한 것은 실패했다고 결과에 남긴다. 조용히 넘어가지 않는다.
  - 규칙으로 거른 그림(배경·로고, 늘려 붙인 무늬, 글상자)은 개수를 알린다       → result["filtered"]
  - 표·그림 찾기 중 오류가 난 쪽은 오류로 알린다                                → page["notices"] level=error
  - 수식처럼 보이지만 조각이라 읽지 않은 줄은 원문과 함께 '확인 필요'로 알린다  → page["notices"] level=check
  - AI가 장식으로 판단한 그림은 버리지 않고 한 줄 설명으로 목록에 남긴다       → page["decorations"]
  - 같은 그림이 다시 나오면 AI를 다시 부르지 않고 앞 설명을 다시 쓰며 알린다   → figure["same_as"]
실제 강의자료 PDF는 저장소에 없으므로, pymupdf로 작은 PDF를 만들어 쓴다. AI는 가짜 응답으로 대신한다(요금 없음).
"""
import json

import pymupdf
import pytest

from app.schemas.convert import ConvertResult
from app.services import export_html, math_describe
from app.services.pdf_extract import extract
from app.services.pipeline import run
from tests.test_pdf_extract import KOREAN, _image, _save, _write_scripts


def _fake_claude(monkeypatch, decorative=False):
    """가짜 Claude. 부른 횟수를 센다."""
    import app.services.figure_describe as fd
    calls = []

    def answer(png, prompt):
        calls.append(prompt)
        return json.dumps({"seen": [], "decorative": decorative, "kind": "사진",
                           "summary": f"설명 {len(calls)}", "detail": f"자세한 설명 {len(calls)}.",
                           "data": [], "data_source": "none", "evidence": []}, ensure_ascii=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", answer)
    return calls


def _deck(tmp_path, pages: int, put: dict) -> str:
    """pages 쪽짜리 PDF. put = {쪽 번호(0부터): [(rect, png), ...]}"""
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽 제목", fontsize=24, fontname=KOREAN)
        for rect, png in put.get(i, []):
            page.insert_image(pymupdf.Rect(rect), stream=png)
    return _save(doc, tmp_path)


# ---------------------------------------------------------------- D) 같은 그림은 한 번만 설명

def test_repeated_figure_is_described_once(tmp_path, monkeypatch):
    calls = _fake_claude(monkeypatch)
    chart, other = _image(400, 280, seed=3), _image(300, 200, seed=7)
    pdf = _deck(tmp_path, 6, {0: [((280, 150, 680, 430), chart)],
                              2: [((280, 150, 680, 430), chart)],
                              4: [((100, 150, 400, 350), other)]})
    r = run(pdf, "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert len(calls) == 2                       # 같은 그림은 AI를 한 번만 부른다
    assert [f["no"] for f in figs] == [1, 2, 3]  # 그래도 그림 자리는 모두 남는다
    assert figs[0].get("same_as") is None
    assert figs[1]["same_as"] == {"page": 1, "no": 1}
    assert figs[1]["detail"] == figs[0]["detail"]   # 앞 설명 전체를 그 자리에서 다시 들을 수 있다
    assert figs[2].get("same_as") is None
    ConvertResult.model_validate(r)


# ---------------------------------------------------------------- C) 장식 그림은 버리지 않고 목록에

def test_decorative_figure_is_listed_not_dropped(tmp_path, monkeypatch):
    _fake_claude(monkeypatch, decorative=True)
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    r = run(pdf, "t")
    assert r["n_figures"] == 0 and r["n_decorations"] == 1
    page = r["pages"][0]
    assert page["figures"] == []
    deco = page["decorations"][0]
    assert deco["no"] == 1 and deco["summary"] == "설명 1" and deco["img"].startswith("data:image/png")
    ConvertResult.model_validate(r)


# ---------------------------------------------------------------- B) 거른 것·오류·조각을 알린다

def test_filtered_images_are_counted(tmp_path):
    """규칙으로 거른 그림을 이유별로 센다. (배경·로고, 늘려 붙인 무늬, 글상자)"""
    logo = _image(160, 160, seed=1)
    doc = pymupdf.open()
    for i in range(4):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽", fontsize=24, fontname=KOREAN)
        page.insert_image(pymupdf.Rect(820, 20, 940, 140), stream=logo)              # 반복 로고
    doc[0].insert_image(pymupdf.Rect(314, 154, 712, 258), stream=_image(2, 2))      # 늘려 붙인 무늬
    box = pymupdf.Rect(550, 220, 930, 420)
    doc[1].draw_rect(box, color=(0.3, 0.3, 0.3), fill=(0.97, 0.97, 0.97), width=1)  # 글상자
    for k in range(5):
        doc[1].insert_text((565, 250 + k * 34), "글상자 안의 설명 문장입니다 열", fontsize=15, fontname=KOREAN)
    pdf = _save(doc, tmp_path)

    pages = extract(pdf)
    assert {k: len(v) for k, v in pages[0].filtered.items()} == {"여러 쪽에 반복되는 배경·로고": 1,
                                                                 "몇 픽셀짜리 무늬를 늘려 붙인 것": 1}
    assert {k: len(v) for k, v in pages[1].filtered.items()} == {"여러 쪽에 반복되는 배경·로고": 1,
                                                                 "글을 두른 글상자": 1}

    # 문서 전체에서는 '서로 다른 이미지' 수로 센다: 같은 로고가 4쪽에 나와도 1개 (글자 효과 무늬가 수천 번 깔려도 몇 개)
    r = run(pdf, "t")
    assert {f["reason"]: f["count"] for f in r["filtered"]} == {
        "여러 쪽에 반복되는 배경·로고": 1, "몇 픽셀짜리 무늬를 늘려 붙인 것": 1, "글을 두른 글상자": 1}
    ConvertResult.model_validate(r)


def test_same_small_pattern_many_times_counts_once(tmp_path):
    """글자마다 깔린 같은 무늬 이미지(2×2 픽셀)는 몇 번 나와도 한 개로 센다. 작은 이미지보다 먼저 '무늬'로 본다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    pattern = _image(2, 2)
    for k in range(10):
        page.insert_image(pymupdf.Rect(60 + k * 40, 100, 90 + k * 40, 130), stream=pattern)   # 작고(30pt) 무늬
    r = run(_save(doc, tmp_path), "t")
    assert {f["reason"]: f["count"] for f in r["filtered"]} == {"몇 픽셀짜리 무늬를 늘려 붙인 것": 1}


def test_detection_error_is_reported(tmp_path, monkeypatch):
    """표 찾기 중 오류가 나면 그 쪽을 조용히 넘기지 않고 오류로 알린다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def boom(self, *args, **kwargs):
        raise RuntimeError("broken")
    monkeypatch.setattr(pymupdf.Page, "find_tables", boom)
    pdf = _deck(tmp_path, 2, {})
    pages = extract(pdf)
    assert pages[0].errors == ["표를 찾는 중에 오류가 나서 이 쪽의 표를 찾지 못했습니다."]

    r = run(pdf, "t")
    assert [p["number"] for p in r["pages"]] == [1, 2]   # 다른 것이 없어도 오류가 난 쪽은 결과에 나온다
    notice = r["pages"][0]["notices"][0]
    assert notice["level"] == "error" and "표를 찾지 못했습니다" in notice["message"]
    ConvertResult.model_validate(r)


def test_formula_fragment_is_reported(tmp_path, monkeypatch):
    """수식처럼 보이지만 조각이라 읽지 않은 줄은 원문과 함께 '확인 필요'로 남긴다. 단위(m²)는 알리지 않는다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _write_scripts(page, [("(Δt", "base")], base=120)
    _write_scripts(page, [("/m", "base"), ("2", "sup"), (".", "base")], base=200)
    _write_scripts(page, [("x + y = 3", "base")], base=280)
    pdf = _save(doc, tmp_path)

    p = extract(pdf)[0]
    assert [f.source for f in p.formulas] == ["x + y = 3"]
    assert p.fragments == ["(Δt"]

    r = run(pdf, "t")
    notice = r["pages"][0]["notices"][0]
    assert notice["level"] == "check" and notice["items"] == ["(Δt"]
    ConvertResult.model_validate(r)


@pytest.mark.parametrize("line,fragment", [
    ("(Δ𝑡", True),
    ("Δ𝑡^{= (𝑏−𝑑)𝑁𝑡}", True),
    ("+ ^{=}", True),
    ("′ x", True),
    ("/m².", False),      # 단위 조각은 수식이 아니다
    (": 1 m²", False),
    ("x + y = 3", False),  # 진짜 수식
    ("개체군 크기를 비교한다", False),
])
def test_formula_fragment_rule(line, fragment):
    assert math_describe.formula_fragment(line) is fragment


# ---------------------------------------------------------------- 내려받기 HTML

def test_download_html_shows_notices():
    r = {"lecture": "강의", "n_pages": 3, "n_tables": 0, "n_figures": 2, "n_formulas": 0, "n_decorations": 1,
         "filtered": [{"reason": "여러 쪽에 반복되는 배경·로고", "count": 4}],
         "pages": [
             {"number": 1, "title": "가", "tables": [], "formulas": [], "notices": [], "decorations": [],
              "figures": [{"no": 1, "kind": "사진", "summary": "첫 설명", "detail": "자세히", "img": "data:,"}]},
             {"number": 2, "title": "나", "tables": [], "formulas": [], "figures": [
                 {"no": 2, "kind": "사진", "summary": "첫 설명", "detail": "자세히", "img": "data:,",
                  "same_as": {"page": 1, "no": 1}}],
              "decorations": [{"no": 1, "kind": "사진", "summary": "공장 사진", "img": "data:,"}],
              "notices": [{"level": "error", "message": "표를 찾지 못했습니다.", "items": []},
                          {"level": "check", "message": "읽지 않은 수식 조각", "items": ["(Δt"]}]},
         ]}
    html = export_html.render(ConvertResult.model_validate(r).model_dump(), "AI 없음")
    assert "1쪽 그림 1과 같은 그림입니다" in html and 'href="#f1"' in html
    assert "장식으로 본 그림 1개" in html and "공장 사진" in html
    assert "처리하지 못함" in html and "표를 찾지 못했습니다." in html
    assert "(Δt" in html and "확인 필요" in html
    assert "여러 쪽에 반복되는 배경·로고 4개" in html
    deco_block = html.split("2쪽에서 장식으로 본 그림 1개")[1].split("</section>")[0]
    assert "<h3" not in deco_block   # 장식 그림은 제목(h3)으로 만들지 않는다 (제목 이동이 내용 그림에만 걸리게)
    assert 'href="#p2"' in html.split("처리하지 못한 곳이 있습니다")[1].split("</p>")[0]   # 맨 위에서 그 쪽으로 이동
