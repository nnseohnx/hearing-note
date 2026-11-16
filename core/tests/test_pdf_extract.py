"""PDF 파싱(pdf_extract.py) 시험. 실행(core 폴더에서): poetry run pytest tests/test_pdf_extract.py

실제 강의자료는 저장소에 올리지 않으므로, 시험마다 pymupdf로 작은 PDF를 직접 만들어 쓴다.
  1) 그림 거르기: 늘려 붙인 아주 작은 이미지, 모든 쪽에 반복되는 배경·로고, 글상자 테두리
  2) 차트가 표로 잡히는 문제: 캡션·선 모양·빈칸 비율로 표와 차트를 가른다
  3) 아래첨자: x_{i}, log_{2} n 처럼 _{ } 로 감싼다
"""
import pymupdf
import pytest
from app.services.pdf_extract import _lines_with_scripts, extract

KOREAN = "korea"   # pymupdf 내장 한글 글꼴 이름


def _image(w: int, h: int, seed: int = 0) -> bytes:
    """w×h 픽셀짜리 PNG. 칸마다 색을 달리 칠해서 '내용이 있는' 그림처럼 만든다."""
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w, h), False)
    pix.clear_with(255)
    step = max(1, w // 6)
    for i, x in enumerate(range(0, w, step)):
        color = ((40 * i + seed * 70) % 256, (90 + 30 * i) % 256, (200 - 25 * i + seed * 30) % 256)
        pix.set_rect(pymupdf.IRect(x, h // 3, min(w, x + step - 1), h), color)
    return pix.tobytes("png")


def _save(doc, tmp_path, name="t.pdf") -> str:
    path = tmp_path / name
    doc.save(path)
    return str(path)


def _bar_chart(page, x0=140, y0=120, x1=800, y1=400, values=(48, 35, 22, 61, 17)):
    """축 + 가로 눈금선 + 막대. (통계학_01 1쪽의 막대그래프와 같은 짜임)"""
    page.draw_line((x0, y1), (x0, y0), color=(0, 0, 0))
    page.draw_line((x0, y1), (x1, y1), color=(0, 0, 0))
    for k in range(5):
        y = y0 + k * (y1 - y0) / 5
        page.draw_line((x0, y), (x1, y), color=(0.88, 0.88, 0.88), width=0.5)
    w = (x1 - x0) / len(values)
    for i, v in enumerate(values):
        top = y1 - v / 70 * (y1 - y0)
        page.draw_rect(pymupdf.Rect(x0 + i * w + 20, top, x0 + (i + 1) * w - 20, y1),
                       color=None, fill=(0.2, 0.4, 0.75))
        page.insert_text((x0 + i * w + w / 2 - 8, top - 4), str(v), fontsize=11)


def _line_chart(page, x0=140, y0=120, x1=800, y1=400, ys=(377, 283, 162, 232, 293, 307)):
    """축 + 가로 눈금선 + 꺾은선 + 점. (경제학원론_01 1쪽의 꺾은선그래프와 같은 짜임)"""
    page.draw_line((x0, y1), (x0, y0), color=(0, 0, 0))
    page.draw_line((x0, y1), (x1, y1), color=(0, 0, 0))
    for k in range(5):
        y = y0 + k * (y1 - y0) / 5
        page.draw_line((x0, y), (x1, y), color=(0.88, 0.88, 0.88), width=0.5)
    step = (x1 - x0) / (len(ys) - 1)
    pts = [pymupdf.Point(x0 + i * step, y) for i, y in enumerate(ys)]
    page.draw_polyline(pts, color=(0.16, 0.42, 0.75), width=2.5)
    for i, p in enumerate(pts):
        page.draw_circle(p, 4, color=(0.16, 0.42, 0.75), fill=(0.16, 0.42, 0.75))
        page.insert_text((p.x - 6, p.y - 8), f"{(400 - ys[i]) / 40:.1f}", fontsize=10)


def _grid_table(page, rows, x0=150, y0=130, col_w=150, row_h=36):
    """칸마다 테두리가 있는 보통 표."""
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            cell = pymupdf.Rect(x0 + c * col_w, y0 + r * row_h, x0 + (c + 1) * col_w, y0 + (r + 1) * row_h)
            page.draw_rect(cell, color=(0, 0, 0), width=0.8)
            if text:
                page.insert_text((cell.x0 + 8, cell.y1 - 12), text, fontsize=12, fontname=KOREAN)


# ---------------------------------------------------------------- 1) 그림 거르기

def test_stretched_tiny_image_is_not_a_figure(tmp_path):
    """2×2 픽셀 이미지를 크게 늘려 붙인 것(글자 효과·채우기 무늬)은 그림이 아니다. 진짜 그림은 남긴다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((320, 220), "곤충생태학", fontsize=60, fontname=KOREAN)
    page.insert_image(pymupdf.Rect(314, 154, 712, 258), stream=_image(2, 2))
    page.insert_image(pymupdf.Rect(100, 300, 400, 500), stream=_image(300, 200))
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    assert figs[0].bbox == pytest.approx((100, 300, 400, 500), abs=1)


def test_image_repeated_on_most_pages_is_background(tmp_path):
    """모든 쪽 같은 자리에 되풀이되는 큰 이미지(배경·로고)는 그림이 아니다. 한 쪽에만 있는 그림은 남긴다."""
    doc = pymupdf.open()
    logo = _image(160, 160, seed=1)
    for i in range(4):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽 제목", fontsize=24, fontname=KOREAN)
        page.insert_image(pymupdf.Rect(820, 20, 940, 140), stream=logo)
        if i == 1:
            page.insert_image(pymupdf.Rect(100, 200, 500, 480), stream=_image(400, 280, seed=2))
    pages = extract(_save(doc, tmp_path))
    assert [len(p.figures) for p in pages] == [0, 1, 0, 0]


def test_same_image_on_a_few_pages_is_kept(tmp_path):
    """같은 그림을 두 쪽에 다시 보여 주는 것(슬라이드 넘김)은 배경이 아니므로 남긴다."""
    doc = pymupdf.open()
    chart = _image(400, 280, seed=3)
    for i in range(6):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽", fontsize=24, fontname=KOREAN)
        if i in (2, 4):
            page.insert_image(pymupdf.Rect(100, 200, 500, 480), stream=chart)
    pages = extract(_save(doc, tmp_path))
    assert [len(p.figures) for p in pages] == [0, 0, 1, 0, 1, 0]


@pytest.mark.parametrize("pages,shown", [(5, (1, 2, 3)), (6, (2, 3, 4))], ids=["5쪽중3쪽", "6쪽중3쪽"])
def test_chart_shown_step_by_step_in_short_deck_is_kept(tmp_path, pages, shown):
    """짧은 자료에서 같은 그래프를 쪽 가운데에 여러 번 보여 줘도(단계별 슬라이드) 배경으로 버리지 않는다."""
    doc = pymupdf.open()
    chart = _image(400, 280, seed=5)
    for i in range(pages):
        page = doc.new_page(width=960, height=540)
        page.insert_text((60, 60), f"{i + 1}쪽", fontsize=24, fontname=KOREAN)
        if i in shown:
            page.insert_image(pymupdf.Rect(280, 150, 680, 430), stream=chart)
    figs = [len(p.figures) for p in extract(_save(doc, tmp_path))]
    assert figs == [1 if i in shown else 0 for i in range(pages)]


def test_text_box_frame_is_not_a_figure(tmp_path):
    """글자를 두른 테두리 상자(글상자·인용 상자)는 그림이 아니다. 같은 쪽의 막대그래프는 남긴다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    box = pymupdf.Rect(550, 120, 930, 320)
    page.draw_rect(box, color=(0.3, 0.3, 0.3), fill=(0.97, 0.97, 0.97), width=1, radius=0.05)
    for k, line in enumerate(["먼저, t시간에서의 개체군 크기는 N(t)라고 한다.",
                              "히드라 예시를 수식으로 표현하면 다음과 같다.",
                              "N(0) + B - D = N(1)", "10 + 5 - 1 = 14", "(B는 출생수, D는 사망수)"]):
        page.insert_text((565, 150 + k * 34), line, fontsize=15, fontname=KOREAN)
    _bar_chart(page, 40, 120, 500, 400)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and figs[0].kind == "vector"
    assert figs[0].bbox[2] <= 510   # 남은 것은 왼쪽 막대그래프


def test_callout_drawn_over_photo_does_not_replace_it(tmp_path):
    """사진 위에 그린 말풍선(타원 + 선)이 사진보다 커도, 겹치는 것 중에서는 사진을 남긴다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_image(pymupdf.Rect(210, 360, 410, 505), stream=_image(300, 220, seed=4))
    page.draw_oval(pymupdf.Rect(190, 300, 430, 520), color=(0.1, 0.3, 0.9), width=1.5)
    page.draw_line((430, 300), (640, 290), color=(0.1, 0.3, 0.9), width=1.5)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert [f.kind for f in figs] == ["image"]


# ---------------------------------------------------------------- 2) 차트가 표로 잡히는 문제

def test_bar_chart_with_figure_caption_is_not_a_table(tmp_path):
    """눈금선 위의 막대그래프가 find_tables()에 표로 잡혀도, '그림 1.' 캡션이 있으면 그림으로 본다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _bar_chart(page)
    page.insert_text((320, 455), "그림 1. 학과별 수강생 수", fontsize=16, fontname=KOREAN)
    p = extract(_save(doc, tmp_path))[0]
    assert p.tables == []
    assert len(p.figures) == 1 and p.figures[0].caption.startswith("그림 1.")


@pytest.mark.parametrize("draw", [_line_chart, _bar_chart], ids=["꺾은선", "막대"])
def test_chart_without_caption_is_not_a_table(tmp_path, draw):
    """캡션이 없어도 사선·곡선(꺾은선, 점)이 들어 있거나 칸이 거의 비어 있으면 차트로 본다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    draw(page)
    p = extract(_save(doc, tmp_path))[0]
    assert p.tables == []
    assert len(p.figures) == 1


def test_real_tables_stay_tables(tmp_path):
    """진짜 표는 그대로: 캡션 있는 표, 캡션 없이 빈칸이 조금 있는 표, 대각선 머리칸이 있는 표."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((313, 115), "표 1. 지역별 고용 지표", fontsize=16, fontname=KOREAN)
    _grid_table(page, [["지역", "실업률", "고용률"], ["서울", "4.1", "61.2"],
                       ["부산", "3.8", ""], ["대구", "3.5", "59.0"]])
    page = doc.new_page(width=960, height=540)
    _grid_table(page, [["", "도함수", "비고"], ["sin x", "cos x", ""], ["e^x", "e^x", ""],
                       ["ln x", "1/x", "x > 0"], ["x^n", "n x^(n-1)", ""]])
    page.draw_line((150, 130), (300, 166), color=(0, 0, 0), width=0.8)   # 머리칸 대각선
    pages = extract(_save(doc, tmp_path))
    assert [len(p.tables) for p in pages] == [1, 1]
    assert [len(p.figures) for p in pages] == [0, 0]
    assert pages[0].tables[0].caption.startswith("표 1.")
    assert pages[0].tables[0].rows[1] == ["서울", "4.1", "61.2"]
    assert len(pages[1].tables[0].rows) == 5


@pytest.mark.parametrize("cap_xy", [(60, 460), (60, 300)], ids=["옆그림캡션", "위그림캡션"])
def test_table_next_to_figure_caption_stays_table(tmp_path, cap_xy):
    """옆이나 위에 있는 그림의 '그림 1.' 캡션이 가까이 있어도, 칸이 꽉 찬 진짜 표는 표로 남는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    if cap_xy[1] > 400:   # 왼쪽 사진 + 그 아래 캡션, 오른쪽 표
        page.insert_image(pymupdf.Rect(60, 280, 400, 440), stream=_image(300, 200, seed=6))
        rows_y = 300
    else:                 # 위에 사진 + 캡션, 그 아래 표
        page.insert_image(pymupdf.Rect(60, 100, 400, 280), stream=_image(300, 200, seed=6))
        rows_y = 330
    page.insert_text(cap_xy, "그림 1. 실험 장치 사진", fontsize=14, fontname=KOREAN)
    _grid_table(page, [["구분", "1회", "2회"], ["A", "12", "15"], ["B", "9", "11"], ["C", "7", "8"]],
                x0=480 if cap_xy[1] > 400 else 60, y0=rows_y, col_w=120, row_h=28)
    p = extract(_save(doc, tmp_path))[0]
    assert len(p.tables) == 1 and p.tables[0].rows[1] == ["A", "12", "15"]
    assert [f.kind for f in p.figures] == ["image"]


# ---------------------------------------------------------------- 3) 아래첨자

def _write_scripts(page, parts, x=91.0, base=173.0):
    """parts: (글자, 'base'|'sub'|'sup') 목록을 한 줄에 이어 쓴다. 첨자는 글자를 작게 하고 위·아래로 옮긴다.
    (TextWriter + 내장 Times 글꼴을 써야 →, ∫, σ 같은 기호가 깨지지 않는다)"""
    font = pymupdf.Font("tiro")
    tw = pymupdf.TextWriter(page.rect)
    for text, kind in parts:
        size = 30 if kind == "base" else 25
        y = base + {"base": 0, "sub": 6, "sup": -10}[kind]
        tw.append((x, y), text, font=font, fontsize=size)
        x += font.text_length(text, fontsize=size)
    tw.write_text(page)


def _script_line(tmp_path, parts):
    """첨자가 섞인 한 줄짜리 PDF를 만들고 그 줄을 읽는다."""
    doc = pymupdf.open()
    _write_scripts(doc.new_page(width=960, height=540), parts)
    path = _save(doc, tmp_path)
    lines = _lines_with_scripts(pymupdf.open(path)[0])
    assert len(lines) == 1
    return lines[0][0]


@pytest.mark.parametrize("parts,expected", [
    ([("T(n) = log", "base"), ("2", "sub"), (" n + 1", "base")], "T(n) = log_{2} n + 1"),
    ([("x", "base"), ("i", "sub")], "x_{i}"),
    ([("lim", "base"), ("x→0", "sub"), (" (sin x) / x = 1", "base")], "lim_{x→0} (sin x) / x = 1"),
    ([("∫", "base"), ("0", "sub"), ("1", "sup"), (" x", "base"), ("2", "sup"), (" dx", "base")],
     "∫_{0}^{1} x^{2} dx"),
    ([("σ", "base"), ("2", "sup"), (" = (x", "base"), ("i", "sub"), (" − μ)", "base"), ("2", "sup")],
     "σ^{2} = (x_{i} − μ)^{2}"),
])
def test_subscript_is_wrapped(tmp_path, parts, expected):
    assert _script_line(tmp_path, parts) == expected


def test_plain_line_has_no_scripts(tmp_path):
    """글자 크기와 높이가 같은 보통 줄은 건드리지 않는다."""
    assert _script_line(tmp_path, [("a + b = c", "base"), (" and d", "base")]) == "a + b = c and d"


def test_subscript_formula_reaches_pipeline(tmp_path, monkeypatch):
    """아래첨자가 수식 원문(source)까지 그대로 전달되는지."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    doc = pymupdf.open()
    _write_scripts(doc.new_page(width=960, height=540),
                   [("T(n) = log", "base"), ("2", "sub"), (" n + 1", "base")])
    formulas = extract(_save(doc, tmp_path))[0].formulas
    assert [f.source for f in formulas] == ["T(n) = log_{2} n + 1"]


def test_text_after_big_bullet_is_not_subscript(tmp_path):
    """큰 글머리표(●) 뒤에 조금 낮게 놓인 보통 글자를 아래첨자로 보지 않는다. (기준은 글자가 가장 많은 조각)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    tw.append((60, 170), "●", font=pymupdf.Font("korea"), fontsize=40)
    tw.append((110, 173), "핵심 개념 정리", font=pymupdf.Font("korea"), fontsize=30)
    tw.write_text(page)
    lines = _lines_with_scripts(pymupdf.open(_save(doc, tmp_path))[0])
    assert "_{" not in lines[0][0]
