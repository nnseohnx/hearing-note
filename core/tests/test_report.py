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
    assert len(pages[0].errors) == 1 and "표를 찾지 못했습니다" in pages[0].errors[0]
    assert "원본 PDF의 이 쪽을 직접 확인해 주세요" in pages[0].errors[0]   # 할 수 있는 일을 말한다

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
    ("× 10³", False),      # 그래프 축의 배율 표시는 수식 조각이 아니다
    ("= 3x + 2", True),    # 왼쪽이 잘린 식: 조용히 버리지 않고 조각으로 알린다
    ("= “", False),        # 등호 뒤에 글자·숫자가 없으면 조각이 아니라 잡음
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


def test_download_html_shows_time_limit_once():
    """시간 한도는 맨 위에 이유와 할 일을 한 번만, 쪽에는 'AI 설명 없음'으로 짧게. '처리하지 못한 곳'(오류)에 넣지 않는다."""
    r = {"lecture": "강의", "n_pages": 2, "n_tables": 0, "n_figures": 1, "n_formulas": 0,
         "ai_time_limit": {"message": "변환 시간 한도(5분 50초)를 넘어 … 나누어 올리면 …", "pages": [2]},
         "pages": [{"number": 2, "title": "나", "figures": [{"no": 1, "summary": "그래프 또는 그림", "img": "data:,"}],
                    "notices": [{"level": "limit", "message": "그림 1: 변환 시간 한도를 넘어 AI 설명 없이 …"}]}]}
    html = export_html.render(ConvertResult.model_validate(r).model_dump(), "Claude")
    assert html.count("변환 시간 한도(5분 50초)") == 1
    assert "AI 설명 없음:</strong> 그림 1:" in html and 'href="#p2"' in html
    assert "처리하지 못한 곳이 있습니다" not in html and "처리하지 못함" not in html


def test_download_html_report_mail_and_particles():
    """오류 신고 메일에는 '틀린 곳:' 칸과 화면에 나온 내용을 미리 적는다. 받는 주소가 없으면 맨 위에 한 번 알린다.
    숫자 목록 뒤에 '은(는)'처럼 조사 두 가지를 다 붙이지 않는다 (듣기 어렵다)."""
    from urllib.parse import quote
    r = {"lecture": "강의", "n_pages": 1, "n_tables": 0, "n_figures": 1, "n_formulas": 0,
         "pages": [{"number": 1, "title": "가", "figures": [
             {"no": 1, "summary": "히드라 개체 수 그래프", "img": "data:,", "warn": ["20", "17"], "data_source": "estimate"}]}]}
    html = export_html.render(ConvertResult.model_validate(r).model_dump(), "Claude")
    assert "&amp;body=" + quote("틀린 곳: \n\n화면에 나온 내용: 히드라 개체 수 그래프") in html
    assert "받는 사람 칸이 빈 메일이 열립니다" in html
    assert "찾지 못한 숫자가 설명에 있습니다: 20, 17." in html
    for double in ("은(는)", "이(가)", "을(를)"):
        assert double not in html
    html2 = export_html.render(ConvertResult.model_validate({**r, "report_to": "help@example.ac.kr"}).model_dump(), "C")
    assert "받는 사람 칸이 빈 메일이 열립니다" not in html2


# ---------------------------------------------------------------- 코드 리뷰에서 나온 경우

def _fake_claude_with(monkeypatch, make):
    """make(호출 번호) → dict 또는 예외. 부른 횟수를 센다."""
    import app.services.figure_describe as fd
    calls = []

    def answer(png, prompt):
        calls.append(prompt)
        d = make(len(calls))
        if isinstance(d, Exception):
            raise d
        return json.dumps({"seen": [], "decorative": False, "kind": "사진", "summary": "설명", "detail": "자세히.",
                           "data": [], "data_source": "none", "evidence": [], **d}, ensure_ascii=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", answer)
    return calls


def test_decoration_numbers_are_checked_and_detail_kept(tmp_path, monkeypatch):
    """장식 그림의 한 줄 설명에도 원본에 없는 숫자는 '확인 필요'. AI의 자세한 설명도 버리지 않는다."""
    _fake_claude_with(monkeypatch, lambda n: {"decorative": True, "summary": "매출 30% 증가를 강조한 꾸밈 사진",
                                              "detail": "사람들이 웃고 있는 사진입니다."})
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    deco = run(pdf, "t")["pages"][0]["decorations"][0]
    assert deco["warn"] == ["30"] and deco["detail"] == "사람들이 웃고 있는 사진입니다."


def test_repeated_decoration_calls_ai_once_and_skips_image(tmp_path, monkeypatch):
    calls = _fake_claude_with(monkeypatch, lambda n: {"decorative": True, "summary": "꾸밈 사진"})
    photo = _image(400, 280, seed=3)
    pdf = _deck(tmp_path, 6, {1: [((280, 150, 680, 430), photo)], 3: [((280, 150, 680, 430), photo)]})
    r = run(pdf, "t")
    decos = [d for p in r["pages"] for d in p["decorations"]]
    assert len(calls) == 1 and [d["no"] for d in decos] == [1, 2]
    assert decos[1]["same_as"] == {"page": 2, "no": 1}
    assert decos[0]["img"] and decos[1]["img"] == ""   # 같은 이미지를 다시 싣지 않는다 (내려받기 HTML이 커지지 않게)
    ConvertResult.model_validate(r)


def test_ai_failure_is_reported_and_not_reused(tmp_path, monkeypatch):
    """AI 설명이 실패하면 그 쪽에 오류로 알리고, 같은 그림이 다시 나오면 다시 시도한다."""
    import anthropic
    import httpx2
    res = httpx2.Response(500, request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
    calls = _fake_claude_with(monkeypatch, lambda n: anthropic.InternalServerError("boom", response=res, body=None)
                              if n == 1 else {"summary": "두 번째에 성공"})
    chart = _image(400, 280, seed=3)
    pdf = _deck(tmp_path, 6, {0: [((280, 150, 680, 430), chart)], 2: [((280, 150, 680, 430), chart)]})
    r = run(pdf, "t")
    assert len(calls) == 2   # 실패한 결과는 다시 쓰지 않는다
    first, second = r["pages"][0], r["pages"][1]
    notice = first["notices"][0]
    assert notice["level"] == "error" and "그림 1" in notice["message"] and "Claude 서버에 문제가 있습니다" in notice["message"]
    assert second["figures"][0]["summary"] == "두 번째에 성공" and second["figures"][0]["same_as"] is None
    assert second["notices"] == []


def test_repeated_figure_checks_numbers_against_its_own_page(tmp_path, monkeypatch):
    """같은 그림의 설명을 다시 쓸 때도 숫자 대조는 그 쪽의 글로 다시 한다."""
    _fake_claude_with(monkeypatch, lambda n: {"summary": "버블 정렬 412ms"})
    chart = _image(400, 280, seed=3)
    doc = pymupdf.open()
    for i in range(6):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), "버블 정렬은 412ms" if i == 2 else f"{i + 1}쪽", fontsize=24, fontname=KOREAN)
        if i in (0, 2):
            page.insert_image(pymupdf.Rect(280, 150, 680, 430), stream=chart)
    r = run(_save(doc, tmp_path), "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert figs[0]["warn"] == ["412"] and figs[1]["warn"] == []


def test_render_and_image_read_errors_are_reported(tmp_path, monkeypatch):
    import app.services.pdf_extract as pe
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    pdf = _deck(tmp_path, 1, {0: [((100, 150, 400, 350), _image(300, 200, seed=1)),
                                  ((500, 150, 800, 350), _image(300, 200, seed=2))]})

    def boom(*args, **kwargs):
        raise RuntimeError("broken")
    monkeypatch.setattr(pe, "_render", boom)
    errors = extract(pdf)[0].errors
    assert len(errors) == 1 and "그림 2개" in errors[0]   # 같은 말을 그림 수만큼 반복하지 않는다
    monkeypatch.undo()

    monkeypatch.setattr(pymupdf.Page, "get_image_info", boom)
    errors = extract(pdf)[0].errors
    assert any("이미지를 읽는 중에 오류" in e for e in errors)


def test_filtered_reason_lists_pages(tmp_path):
    """거른 그림은 이유와 개수에 더해 어느 쪽인지도 알린다. 작은 이미지는 수식 그림일 수도 있다고 적는다."""
    doc = pymupdf.open()
    for i in range(3):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽", fontsize=24, fontname=KOREAN)
    doc[1].insert_image(pymupdf.Rect(100, 100, 400, 130), stream=_image(300, 30, seed=4))   # 30pt 높이: 작음
    r = run(_save(doc, tmp_path), "t")
    (item,) = r["filtered"]
    assert "수식" in item["reason"] and item["count"] == 1 and item["pages"] == [2]
    ConvertResult.model_validate(r)


def test_download_html_review_cases():
    base = {"lecture": "강의", "n_pages": 2, "n_tables": 0, "n_figures": 0, "n_formulas": 0, "n_decorations": 1,
            "filtered": [], "pages": [{"number": 1, "title": "가", "tables": [], "figures": [], "formulas": [],
                                       "notices": [],
                                       "decorations": [{"no": 1, "kind": "사진", "summary": "30% 꾸밈",
                                                        "detail": "웃는 사람들", "warn": ["30"], "img": "data:,"}]}]}
    html = export_html.render(ConvertResult.model_validate(base).model_dump(), "AI 없음")
    assert "표, 그래프, 수식을 찾지 못했습니다" in html   # 장식·알림만 있어도 화면과 같은 안내
    deco = html.split("1쪽에서 장식으로 본 그림")[1]
    assert "확인 필요" in deco and "30" in deco and "웃는 사람들" in deco

    fig = {"no": 2, "kind": "막대그래프", "summary": "s", "detail": "d", "img": "data:,",
           "data": [["항목", "값"], ["A", "1"]], "same_as": {"page": 1, "no": 1}}
    base["pages"][0].update(figures=[dict(fig, no=1, same_as=None), fig], decorations=[])
    base["n_figures"] = 2
    html = export_html.render(ConvertResult.model_validate(base).model_dump(), "AI 없음")
    repeat = html.split('id="f2"')[1]
    assert "<details" in repeat.split("<table")[0].split("상세 설명 보기")[1]   # 같은 그림의 값 표는 접어 둔다 (더 짧게)


# ---------------------------------------------------------------- E) 같은 원본 이미지 위에 표시를 더한 그림

def _marked_deck(tmp_path, marks: dict, pages=6) -> str:
    """모든 표시 쪽에 같은 사진. marks = {쪽 번호(0부터): 강조 상자 목록 또는 None(사진만)}"""
    photo = _image(400, 280, seed=3)
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽 개체군 성장", fontsize=24, fontname=KOREAN)
        if i in marks:
            page.insert_image(pymupdf.Rect(280, 150, 680, 430), stream=photo)
            for box in marks[i] or []:
                page.draw_rect(pymupdf.Rect(box), color=(1, 0, 0), width=3)
    return _save(doc, tmp_path)


def _fake_claude_seeing_changes(monkeypatch, changes="오른쪽 위에 빨간 강조 상자가 더해졌습니다."):
    """가짜 Claude. 앞 그림 설명을 받은 호출에는 changes 를 채워 답한다. (prompt, schema) 를 남긴다."""
    import app.services.figure_describe as fd
    calls = []

    def answer(png, prompt, schema=None):
        calls.append((prompt, schema))
        d = {"seen": [], "decorative": False, "kind": "사진", "summary": f"설명 {len(calls)}",
             "detail": f"자세한 설명 {len(calls)}.", "data": [], "data_source": "none", "evidence": []}
        if schema is not None and "changes" in schema["properties"]:
            d["changes"] = changes
        return json.dumps(d, ensure_ascii=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", answer)
    return calls


def test_marked_figure_is_based_on_first_description(tmp_path, monkeypatch):
    """같은 사진에 강조 상자만 더한 그림: 앞 설명을 함께 주고 달라진 점을 먼저 말하게 하며, 처음 그림을 가리킨다."""
    calls = _fake_claude_seeing_changes(monkeypatch)
    pdf = _marked_deck(tmp_path, {0: None, 2: [(560, 170, 660, 260)]})
    r = run(pdf, "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert len(calls) == 2 and [f["no"] for f in figs] == [1, 2]
    first_prompt, first_schema = calls[0]
    assert first_schema is None and "앞 그림" not in first_prompt   # 처음 그림은 지금처럼 묻는다
    prompt, schema = calls[1]
    assert "설명 1" in prompt and "자세한 설명 1." in prompt   # 앞 설명을 함께 준다
    # 쪽·그림 번호는 주지 않는다 (AI가 따라 쓰면 이 쪽 원본에 없는 숫자라 '확인 필요'로 잘못 걸린다)
    assert "1쪽 그림 1" not in prompt and "그림 1" not in prompt
    assert list(schema["properties"])[:2] == ["seen", "changes"]   # 보이는 것 → 달라진 점 순서로 먼저 적게 한다
    assert "changes" in schema["required"] and schema["additionalProperties"] is False
    assert figs[0]["based_on"] is None and figs[0]["changes"] == ""
    assert figs[1]["based_on"] == {"page": 1, "no": 1} and figs[1]["same_as"] is None
    assert figs[1]["changes"] == "오른쪽 위에 빨간 강조 상자가 더해졌습니다."
    ConvertResult.model_validate(r)


def test_marked_figures_all_point_to_the_first_and_repeats_stay_same_as(tmp_path, monkeypatch):
    """표시를 더한 그림이 여러 번 나와도 모두 처음 그림을 가리킨다. 표시까지 똑같은 그림은 지금처럼 same_as (AI 다시 안 부름)."""
    calls = _fake_claude_seeing_changes(monkeypatch)
    box = [(560, 170, 660, 260)]
    pdf = _marked_deck(tmp_path, {0: None, 1: box, 2: [(300, 300, 400, 400)], 3: box, 4: None})
    figs = [f for p in run(pdf, "t")["pages"] for f in p["figures"]]
    assert len(calls) == 3
    assert [f["based_on"] for f in figs] == [None, {"page": 1, "no": 1}, {"page": 1, "no": 1},
                                             {"page": 1, "no": 1}, None]
    assert [f["same_as"] for f in figs] == [None, None, None, {"page": 2, "no": 2}, {"page": 1, "no": 1}]
    assert figs[3]["changes"] == figs[1]["changes"]


def test_changes_numbers_are_checked_against_the_page(tmp_path, monkeypatch):
    """달라진 점에도 원본에 없는 숫자는 '확인 필요'. (숫자를 지어내지 않게 하는 규칙을 그대로)"""
    _fake_claude_seeing_changes(monkeypatch, changes="2020년 막대에 강조 상자가 더해졌습니다.")
    pdf = _marked_deck(tmp_path, {0: None, 2: [(560, 170, 660, 260)]})
    figs = [f for p in run(pdf, "t")["pages"] for f in p["figures"]]
    assert "2020" in figs[1]["warn"] and "2020" not in figs[0]["warn"]


def test_marked_figure_without_key_still_points_to_first(tmp_path, monkeypatch):
    """AI 키가 없어도 같은 원본 이미지라는 것은 알 수 있으므로 처음 그림을 가리킨다. 달라진 점은 비운다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    pdf = _marked_deck(tmp_path, {0: None, 2: [(560, 170, 660, 260)]})
    figs = [f for p in run(pdf, "t")["pages"] for f in p["figures"]]
    assert figs[1]["based_on"] == {"page": 1, "no": 1} and figs[1]["changes"] == ""


def test_marked_figure_after_failed_first_is_described_fresh(tmp_path, monkeypatch):
    """처음 그림의 AI 설명이 실패했으면 그 설명을 앞 설명으로 주지 않는다. (다음 그림을 처음처럼 설명하고 그것을 기준으로)"""
    import anthropic
    import httpx2
    res = httpx2.Response(500, request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
    calls = _fake_claude_with(monkeypatch, lambda n: anthropic.InternalServerError("boom", response=res, body=None)
                              if n == 1 else {"summary": f"설명 {n}"})
    pdf = _marked_deck(tmp_path, {0: None, 2: [(560, 170, 660, 260)]})
    figs = [f for p in run(pdf, "t")["pages"] for f in p["figures"]]
    assert len(calls) == 2 and "앞 그림" not in calls[1]
    assert figs[1]["based_on"] is None


def test_marked_figure_reuses_first_description_when_ai_fails(tmp_path, monkeypatch):
    """같은 원본 이미지를 앞에서 설명했으면, 뒤 그림의 AI 설명이 실패해도(시간 한도 등) '그래프 또는 그림'으로만 두지 않고
    앞 설명을 옮기며, 더해진 표시는 확인하지 못했다고 적는다. (곤충생태학 25쪽 그림 35 ← 6쪽 그림 8)"""
    import anthropic
    import httpx2
    res = httpx2.Response(429, request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
    _fake_claude_with(monkeypatch, lambda n: {"summary": "히드라 개체군 그래프", "detail": "자세한 설명."}
                      if n == 1 else anthropic.RateLimitError("busy", response=res, body=None))
    pdf = _marked_deck(tmp_path, {0: None, 2: [(560, 170, 660, 260)]})
    r = run(pdf, "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert figs[1]["summary"] == "히드라 개체군 그래프" and figs[1]["based_on"] == {"page": 1, "no": 1}
    assert "1쪽 그림 1과 같은 원본 그림이라 그 설명을 옮겼습니다" in figs[1]["note"]
    assert r["pages"][1]["notices"] == []   # 설명을 옮겼으므로 '처리하지 못함'으로 알리지 않는다


def test_download_html_shows_based_on():
    r = {"lecture": "강의", "n_pages": 2, "n_tables": 0, "n_figures": 2, "n_formulas": 0, "n_decorations": 0,
         "pages": [
             {"number": 1, "title": "가", "figures": [{"no": 1, "kind": "사진", "summary": "히드라", "detail": "자세히",
                                                      "img": "data:,"}]},
             {"number": 3, "title": "나", "figures": [{"no": 2, "kind": "사진", "summary": "접선 강조", "detail": "d",
                                                      "img": "data:,", "based_on": {"page": 1, "no": 1},
                                                      "changes": "빨간 접선 두 개가 더해졌습니다."}]}]}
    html = export_html.render(ConvertResult.model_validate(r).model_dump(), "AI 없음")
    after = html.split('id="f2"')[1]
    # 크기·자리만 바뀐 그림도 있으므로 "표시를 더한"이라고 단정하지 않는다
    assert "1쪽 그림 1과 같은 원본 그림을 쓴 그림입니다" in after and 'href="#f1"' in after
    assert "표시를 더한" not in after
    assert "달라진 점" in after and "빨간 접선 두 개가 더해졌습니다." in after
    assert after.index("달라진 점") < after.index("상세 설명 보기")   # 달라진 점을 먼저
    assert "빨간 접선 두 개가 더해졌습니다." in after.split('id="f2-say"')[1].split("</div>")[0]   # 소리로 듣기에도



def test_first_decorative_figure_is_not_a_base(tmp_path, monkeypatch):
    """원본으로 처음 나온 그림이 장식이면 기준으로 삼지 않는다. 다음 그림을 처음처럼 설명하고 그것을 기준으로 한다."""
    import app.services.figure_describe as fd
    calls = []

    def answer(png, prompt, schema=None):
        calls.append((prompt, schema))
        n = len(calls)
        d = {"seen": [], "decorative": n == 1, "kind": "사진", "summary": f"설명 {n}", "detail": f"자세히 {n}.",
             "data": [], "data_source": "none", "evidence": []}
        if schema is not None:
            d["changes"] = "강조 상자가 옮겨졌습니다."
        return json.dumps(d, ensure_ascii=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", answer)
    pdf = _marked_deck(tmp_path, {0: None, 2: [(560, 170, 660, 260)], 4: [(300, 300, 400, 400)]})
    r = run(pdf, "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert r["n_decorations"] == 1 and len(calls) == 3
    assert calls[1][1] is None                                   # 장식 그림의 설명을 앞 설명으로 주지 않는다
    assert calls[2][1] is not None and "자세히 2." in calls[2][0]   # 두 번째(장식 아닌 처음) 그림이 기준
    assert [f["based_on"] for f in figs] == [None, {"page": 3, "no": 1}]


# ---------------------------------------------------------------- 글자 정보가 없는 이미지(스캔·캡처한 표)

def _image_table_claude(monkeypatch, data_source="label", decorative=False, extra_row=None):
    """이미지 표를 본 가짜 Claude: 보이는 글자(seen)에 152,183 과 2006 을 적고, 설명에는 받아 적지 않은 999 를 섞는다.
    extra_row: 값 표에 더할 줄 (값 표에만 있는 숫자 시험용). 부른 횟수를 돌려준다."""
    import app.services.figure_describe as fd
    calls = []

    def answer(png, prompt):
        calls.append(prompt)
        data = [["검사종류", "2006년"], ["위장조영", "152,183"]] + ([extra_row] if extra_row else [])
        return json.dumps({"seen": ["검사종류", "2006년", "위장조영", "152,183"], "decorative": decorative, "kind": "표",
                           "summary": "위장조영 검사건수 표", "detail": "2006년 위장조영은 152,183건입니다. 999건도 있습니다.",
                           "data": data, "data_source": data_source, "evidence": []}, ensure_ascii=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", answer)
    return calls


def test_image_only_table_cells_are_checked_too(tmp_path, monkeypatch):
    """값 표에만 있고 받아 적지도 않은 숫자(777)도 '확인 필요'로 건다. 학생은 값 표를 한 칸씩 탐색하므로."""
    _image_table_claude(monkeypatch, extra_row=["소장조영", "777"])
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    f = run(pdf, "t")["pages"][0]["figures"][0]
    assert f["warn"] == ["999", "777"]


def test_image_only_repeated_and_decorative_do_not_leak_seen(tmp_path, monkeypatch):
    """같은 이미지 표가 다시 나와도(앞 설명 재사용) seen 은 빠지고 대조·안내는 그 자리에서 다시 한다.
    장식으로 판단한 글자 없는 이미지도 seen 이 새지 않는다."""
    calls = _image_table_claude(monkeypatch)
    img = _image(400, 280, seed=3)
    pdf = _deck(tmp_path, 3, {0: [((280, 150, 680, 430), img)], 2: [((280, 150, 680, 430), img)]})
    r = run(pdf, "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert len(calls) == 1 and figs[1]["same_as"] == {"page": 1, "no": 1}
    for f in figs:
        assert "seen" not in f and f["warn"] == ["999"] and f["data_source"] == "image"
        assert "원본 글자와 대조하지 못했습니다" in f["note"]

    _image_table_claude(monkeypatch, decorative=True)
    r = run(_deck(tmp_path, 1, {0: [((280, 150, 680, 430), img)]}), "t")
    assert r["n_decorations"] == 1
    assert all("seen" not in d for p in r["pages"] for d in p["decorations"])
    ConvertResult.model_validate(r)


def test_image_only_ai_failure_stays_strict(tmp_path, monkeypatch):
    """AI 호출이 실패하면(받아 적은 글자 없음) 느슨한 대조나 이미지 안내를 쓰지 않고 실패 안내만 남긴다."""
    import app.services.figure_describe as fd

    def boom(png, prompt):
        raise ValueError("Claude의 답이 중간에 잘렸습니다.")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", boom)
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    f = run(pdf, "t")["pages"][0]["figures"][0]
    assert f["data_source"] == "none" and "seen" not in f
    assert "AI 설명을 만들지 못해" in f["note"] and "원본 글자와 대조하지 못했습니다" not in f["note"]


def test_image_only_table_checks_numbers_against_seen(tmp_path, monkeypatch):
    """글자 없는 이미지 표: 받아 적은 숫자는 '확인 필요'로 걸지 않고, 받아 적지도 않은 숫자만 건다.
    대신 원본 글자로 확인하지 못했다는 것을 data_source 와 note 로 알린다. seen 은 결과에 넣지 않는다."""
    _image_table_claude(monkeypatch)
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    r = run(pdf, "t")
    f = r["pages"][0]["figures"][0]
    assert f["warn"] == ["999"]                       # 152,183 · 2006 은 이미지에서 받아 적은 숫자라 걸지 않는다
    assert f["data_source"] == "image"                # 원본 글자로 확인했다(label)고 하지 않는다
    assert "원본 글자와 대조하지 못했습니다" in f["note"]
    assert f["kind"] == "표" and f["data"][1] == ["위장조영", "152,183"]
    assert "seen" not in f
    ConvertResult.model_validate(r)                   # 응답 모양(schemas)에 맞는다
    html = export_html.render(r, "Claude")             # 내려받기 HTML의 값 표 제목도 같은 말
    assert "AI가 이미지 속 글자를 읽어 옮긴 값, 원본 글자로 확인하지 못함" in html


def test_image_only_estimate_stays_estimate(tmp_path, monkeypatch):
    """AI가 막대 높이를 어림했다고 하면 image 로 바꾸지 않고 estimate(어림값) 그대로 둔다."""
    _image_table_claude(monkeypatch, data_source="estimate")
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    assert run(pdf, "t")["pages"][0]["figures"][0]["data_source"] == "estimate"


def test_image_with_text_layer_keeps_strict_check(tmp_path, monkeypatch):
    """그림 영역 안에 글자 정보가 있으면 예전처럼 원본 글자와만 대조한다. (AI가 받아 적은 글자로 넘어가지 않는다)"""
    _image_table_claude(monkeypatch)
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_image(pymupdf.Rect(280, 150, 680, 430), stream=_image(400, 280, seed=3))
    page.insert_text((300, 200), "위장조영 2006년", fontsize=14, fontname=KOREAN)
    r = run(_save(doc, tmp_path), "t")
    f = r["pages"][0]["figures"][0]
    assert f["inner_text"]                            # 그림 안 글자가 잡혔다
    assert "152,183" in f["warn"] and "999" in f["warn"]
    assert f["data_source"] == "estimate" and not f.get("note")


def test_download_html_fills_empty_row_header():
    """값 표에서 첫 칸이 빈 행도 행 머리글에 "(빈칸)"을 넣는다. 비어 있으면 스크린리더가 그 행에서 아무 말도 하지 않는다.
    (곤충생태학 강의자료의 그림 값 표에서 찾음: ['', '', 'Current', '21,197', …])"""
    r = {"lecture": "강의", "n_pages": 1, "n_tables": 0, "n_figures": 1, "n_formulas": 0,
         "pages": [{"number": 1, "title": "가", "tables": [], "formulas": [], "notices": [], "decorations": [],
                    "figures": [{"no": 1, "kind": "표", "summary": "요약", "detail": "자세히", "img": "data:,",
                                 "data": [["구분", "값"], ["가", "1"], ["", "2"]], "data_source": "label"}]}]}
    html = export_html.render(ConvertResult.model_validate(r).model_dump(), "AI 없음")
    assert '<th scope="row"></th>' not in html
    assert '<th scope="row">(빈칸)</th>' in html and '<th scope="row">가</th>' in html


def _window_deck(tmp_path, screens: list[list[str]]) -> str:
    """쪽마다 같은 창 테두리 이미지 위에 다른 글자(명령창 내용)를 얹은 PDF. (수치해석 6장의 MATLAB 화면 모양)"""
    frame = _image(400, 280, seed=5)
    doc = pymupdf.open()
    for i, lines in enumerate(screens):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽 예제", fontsize=24, fontname=KOREAN)
        page.insert_image(pymupdf.Rect(280, 150, 680, 430), stream=frame)
        for j, line in enumerate(lines):
            page.insert_text((300, 190 + 22 * j), line, fontsize=12)
    return _save(doc, tmp_path)


def test_same_frame_with_different_text_is_not_based_on_first(tmp_path, monkeypatch):
    """원본 이미지(창 테두리)가 같아도 얹은 글자가 다르면 다른 그림이다. 앞 그림의 설명을 주지 않고 따로 설명한다.
    (같은 글자에 표시만 더한 그림은 지금처럼 앞 설명을 준다)"""
    calls = _fake_claude_seeing_changes(monkeypatch)
    a = [">> x=fzero(@(x) x^2-9, -4)", "x =", "-3", ">> x=fzero(@(x) x^2-9, 4)", "x =", "3"]
    b = [">> p=[1 -3.5 2.75 2.125]", ">> roots(p)", "ans =", "2.0000", "-0.5000", "1.2500"]
    pdf = _window_deck(tmp_path, [a, b, a + ["% here"]])
    r = run(pdf, "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert len(figs) == 3
    assert figs[1]["based_on"] is None and figs[1]["changes"] == ""   # 내용이 다른 화면
    assert figs[2]["based_on"] == {"page": 1, "no": 1}                # 같은 화면에 글자 하나만 더함
    assert sum(1 for prompt, _ in calls if "앞 그림" in prompt) == 1


def test_figure_value_table_has_row_sentences_and_listen_all():
    """그래프 값 표도 표처럼 행마다 한 문장으로 만들고(data_sentences), 내려받기 HTML에 문장 목록과
    '값 표 전체 듣기' 단추(읽어주기를 켰을 때만 보임)를 둔다. 표에도 '표 전체 듣기' 단추를 둔다."""
    from app.services.table_describe import row_sentences
    assert row_sentences([["연도", "상승률(%)"], ["2020", "0.5"], ["", "2"], ["2025", ""]]) == [
        "2020: 상승률(%) 0.5", "(빈칸): 상승률(%) 2", "2025"]
    assert row_sentences([["연도", "값"]]) == []
    data = [["항목", "비율"], ["식료품", "28%"], ["교육", "10%"]]
    r = {"lecture": "강의", "n_pages": 1, "n_tables": 1, "n_figures": 1, "n_formulas": 0,
         "pages": [{"number": 1, "title": "가", "formulas": [], "notices": [], "decorations": [],
                    "tables": [{"no": 1, "title": "분반 성적", "summary": "요약", "row_header": True,
                                "sentences": ["1분반: 평균 71.5"], "rows": [["분반", "평균"], ["1분반", "71.5"]]}],
                    "figures": [{"no": 1, "kind": "원그래프", "summary": "요약", "detail": "자세히", "img": "data:,",
                                 "data": data, "data_sentences": row_sentences(data), "data_source": "label"}]}]}
    html = export_html.render(ConvertResult.model_validate(r).model_dump(), "AI 없음")
    assert "<li>식료품: 비율 28%</li>" in html and "그림 1에서 읽은 값을 한 줄씩 문장으로 듣기" in html
    assert 'data-target="f1-rows" data-idle="그림 1 값 표 전체 듣기">그림 1 값 표 전체 듣기</button>' in html
    assert "그림 1에서 읽은 값. 식료품: 비율 28%. 교육: 비율 10%." in html
    assert 'class="speak" hidden data-target="t1-rows"' in html and "표 1: 분반 성적. 1분반: 평균 71.5." in html


def test_pipeline_fills_figure_data_sentences(tmp_path, monkeypatch):
    """변환 결과의 그림마다 값 표 문장(data_sentences)이 들어 있다. 값 표가 없으면 빈 목록."""
    import app.services.figure_describe as fd
    answers = iter([[["항목", "값"], ["가", "1"], ["나", "2"]], []])

    def answer(png, prompt, schema=None):
        return json.dumps({"seen": [], "decorative": False, "kind": "막대그래프", "summary": "요약", "detail": "자세히",
                           "data": next(answers), "data_source": "estimate", "evidence": []}, ensure_ascii=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", answer)
    pdf = _deck(tmp_path, 2, {0: [((100, 100, 400, 300), _image(300, 200, seed=1))],
                              1: [((100, 100, 400, 300), _image(300, 200, seed=2))]})
    r = run(pdf, "t")
    figs = [f for p in r["pages"] for f in p["figures"]]
    assert [f["data_sentences"] for f in figs] == [["가: 값 1", "나: 값 2"], []]
    ConvertResult.model_validate(r)
