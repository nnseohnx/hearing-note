"""PDF 파싱(pdf_extract.py) 시험. 실행(core 폴더에서): poetry run pytest tests/test_pdf_extract.py

실제 강의자료는 저장소에 올리지 않으므로, 시험마다 pymupdf로 작은 PDF를 직접 만들어 쓴다.
  1) 그림 거르기: 늘려 붙인 아주 작은 이미지, 모든 쪽에 반복되는 배경·로고, 글상자 테두리
  2) 차트가 표로 잡히는 문제: 캡션·선 모양·빈칸 비율로 표와 차트를 가른다
  3) 아래첨자: x_{i}, log_{2} n 처럼 _{ } 로 감싼다
"""
import math

import pymupdf
import pytest
from app.services.pdf_extract import extract
from app.services.pdf.formula_lines import Line, _bullet_kind, _drawn_parens, _lines_with_scripts
from app.services.pdf.tables import _trim_table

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


def _ruled_table(page, header, body, xs=(60, 160, 300, 440, 580), top=120, head_h=34, line_h=18, size=13):
    """몸통에 가로줄이 없는 표 (수치해석 교재의 반복 계산표 모양).
    위·머리 아래·맨 아래 가로줄과 칸 사이 세로줄만 있고, 몸통의 행은 줄바꿈으로만 나뉜다.
    header: 칸마다 [(글자, 크기, 아래로 내리는 정도)] — 아래첨자를 작게 내려 쓴다. body: 행 목록 (빈칸은 "")"""
    head_bottom = top + head_h
    bottom = head_bottom + 10 + line_h * len(body)
    for y in (top, head_bottom, bottom):
        page.draw_line((xs[0], y), (xs[-1], y), color=(0, 0, 0), width=0.8)
    for x in xs:
        page.draw_line((x, top), (x, bottom), color=(0, 0, 0), width=0.8)
    for c, parts in enumerate(header):
        x = xs[c] + 10
        for text, s, drop in parts:
            page.insert_text((x, top + 22 + drop), text, fontsize=s)
            x += pymupdf.get_text_length(text, fontsize=s) + 4   # 실제 교재처럼 첨자가 따로 떨어진 낱말이 되게
    for r, row in enumerate(body):
        for c, text in enumerate(row):
            if text:
                page.insert_text((xs[c] + 10, head_bottom + 6 + line_h * (r + 1) - 4), text, fontsize=size)


ITER_HEADER = [[("i", 13, 0)], [("x", 13, 0), ("i", 9, 4)], [("e", 13, 0), ("a", 9, 4), ("(%)", 13, 0)],
               [("e", 13, 0), ("t", 9, 4), ("(%)", 13, 0)]]
ITER_BODY = [["0", "0.0000", "", "100.000"], ["1", "1.0000", "100.000", "76.322"],
             ["2", "0.3679", "171.828", "35.135"], ["3", "0.6922", "46.854", "22.050"],
             ["4", "0.5005", "38.309", "11.755"], ["5", "0.6062", "17.447", "6.894"]]


def test_rows_stacked_without_lines_are_split(tmp_path):
    """몸통에 가로줄이 없어 find_tables()가 여러 행을 한 칸에 줄바꿈으로 모은 표는 글자 줄 높이로 행을 나눈다.
    (예전에는 '1행 4열 표, 행 항목은 0 1 2 3 4 5'로 읽혀 표를 들을 수 없었다)
    첫 행의 빈칸('ε_a' 0행)이 있어도 값이 한 칸씩 밀리지 않아야 한다. 머리글의 아래첨자는 앞 글자 바로 뒤에 읽는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=720, height=540)
    _ruled_table(page, ITER_HEADER, ITER_BODY)
    p = extract(_save(doc, tmp_path))[0]
    assert len(p.tables) == 1
    rows = p.tables[0].rows
    assert rows[0] == ["i", "x i", "e a (%)", "e t (%)"]
    assert rows[1:] == ITER_BODY


def test_page_title_skips_running_footer(tmp_path):
    """쪽 제목은 쪽 위쪽의 가장 큰 글자 줄이다. 모든 쪽 아래에 되풀이되는 꼬리말을 먼저 적은 PDF라도 꼬리말이 제목이 되지 않는다.
    (수치해석 6장: 44쪽 중 40쪽 제목이 'Applied Numerical Methods'였다)
    표지처럼 꼬리말과 같은 글이 쪽 가운데에 크게 있으면 그것은 제목으로 쓴다."""
    doc = pymupdf.open()
    titles = ["Chapter 6 Roots", "Example 6.1 (1/2)", "Example 6.1 (2/2)", "Summary"]
    for k, title in enumerate(titles):
        page = doc.new_page(width=720, height=540)
        page.insert_text((40, 520), "Applied Numerical Methods", fontsize=14)   # 꼬리말을 먼저 쓴다
        if k == 0:
            page.insert_text((150, 270), "Applied Numerical Methods", fontsize=30)
        else:
            page.insert_text((40, 60), title, fontsize=32)
        page.insert_text((40, 400), "body text of the slide", fontsize=20)
    pages = extract(_save(doc, tmp_path))
    assert [p.title for p in pages] == ["Applied Numerical Methods", *titles[1:]]


def test_cover_title_and_word_by_word_title(tmp_path):
    """코드 리뷰에서 찾은 쪽 제목 두 경우.
    - 표지: 큰 제목이 쪽 가운데에, 작은 과목 이름이 왼쪽 위에 있으면 큰 제목을 쓴다 (DX 1쪽이 '글로벌마케팅'이 되었다)
    - 낱말마다 줄을 따로 쓴 제목: 한 글자 낱말과 '?'를 버리지 않고 잇는다 (곤충생태학 56쪽 '왜 집중분포 하는가?'가
      '집중분포 하는가'가 되었다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((34, 36), "Global Marketing", fontsize=18)
    page.insert_text((246, 228), "Digital Transformation Strategy", fontsize=32)
    page = doc.new_page(width=960, height=540)
    for x, word, font in ((48, "Why", "helv"), (130, "clumped", "tiro"), (275, "distribution", "helv"),
                          (469, "?", "tiro")):
        page.insert_text((x, 90), word, fontsize=36, fontname=font)   # 낱말마다 따로 쓴다 (따로 뽑히게 글꼴을 바꿔 가며)
    page.insert_text((34, 150), "1. resources are clumped", fontsize=24)
    pages = extract(_save(doc, tmp_path))
    assert pages[0].title == "Digital Transformation Strategy"
    assert pages[1].title == "Why clumped distribution?"


def test_short_header_row_of_middle_table_is_kept():
    """표가 쪽 위·아래 끝에 닿지 않으면, 머리말과 같은 낱말로 된 행이라도 빼지 않는다. 읽을 수 없는 기호만 든 칸은 알린다."""
    running = {"개체군 지표와 개체군 통계분석"}
    rows = [["개체군", ""], ["0", "12"], ["", ""], ["1", "8"]]
    kept = _trim_table(rows, running, top=False, bottom=False)
    assert kept[0] == ["개체군", ""] and kept[2] == ["(읽을 수 없는 기호)", ""]
    assert _trim_table(rows, running)[0] == ["0", "12"]   # 쪽 위 끝에 닿은 표라면 머리말 행으로 보고 뺀다


def test_running_footer_row_and_empty_column_are_trimmed():
    """표의 세로줄이 쪽 끝까지 내려가 꼬리말이 표의 행으로 들어오면 뺀다. 모든 칸이 빈 열도 뺀다."""
    running = {"Applied Numerical Methods", "6장 방정식의 근: 개방법"}
    rows = [["", "i", "x", ""], ["", "0", "0.5", ""], ["", "1", "51.65", ""],
            ["", "", "", ": 개방법"], ["Applied Numerical Methods 6장 방정식의 근:", "", "", ""]]
    assert _trim_table(rows, running) == [["i", "x"], ["0", "0.5"], ["1", "51.65"]]
    keep = [["항목", "값"], ["개방법", "3"]]   # 꼬리말 낱말이 든 진짜 행은 다른 칸이 있으면 남는다
    assert _trim_table(keep, running) == keep


def test_wrapped_text_cells_are_not_split(tmp_path):
    """글이 길어 칸 안에서 여러 줄로 줄바꿈된 행은 나누지 않는다. (숫자가 쌓인 행만 나눈다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=720, height=540)
    header = [[(t, 13, 0)] for t in ("i", "x", "y", "z")]   # 머리글은 글꼴 없이 쓸 수 있는 글자로
    _ruled_table(page, header, [["", "", "", ""]] * 3)      # 몸통 3줄 자리만 만들고 글은 아래에서 쓴다
    xs = (60, 160, 300, 440, 580)
    for c, lines in enumerate((["배열"], ["처음부터", "끝까지", "하나씩 본다"], ["느리지만", "단순하다", "정렬 불필요"],
                               ["선형", "탐색", "예시"])):
        for k, text in enumerate(lines):
            page.insert_text((xs[c] + 10, 154 + 6 + 18 * (k + 1) - 4), text, fontsize=13, fontname=KOREAN)
    p = extract(_save(doc, tmp_path))[0]
    assert len(p.tables) == 1
    assert p.tables[0].rows[1] == ["배열", "처음부터 끝까지 하나씩 본다", "느리지만 단순하다 정렬 불필요", "선형 탐색 예시"]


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


# ---------------------------------------------------------------- 4) 선 없이 색칠한 칸으로 만든 표

DX_ROWS = [["구분", "정의", "주요기업"], ["약탈자", "시장을 차지하는 기업", "아마존"],
           ["트랜스포머", "새 가치를 만드는 기업", "네슬레"], ["공룡", "전통을 지키는 기업", "소매 기업"]]


def _filled_table(page, rows=DX_ROWS, xs=(16, 116, 445, 528), ys=(283, 318, 376, 434, 492), white_lines=True):
    """칸마다 바탕색 네모만 칠한 표. (디지털 트랜스포메이션(DX) 9쪽과 같은 짜임: 검은 테두리 없이 칸 사이에 흰 선)"""
    fills = [(0.27, 0.45, 0.77), (0.81, 0.83, 0.92), (0.91, 0.92, 0.96), (0.81, 0.83, 0.92)]
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            page.draw_rect(pymupdf.Rect(xs[c], ys[r], xs[c + 1], ys[r + 1]), color=None, fill=fills[r % 4])
            page.insert_text((xs[c] + 6, ys[r] + 22), text, fontsize=12, fontname=KOREAN)
    if white_lines:
        for x in xs:
            page.draw_line((x, ys[0]), (x, ys[-1]), color=(1, 1, 1), width=1)
        for y in ys:
            page.draw_line((xs[0], y), (xs[-1], y), color=(1, 1, 1), width=1)


def test_filled_cell_table_with_overlapping_note_box(tmp_path):
    """색칠한 칸 표 아래에 흰 설명 상자가 조금 겹쳐 있어도 표 모양(4행 3열)을 그대로 읽는다.
    (find_tables()는 상자의 테두리까지 표 선으로 써서 칸을 잘못 나누거나 표를 놓친다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _filled_table(page)
    page.draw_rect(pymupdf.Rect(95, 489, 322.5, 514.6), color=None, fill=(1, 1, 1))
    for k, y in enumerate((496, 504.5, 513)):
        page.insert_text((95.5, y), f"e.g. 덧붙인 설명 상자의 글 {k + 1}번째 줄", fontsize=7, fontname=KOREAN)
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [DX_ROWS]
    assert p.figures == []


def test_filled_cell_table_without_any_lines(tmp_path):
    """흰 선도 없이 바탕색 네모만 맞붙인 표도 표로 읽는다."""
    doc = pymupdf.open()
    _filled_table(doc.new_page(width=960, height=540), white_lines=False)
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [DX_ROWS]


def test_stacked_color_boxes_are_not_a_table(tmp_path):
    """제목 띠 + 본문 상자처럼 위아래로 붙은 색 상자 두 개(한 열)는 표가 아니다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.draw_rect(pymupdf.Rect(60, 100, 900, 150), color=None, fill=(0.27, 0.45, 0.77))
    page.draw_rect(pymupdf.Rect(60, 150, 900, 400), color=None, fill=(0.91, 0.92, 0.96))
    page.insert_text((80, 132), "핵심 정리", fontsize=18, fontname=KOREAN)
    page.insert_text((80, 190), "디지털 전환은 기술보다 조직의 변화가 먼저다.", fontsize=14, fontname=KOREAN)
    assert extract(_save(doc, tmp_path))[0].tables == []


# ---------------------------------------------------------------- 5) 줄 앞의 글머리표 '-'와 마이너스

def _dash_lines(page, lines, x=44.0, y0=175.0, gap=36.0, size=20):
    """lines: (글머리표, 나머지 글자, 나머지 글꼴) 목록. 글머리표는 한글 글꼴, 나머지는 따로 쓴다.
    (파워포인트가 글머리표 '-'를 수식과 다른 글꼴의 조각으로 내보내는 것과 같은 짜임)"""
    tw = pymupdf.TextWriter(page.rect)
    for k, (mark, rest, font) in enumerate(lines):
        y = y0 + k * gap
        xx = x
        if mark:
            tw.append((xx, y), mark, font=pymupdf.Font("korea"), fontsize=size)
            xx += pymupdf.Font("korea").text_length(mark, fontsize=size) + 1
        tw.append((xx, y), rest, font=pymupdf.Font(font), fontsize=size)
    tw.write_text(page)


def test_dash_bullet_list_is_not_minus(tmp_path):
    """같은 자리에 '-'로 시작하는 줄이 여럿(목록)이고 '-'가 따로 떨어진 조각이면 글머리표다. 마이너스로 읽지 않는다.
    (곤충생태학 28쪽 '-N1 = 10 + 0.5 10 −0.1 10 = 14')"""
    doc = pymupdf.open()
    _dash_lines(doc.new_page(width=960, height=540),
                [("-", "N1 = 10 + 5 − 1 = 14", "tiro"), ("-", "N2 = 14 + 7 − 1.4 = 19.6", "tiro"),
                 ("-", "출생률과 사망률", "korea")])
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["N1 = 10 + 5 − 1 = 14", "N2 = 14 + 7 − 1.4 = 19.6"]
    assert p.unsure_bullet == []


def test_dash_bullet_with_space_in_one_font(tmp_path):
    """한 글꼴로 '- 식' 처럼 '-' 뒤를 띄어 쓴 목록도 글머리표다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    for k, line in enumerate(["- n_x = 100", "- 생존율은 아래와 같다"]):
        page.insert_text((44, 175 + 36 * k), line, fontsize=20, fontname=KOREAN)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["n_x = 100"]


def test_real_negative_formula_keeps_minus(tmp_path, monkeypatch):
    """혼자 있는 '-x = 3'(한 조각, 목록 아님)은 진짜 음수다. 마이너스로 읽고 '확인 필요'도 붙이지 않는다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((44, 120), "Solve", fontsize=20)
    page.insert_text((44, 175), "-x = 3", fontsize=20)
    path = _save(doc, tmp_path)
    p = extract(path)[0]
    assert [f.latex for f in p.formulas] == ["-x = 3"]
    assert p.unsure_bullet == []
    from app.services.pipeline import run
    assert run(path, "t")["pages"][0]["formulas"][0]["reading"].startswith("마이너스 x")


@pytest.mark.parametrize("lines,expected", [
    # 같은 자리에 '-'로 시작하는 줄이 둘이지만 둘 다 한 조각(띄어 쓰지도, 글꼴이 갈리지도 않음): 음수 풀이일 수 있다
    ([(None, "-x = 3", "tiro"), (None, "-2y = 4", "tiro")], ["-x = 3", "-2y = 4"]),
    # 혼자 있는 줄인데 '-' 뒤를 띄어 썼다: 목록인지 알 수 없다
    ([(None, "- x = 3", "tiro")], ["- x = 3"]),
], ids=["음수두줄", "띄어쓴한줄"])
def test_unclear_dash_is_kept_and_reported(tmp_path, lines, expected):
    """판단이 안 서면 지금처럼 '-'를 그대로 두고(마이너스로 읽음), 그 줄을 unsure_bullet 에 남긴다."""
    doc = pymupdf.open()
    _dash_lines(doc.new_page(width=960, height=540), lines)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == expected
    assert p.unsure_bullet == expected


def test_check_mark_bullet_list_is_not_root(tmp_path):
    """같은 자리에 체크 표시(√)로 시작하는 줄이 여럿이고 √가 따로 떨어진 조각이면 글머리표다. 루트로 읽지 않는다.
    (곤충생태학 27쪽 '√ N0 + B-D= N(1)')"""
    doc = pymupdf.open()
    _dash_lines(doc.new_page(width=960, height=540),
                [("√", "N0 + B − D = N1", "tiro"), ("√", "N0 + 5 − 1 = 14", "tiro")])
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["N0 + B − D = N1", "N0 + 5 − 1 = 14"]


def test_real_root_formula_keeps_root(tmp_path):
    """혼자 있는 '√2 = 1.414'(한 조각)는 진짜 제곱근이다."""
    doc = pymupdf.open()
    doc.new_page(width=960, height=540).insert_text((44, 175), "√2 = 1.414", fontsize=20, fontname=KOREAN)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["√2 = 1.414"]
    assert p.unsure_bullet == []


# ---------------------------------------------------------------- 6) 수식편집기 분수 다시 묶기

def _write(tw, x, y, text, size=24):
    font = pymupdf.Font("tiro")
    tw.append((x, y), text, font=font, fontsize=size)
    return x + font.text_length(text, fontsize=size)


def _centered(tw, x0, width, y, text, size):
    """분수선(x0 ~ x0 + width) 가운데에 글자를 놓는다. (수식편집기 분자·분모처럼)"""
    w = pymupdf.Font("tiro").text_length(text, fontsize=size)
    return _write(tw, x0 + (width - w) / 2, y, text, size)


def _editor_fraction_line(page, x=200.0, axis=300.0, size=24, curves=False):
    """수식편집기 분수 dN/dt = rN(1 − N/K) 처럼: 분자·분모를 분수선 위아래 따로 쓰고, 나머지는 분수선 높이(수식 축)에 쓴다.
    (곤충생태학 60쪽과 같은 짜임. 분수선은 얇게 칠한 네모)
    curves=True 면 괄호를 글자가 아니라 곡선 도형으로 그린다. (곤충생태학 33쪽처럼 괄호가 글자로 뽑히지 않는 식)"""
    tw = pymupdf.TextWriter(page.rect)
    font = pymupdf.Font("tiro")
    base = axis + 0.3 * size          # 본 줄 글자의 바닥선 (가운데가 분수선 높이에 오게)

    def frac(x0, num, den):
        w = max(font.text_length(num, fontsize=size), font.text_length(den, fontsize=size)) + 2
        page.draw_rect(pymupdf.Rect(x0, axis - 0.8, x0 + w, axis + 0.8), color=None, fill=(0, 0, 0))
        _write(tw, x0 + 1, axis - 0.35 * size, num, size)
        _write(tw, x0 + 1, axis + 0.95 * size, den, size)
        return x0 + w

    x = frac(x, "dN", "dt") + 6
    x = _write(tw, x, base, "= rN", size)
    if curves:
        page.draw_bezier((x + 8, axis - 10), (x + 2, axis - 4), (x + 2, axis + 4), (x + 8, axis + 10), color=(0, 0, 0))
        x += 10
    else:
        x = _write(tw, x, base, "(", size)
    x = _write(tw, x, base, "1 − ", size)
    x = frac(x, "N", "K")
    if curves:
        page.draw_bezier((x + 1, axis - 10), (x + 7, axis - 4), (x + 7, axis + 4), (x + 1, axis + 10), color=(0, 0, 0))
    else:
        _write(tw, x, base, ")", size)
    tw.write_text(page)


def test_editor_fraction_is_rebuilt(tmp_path):
    """분수선(얇은 도형) 위아래의 글자를 분자·분모로 다시 묶어 \frac{…}{…}로 읽는다. 조각 알림은 남기지 않는다."""
    doc = pymupdf.open()
    _editor_fraction_line(doc.new_page(width=960, height=540))
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == [r"\frac{dN}{dt} = rN(1 − \frac{N}{K})"]
    assert p.fragments == []


def test_two_fractions_in_a_row(tmp_path):
    """한 줄에 분수가 둘인 식 (곤충생태학 17쪽 5/20 = 16/N)."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    for x0, num, den in ((300, "5", "20"), (360, "16", "N")):
        page.draw_rect(pymupdf.Rect(x0, 299.4, x0 + 26, 300.6), color=None, fill=(0, 0, 0))
        _centered(tw, x0, 26, 292, num, 18)
        _centered(tw, x0, 26, 317, den, 18)
    _write(tw, 334, 305.5, "=", 18)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == [r"\frac{5}{20} = \frac{16}{N}"]


def test_fraction_with_unknown_drawn_glyph_is_not_rebuilt(tmp_path):
    """식 안에 무엇인지 알 수 없는 도형(괄호 모양이 아닌 곡선 한 줄)이 있으면, 글자만 묶으면 그 글자가 빠진 틀린 식이 되므로
    다시 묶지 않는다. (지금처럼 조각으로 알린다)"""
    doc = pymupdf.open()
    _editor_fraction_line(doc.new_page(width=960, height=540), curves=True)
    p = extract(_save(doc, tmp_path))[0]
    assert not any(r"\frac" in f.latex for f in p.formulas)


def test_word_fraction_is_not_rebuilt(tmp_path):
    """한글 낱말을 선 위아래에 쓴 '말로 된 분수'는 수식으로 묶지 않는다. (곤충생태학 17쪽)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.draw_line((140, 213), (340, 213), color=(0, 0, 0), width=1.2)
    page.insert_text((150, 205), "두번째 표본의 표지된 개체", fontsize=16, fontname=KOREAN)
    page.insert_text((150, 232), "두번째 표본의 총 개체수", fontsize=16, fontname=KOREAN)
    assert extract(_save(doc, tmp_path))[0].formulas == []


# ---------------------------------------------------------------- 7) 순서가 뒤바뀐 조각

def test_subscript_written_before_its_base(tmp_path):
    """MathType처럼 아래첨자(i)를 밑글자(x)보다 먼저 써 넣은 줄도 x_{i}로 읽는다. (수치해석 4쪽에서 i^{x}로 뽑히던 것)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    font = pymupdf.Font("tiro")
    tw.append((239.3, 317.5), "i", font=font, fontsize=12.4)   # 아래첨자를 먼저
    tw.append((232.9, 313.7), "x", font=font, fontsize=14.9)   # 밑글자를 나중에 (왼쪽 자리)
    tw.write_text(page)
    lines = _lines_with_scripts(pymupdf.open(_save(doc, tmp_path))[0])
    assert [l.text for l in lines] == ["x_{i}"]


def test_bullet_removal_keeps_formula(tmp_path):
    """글머리표 √를 떼고 나면 수식 찾기가 놓치는 줄('A + B'처럼 관계 기호 없는 식)도 수식으로 남긴다.
    (곤충생태학 27쪽 '√ 𝑁0 + 𝐵−𝐷= 𝑁(1)': 떼기 전에는 수식이었는데 떼고 나서 사라지면 안 된다)"""
    doc = pymupdf.open()
    _dash_lines(doc.new_page(width=960, height=540), [("√", "A + B", "tiro"), ("√", "C + D", "tiro")])
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["A + B", "C + D"]


def test_middle_of_long_formula_is_not_rebuilt(tmp_path):
    """긴 식의 가운데만 묶인 분수('+ f/2 E', 관계 기호 없이 '+'로 시작)는 다시 묶은 식으로 쓰지 않는다. (수치해석 15쪽)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    _write(tw, 300, 307.2, "+", 24)
    page.draw_rect(pymupdf.Rect(322, 299.2, 342, 300.8), color=None, fill=(0, 0, 0))
    _write(tw, 323, 291.6, "f", 24)
    _write(tw, 323, 322.8, "2", 24)
    _write(tw, 348, 307.2, "E", 24)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert not any(r"\frac" in f.latex for f in p.formulas)


# ---------------------------------------------------------------- 8) 도형으로 그린 괄호

def _drawn_paren_pair(page, left: float, right: float, top: float, bottom: float, w: float = 6.0):
    """수식편집기가 괄호 한 쌍을 글자 대신 도형 하나로 그린 것: 닫힌 윤곽 두 개(왼쪽 '(' + 오른쪽 ')').
    (곤충생태학 28쪽 'N(t+1)'의 괄호와 같은 짜임: 윤곽마다 곡선 4개 + 선 2개, 채우기만 있음)"""
    mid, h = (top + bottom) / 2, bottom - top
    sh = page.new_shape()
    for x0, sign in ((left, 1), (right - w, -1)):          # sign 1: '(' 는 왼쪽으로 불룩, -1: ')' 는 오른쪽으로 불룩
        outer = x0 if sign == 1 else x0 + w
        inner = x0 + 0.45 * w if sign == 1 else x0 + 0.55 * w
        tip = x0 + w if sign == 1 else x0
        sh.draw_bezier((tip, top), (outer, top + 0.2 * h), (outer, mid - 0.1 * h), (outer, mid))
        sh.draw_bezier((outer, mid), (outer, mid + 0.1 * h), (outer, bottom - 0.2 * h), (tip, bottom))
        sh.draw_line((tip, bottom), (tip - sign * 0.8, bottom))
        sh.draw_bezier((tip - sign * 0.8, bottom), (inner, bottom - 0.2 * h), (inner, mid + 0.1 * h), (inner, mid))
        sh.draw_bezier((inner, mid), (inner, mid - 0.1 * h), (inner, top + 0.2 * h), (tip - sign * 0.8, top))
        sh.draw_line((tip - sign * 0.8, top), (tip, top))
    sh.finish(fill=(0, 0, 0), color=None)
    sh.commit()


def _line_with_drawn_parens(page, x=100.0, base=200.0, size=20):
    """'N(t+1) = N(t) + 5' 를 괄호만 도형으로 그려 쓴다. → 글자로는 'Nt+1 = Nt + 5' 만 뽑힌다."""
    tw = pymupdf.TextWriter(page.rect)
    top, bottom = base - 0.75 * size, base + 0.2 * size
    x = _write(tw, x, base, "N", size)
    x0 = x
    x = _write(tw, x + 7, base, "t+1", size)
    _drawn_paren_pair(page, x0, x + 7, top, bottom)
    x = _write(tw, x + 7, base, " = N", size)
    x0 = x
    x = _write(tw, x + 7, base, "t", size)
    _drawn_paren_pair(page, x0, x + 7, top, bottom)
    _write(tw, x + 7, base, " + 5", size)
    tw.write_text(page)


def test_drawn_parentheses_are_restored(tmp_path):
    """도형으로 그린 괄호 한 쌍을 알아보고 그 자리에 ( ) 를 되살린다. (N(t+1) 이 'N t 플러스 1' 로 읽히지 않게)"""
    doc = pymupdf.open()
    _line_with_drawn_parens(doc.new_page(width=960, height=540))
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["N(t+1) = N(t) + 5"]


def test_shape_without_text_inside_is_not_a_parenthesis(tmp_path):
    """괄호 모양이어도 사이에 글자가 없는 도형(장식)은 괄호로 넣지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _drawn_paren_pair(page, 100, 140, 185, 204)
    page.insert_text((300, 200), "x = 3", fontsize=20)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["x = 3"]


def test_fraction_with_drawn_parentheses_is_rebuilt(tmp_path):
    """분수 식 안의 괄호가 도형으로 그려져 있어도, 괄호 모양이면 되살려서 분수를 다시 묶는다.
    (곤충생태학 33쪽 'ΔN/Δt = (b − d)N(t)')"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    font, size, axis = pymupdf.Font("tiro"), 24, 300.0
    base = axis + 0.3 * size
    page.draw_rect(pymupdf.Rect(200, axis - 0.8, 230, axis + 0.8), color=None, fill=(0, 0, 0))
    _write(tw, 201, axis - 0.35 * size, "dN", size)
    _write(tw, 201, axis + 0.95 * size, "dt", size)
    x = _write(tw, 236, base, "= ", size)
    x0 = x
    x = _write(tw, x + 8, base, "b − d", size)
    _drawn_paren_pair(page, x0, x + 8, base - 0.75 * size, base + 0.2 * size, w=7)
    x = _write(tw, x + 8, base, "N", size)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == [r"\frac{dN}{dt} = (b − d)N"]


def test_unclear_bullet_is_reported_in_result(tmp_path, monkeypatch):
    """판단이 안 선 글머리표 줄(unsure_bullet)은 결과의 그 쪽 notices 에 '확인 필요'로 원문과 함께 올라간다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    doc = pymupdf.open()
    _dash_lines(doc.new_page(width=960, height=540), [(None, "-x = 3", "tiro"), (None, "-2y = 4", "tiro")])
    path = _save(doc, tmp_path)
    from app.services.pipeline import run, BULLET_MESSAGE
    page = run(path, "t")["pages"][0]
    assert {"level": "check", "message": BULLET_MESSAGE, "items": ["-x = 3", "-2y = 4"]} in page["notices"]


def test_round_bullet_before_rebuilt_fraction_is_dropped(tmp_path):
    """다시 묶은 분수 식 앞의 글머리표 '•'는 떼어 낸다. (곤충생태학 31쪽 '• ΔN/Δt = …')"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    tw.append((282, 305.5), "•", font=pymupdf.Font("korea"), fontsize=18)
    for x0, num, den in ((300, "5", "20"), (360, "16", "N")):
        page.draw_rect(pymupdf.Rect(x0, 299.4, x0 + 26, 300.6), color=None, fill=(0, 0, 0))
        _centered(tw, x0, 26, 292, num, 18)
        _centered(tw, x0, 26, 317, den, 18)
    _write(tw, 334, 305.5, "=", 18)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == [r"\frac{5}{20} = \frac{16}{N}"]


# ---------------------------------------------------------------- 9) 코드 리뷰에서 나온 퇴행 막기

def test_bordered_table_with_shaded_header_keeps_body_rows(tmp_path):
    """머리 두 줄만 색칠한 테두리 표: 색칠한 바둑판(머리)이 표 전체를 밀어내서 본문 줄이 사라지면 안 된다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    rows = [["지역", "2023", "2024"], ["", "비율 %", "비율 %"], ["서울", "4.1", "4.0"], ["부산", "3.8", "3.6"],
            ["대구", "3.5", "3.4"]]
    for r in range(2):
        for c in range(3):
            page.draw_rect(pymupdf.Rect(150 + c * 150, 130 + r * 36, 300 + c * 150, 166 + r * 36),
                           color=None, fill=(0.8, 0.85, 0.95))
    _grid_table(page, rows)
    p = extract(_save(doc, tmp_path))[0]
    assert [len(t.rows) for t in p.tables] == [5]
    assert p.tables[0].rows[2] == ["서울", "4.1", "4.0"]


def test_large_filled_grid_is_quick(tmp_path):
    """글자 없는 40×40 색칸 그림(열지도·픽셀 그림)이 있어도 쪽 하나를 몇 초 안에 끝낸다."""
    import time
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    for r in range(40):
        for c in range(40):
            page.draw_rect(pymupdf.Rect(100 + c * 10, 50 + r * 10, 110 + c * 10, 60 + r * 10),
                           color=None, fill=((r * 6) % 256 / 255, (c * 6) % 256 / 255, 0.5))
    path = _save(doc, tmp_path)
    start = time.perf_counter()
    p = extract(path)[0]
    assert time.perf_counter() - start < 3
    assert p.tables == []


def test_underline_above_short_line_is_not_a_fraction(tmp_path):
    """밑줄 친 'a = b' 바로 아래에 짧은 줄이 있어도 분수로 묶지 않는다. (분자·분모는 분수선 가운데에 놓인다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((100, 200), "a = b", fontsize=20)
    page.draw_line((100, 203), (150, 203), color=(0, 0, 0), width=1)
    page.insert_text((100, 222), "c", fontsize=20)
    p = extract(_save(doc, tmp_path))[0]
    assert not any(r"\frac" in f.latex for f in p.formulas)


def test_korean_words_around_fraction_are_not_in_formula(tmp_path):
    """'따라서 확률 P = 1/6 이다' 처럼 문장 속 분수는 한글 낱말을 빼고 식만 묶는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    kfont = pymupdf.Font("korea")
    tw.append((100, 305.5), "따라서 확률", font=kfont, fontsize=18)
    x = _write(tw, 100 + kfont.text_length("따라서 확률 ", fontsize=18), 305.5, "P =", 18)
    page.draw_rect(pymupdf.Rect(x + 5, 299.4, x + 19, 300.6), color=None, fill=(0, 0, 0))
    _write(tw, x + 8, 292, "1", 18)
    _write(tw, x + 8, 317, "6", 18)
    tw.append((x + 24, 305.5), "이다", font=kfont, fontsize=18)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == [r"P = \frac{1}{6}"]


@pytest.mark.parametrize("text", ["✓ x = 3", "✔x = 3"])
def test_check_mark_alone_is_a_bullet(text):
    """체크 표시 ✓·✔는 수식 기호로 쓰이지 않으므로 혼자 있어도 글머리표다. ('판단 못 함'으로 알리지 않는다)
    (내장 글꼴에 ✓ 글자가 없어서 PDF 대신 줄을 직접 만들어 판단만 본다)"""
    line = Line(text, pymupdf.Rect(44, 160, 140, 180))
    assert _bullet_kind(line, [line]) == "bullet"


def test_check_mark_list_of_words_is_not_formulas(tmp_path):
    """'√ IoT', '√ AI' 처럼 체크 표시 목록의 낱말은 글머리표를 뗀 뒤 수식으로 남기지 않는다."""
    doc = pymupdf.open()
    _dash_lines(doc.new_page(width=960, height=540), [("√", "IoT", "tiro"), ("√", "AI", "tiro"), ("√", "5G", "tiro")])
    assert extract(_save(doc, tmp_path))[0].formulas == []


def test_check_mark_list_of_hyphen_or_slash_words_is_not_formulas(tmp_path):
    """'√ Wi-Fi', '√ TCP/IP' 처럼 낱말 속에 '-'·'/'가 있어도 체크 표시 목록의 낱말이다. 수식으로 남기지 않는다.
    같은 목록의 진짜 식('√ A + B')은 그대로 수식으로 남는다."""
    doc = pymupdf.open()
    _dash_lines(doc.new_page(width=960, height=540),
                [("√", "Wi-Fi", "tiro"), ("√", "TCP/IP", "tiro"), ("√", "A + B", "tiro")])
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["A + B"]
    assert p.fragments == [] and p.unsure_bullet == []


def test_tall_drawn_parentheses_are_not_put_into_lines(tmp_path):
    """분수처럼 두 줄 높이를 감싸는 큰 괄호 도형은 줄마다 넣지 않는다. (줄마다 넣으면 'a)' '(b' 처럼 원문이 깨진다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((120, 190), "a", fontsize=20)
    page.insert_text((120, 230), "b", fontsize=20)
    _drawn_paren_pair(page, 105, 145, 170, 236, w=10)
    page = pymupdf.open(_save(doc, tmp_path))[0]
    parens = _drawn_parens(page.get_drawings())
    assert len(parens) == 1                       # 괄호로는 알아본다 (분수 다시 묶기에서 쓴다)
    assert sorted(l.text for l in _lines_with_scripts(page, parens)) == ["a", "b"]


def test_korean_subscript_in_formula_blocks_rebuild(tmp_path):
    """식 안의 작은 한글 첨자(V_최대)는 문장 글자가 아니다. 빼고 묶으면 'a/b = V' 라는 틀린 식이 되므로 묶지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    page.draw_rect(pymupdf.Rect(300, 299.4, 326, 300.6), color=None, fill=(0, 0, 0))
    _centered(tw, 300, 26, 292, "a", 18)
    _centered(tw, 300, 26, 317, "b", 18)
    x = _write(tw, 332, 305.5, "= V", 18)
    tw.append((x, 310), "최대", font=pymupdf.Font("korea"), fontsize=11)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert not any(r"\frac" in f.latex for f in p.formulas)


def _korean_subscript_fraction(page, frac_first: bool):
    """'V_최대 = a/b'(frac_first=False) 또는 'a/b = V_최대'(True): 분수선 위아래 a·b, 본 줄 V와 작은 한글 첨자 '최대'."""
    tw = pymupdf.TextWriter(page.rect)
    kfont = pymupdf.Font("korea")
    x = 300.0
    if not frac_first:
        x = _write(tw, x, 305.5, "V", 18)
        tw.append((x, 310), "최대", font=kfont, fontsize=11)
        x = _write(tw, x + kfont.text_length("최대", fontsize=11) + 3, 305.5, "=", 18) + 5
    page.draw_rect(pymupdf.Rect(x, 299.4, x + 26, 300.6), color=None, fill=(0, 0, 0))
    _centered(tw, x, 26, 292, "a", 18)
    _centered(tw, x, 26, 317, "b", 18)
    if frac_first:
        x = _write(tw, x + 32, 305.5, "= V", 18)
        tw.append((x, 310), "최대", font=kfont, fontsize=11)
    tw.write_text(page)


@pytest.mark.parametrize("frac_first", [False, True], ids=["V최대=a/b", "a/b=V최대"])
def test_unrebuilt_fraction_is_reported_not_dropped(tmp_path, monkeypatch, frac_first):
    """작은 한글 첨자 때문에 다시 묶지 않은 분수(V_최대 = a/b)는 아무 말 없이 빠지지 않고 '확인 필요' 조각으로 알린다.
    (틀린 식으로 묶지 않는 것은 test_korean_subscript_in_formula_blocks_rebuild 가 지킨다)"""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    doc = pymupdf.open()
    _korean_subscript_fraction(doc.new_page(width=960, height=540), frac_first)
    path = _save(doc, tmp_path)
    p = extract(path)[0]
    assert p.formulas == []
    assert len(p.fragments) == 1
    frag = p.fragments[0]
    assert "a/b" in frag and "최대" in frag and "V" in frag and "=" in frag
    from app.services.pipeline import FRAGMENT_MESSAGE, run
    notices = run(path, "t")["pages"][0]["notices"]
    assert [n["items"] for n in notices if n["message"] == FRAGMENT_MESSAGE] == [[frag]]


def _scattered(page, pieces, x=100.0, base=300.0, size=20.0):
    """글자를 한 글자씩 오른쪽부터 거꾸로 써서, PyMuPDF가 글자마다 줄을 새로 열게 한다. (수치해석 14쪽 수식과 같은 짜임)
    pieces: (글자들, 'base'|'sub') 목록을 x 부터 왼쪽에서 오른쪽으로 늘어놓는다. 첨자는 0.6배 크기로 바닥선보다 0.3배 아래.
    ' '는 글자 크기 0.4배 틈. 끝난 x 를 돌려준다."""
    font = pymupdf.Font("tiro")
    glyphs = []
    # 'sup': 위첨자(0.6배, 0.47배 위), 'supsub': 위첨자 안의 아래첨자(0.5배, 0.32배 위. 수치해석 4쪽 e^{−x_i} 의 i)
    places = {"base": (1.0, 0.0), "sub": (0.6, 0.3), "sup": (0.6, -0.47), "supsub": (0.5, -0.32)}
    for text, kind in pieces:
        scale, drop = places[kind]
        s, y = scale * size, base + drop * size
        for ch in text:
            if ch == " ":
                x += 0.4 * size
                continue
            glyphs.append((x, y, ch, s))
            x += font.text_length(ch, fontsize=s)
    tw = pymupdf.TextWriter(page.rect)
    for gx, gy, ch, s in sorted(glyphs, key=lambda g: -g[0]):
        tw.append((gx, gy), ch, font=font, fontsize=s)
    tw.write_text(page)
    return x


def test_formula_written_one_glyph_at_a_time_is_found(tmp_path):
    """글자가 하나씩 따로 한 줄로 뽑히는 식('0 = f(x_i) + g(x_i)')도 위치로 다시 한 줄로 모아 수식으로 읽는다.
    (수치해석 14쪽: 글자마다 줄이 갈려 식이 아무 말 없이 빠지던 것)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _scattered(page, [("0 = f(x", "base"), ("i", "sub"), (") + g(x", "base"), ("i", "sub"), (")", "base")])
    path = _save(doc, tmp_path)
    assert len(_lines_with_scripts(pymupdf.open(path)[0])) > 5     # 정말로 글자마다 줄이 갈렸는지
    p = extract(path)[0]
    assert [f.latex for f in p.formulas] == ["0 = f(x_{i}) + g(x_{i})"]
    assert p.fragments == []


def test_subscript_inside_superscript_is_kept(tmp_path):
    """위첨자 안의 아래첨자(e^{−x_i} 의 i)는 위첨자에 섞지 않고 _{ } 로 감싼다.
    (수치해석 4쪽: 'e^{−xi}'로 뽑혀 '마이너스 x i 제곱'으로 읽히며 아래첨자가 사라졌다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _scattered(page, [("x", "base"), ("i+1", "sub"), (" = e", "base"), ("−x", "sup"), ("i", "supsub")])
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["x_{i+1} = e^{−x_{i}}"]


def test_fraction_with_subscripts_written_one_glyph_at_a_time_is_rebuilt(tmp_path):
    """분자·분모와 본 줄에 한 단계 첨자가 있는 분수('x_{i+1} = x_i - f(x_i)/g(x_i)')도 첨자를 _{ } 로 붙여 다시 묶는다.
    (수치해석 14쪽. 2026-11-20 전에는 묶지 않고 '확인 필요' 조각 'xi+1 = xi - f(xi)/g(xi)'로만 알렸다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    size, base = 20.0, 300.0
    axis = base - 0.3 * size
    x = _scattered(page, [("x", "base"), ("i+1", "sub"), (" = x", "base"), ("i", "sub"), (" - ", "base")], base=base)
    end = max(_scattered(page, [("f(x", "base"), ("i", "sub"), (")", "base")], x + 2, axis - 0.35 * size),
              _scattered(page, [("g(x", "base"), ("i", "sub"), (")", "base")], x + 2, axis + 0.95 * size))
    page.draw_rect(pymupdf.Rect(x, axis - 0.6, end + 2, axis + 0.6), color=None, fill=(0, 0, 0))
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == [r"x_{i+1}= x_{i}- \frac{f(x_{i})}{g(x_{i})}"]
    assert p.fragments == []


def test_glyph_row_above_long_fraction_bar_is_reported_not_read(tmp_path):
    """다시 모은 줄 바로 아래에 분수로 알아보지 못한 긴 분수선이 있으면 그 줄은 분자다. 혼자 수식으로 읽지 않고 '확인 필요'로 알린다.
    (수치해석 23쪽: 분자 '10^{-6}(50)(-4.579)'가 따로 수식으로 읽히던 것)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    end = _scattered(page, [("y = 3 + 2", "base")])
    page.draw_rect(pymupdf.Rect(90, 308, max(end + 10, 270), 309), color=None, fill=(0, 0, 0))   # 길이 180pt 넘는 선
    p = extract(_save(doc, tmp_path))[0]
    assert p.formulas == []
    assert p.fragments == ["y = 3 + 2"]


# ---------------------------------------------------------------- 4) 그래프 옆 범례, 원본 이미지 지문

PIE_COLORS = [(0.16, 0.42, 0.75), (0.9, 0.49, 0.13), (0.3, 0.65, 0.35), (0.78, 0.25, 0.3)]


def _pie(page, center=(330, 290), r=150, shares=(52, 27, 15, 6), colors=PIE_COLORS):
    """조각마다 색을 칠한 원그래프. 조각 안에 % 글자. (통계학_01 2쪽과 같은 짜임)"""
    c = pymupdf.Point(center)
    start = 0.0
    for share, color in zip(shares, colors):
        sweep = 360 * share / 100
        point = c + (r * math.cos(math.radians(start)), r * math.sin(math.radians(start)))
        page.draw_sector(c, point, sweep, color=None, fill=color)
        mid = math.radians(start + sweep / 2)
        page.insert_text((c.x + 0.6 * r * math.cos(mid) - 10, c.y + 0.6 * r * math.sin(mid)), f"{share}%", fontsize=12)
        start += sweep


def _legend(page, x, y, labels, colors=PIE_COLORS, across=False, size=16, step=28):
    """범례: 작은 색 칸 + 오른쪽 글자. across=True 면 가로로 늘어놓는다."""
    for k, (label, color) in enumerate(zip(labels, colors)):
        x0, y0 = (x + k * 110, y) if across else (x, y + k * step)
        page.draw_rect(pymupdf.Rect(x0, y0, x0 + size, y0 + size), color=None, fill=color)
        page.insert_text((x0 + size + 8, y0 + size - 3), label, fontsize=14, fontname=KOREAN)


def test_pie_chart_legend_is_part_of_the_figure(tmp_path):
    """원그래프 옆의 작은 범례 칸과 글자는 그래프 영역에 들어간다. (따로 버리면 어느 조각이 무엇인지 알 수 없다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page)
    _legend(page, 530, 234, ["전공 필수 52%", "취업 준비 27%", "흥미 15%", "기타 6%"])
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    assert figs[0].bbox[2] >= 640   # 범례 글자 끝까지
    joined = " ".join(figs[0].inner_text)
    for label in ("전공", "취업", "흥미", "기타"):
        assert label in joined


def test_bar_chart_legend_above_is_part_of_the_figure(tmp_path):
    """막대그래프 위에 가로로 늘어놓은 범례도 그래프 영역에 들어간다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _bar_chart(page, 140, 160, 800, 440)
    page.draw_rect(pymupdf.Rect(150, 300, 180, 440), color=None, fill=PIE_COLORS[1])   # 두 번째 계열 막대
    _legend(page, 300, 120, ["2025년", "2026년"], colors=[(0.2, 0.4, 0.75), PIE_COLORS[1]], across=True)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and figs[0].bbox[1] <= 125
    assert "2025년" in " ".join(figs[0].inner_text) and "2026년" in " ".join(figs[0].inner_text)


def _small_bar_chart(page, x0, y0, w, h, colors):
    """작은 막대그래프: 축 + 색이 다른 막대 두 계열."""
    page.draw_line((x0, y0 + h), (x0, y0), color=(0, 0, 0))
    page.draw_line((x0, y0 + h), (x0 + w, y0 + h), color=(0, 0, 0))
    for i in range(4):
        for s, color in enumerate(colors):
            bx = x0 + 10 + i * (w - 20) / 4 + s * 18
            page.draw_rect(pymupdf.Rect(bx, y0 + h - 20 - 15 * ((i + s) % 4), bx + 16, y0 + h), color=None, fill=color)


def test_touching_charts_are_not_merged_and_keep_their_own_legend(tmp_path):
    """4pt 떨어져 붙어 있는 그래프들(곤충생태학 72쪽처럼)은 범례를 합쳐도 서로 한 그림이 되지 않는다.
    범례는 색이 맞는 자기 그래프에만 들어간다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    left, right = PIE_COLORS[:2], PIE_COLORS[2:]
    _small_bar_chart(page, 42, 300, 206, 126, left)
    _small_bar_chart(page, 252, 300, 206, 126, right)
    _legend(page, 60, 262, ["사망률", "출생률"], colors=left, across=True)
    _legend(page, 270, 262, ["이입", "이출"], colors=right, across=True)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 2
    a, b = (" ".join(f.inner_text) for f in figs)
    assert "사망률" in a and "출생률" in a and "이입" not in a
    assert "이입" in b and "이출" in b and "사망률" not in b
    assert figs[0].bbox[2] < figs[1].bbox[0]   # 영역이 서로 겹치지 않는다


def test_four_touching_small_graphs_stay_four(tmp_path):
    """범례 없이 붙어 있는 작은 그래프 4개는 4개 그대로. (곤충생태학 72쪽)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    for x in (42, 252, 512, 722):
        _small_bar_chart(page, x, 345, 206, 126, PIE_COLORS[:2])
    assert len(extract(_save(doc, tmp_path))[0].figures) == 4


def test_legend_between_two_charts_is_not_merged(tmp_path):
    """같은 색을 쓰는 두 그래프 한가운데에 놓인 범례는 어느 그래프 것인지 알 수 없으므로 합치지 않는다.
    (잘못 합치면 다른 그래프의 항목 이름으로 설명하게 된다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page, center=(200, 290), r=120)   # 오른쪽 끝 320
    _pie(page, center=(570, 290), r=120)   # 왼쪽 끝 450. 범례(360~412)에서 두 그래프까지 거리가 비슷하다
    _legend(page, 360, 240, ["전공", "취업", "흥미", "기타"])
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 2
    assert all("전공" not in " ".join(f.inner_text) for f in figs)


def test_same_color_bullet_squares_are_not_a_legend(tmp_path):
    """그래프 옆의 같은 색 네모 글머리표 목록은 범례가 아니다. (본문 글이 그림 글자로 섞이지 않게)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page)
    blue = PIE_COLORS[0]
    _legend(page, 530, 234, ["표본은 무작위로 뽑았다", "응답률은 높았다", "중복 응답은 뺐다"], colors=[blue, blue, blue])
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and figs[0].bbox[2] < 500


def test_figure_remembers_its_source_image(tmp_path):
    """같은 원본 이미지 위에 표시(강조 상자)를 더한 그림은 잘라 낸 그림은 달라도 원본 지문이 같다.
    도형으로 그린 그림은 원본 이미지가 없으므로 빈 글자."""
    photo = _image(400, 280, seed=3)
    doc = pymupdf.open()
    for i in range(2):
        page = doc.new_page(width=960, height=540)
        page.insert_image(pymupdf.Rect(280, 150, 680, 430), stream=photo)
    doc[1].draw_rect(pymupdf.Rect(300, 200, 420, 300), color=(1, 0, 0), width=3)   # 강조 상자
    _bar_chart(doc.new_page(width=960, height=540))
    pages = extract(_save(doc, tmp_path))
    first, marked = pages[0].figures[0], pages[1].figures[0]
    assert first.source_digest and first.source_digest == marked.source_digest
    assert first.png != marked.png
    vector = [f for f in pages[2].figures if f.kind == "vector"]
    assert vector and vector[0].source_digest == ""


def test_legend_is_not_merged_when_it_would_pull_in_body_text(tmp_path):
    """범례를 합치면 본문 문장이 그림 안으로 들어오는 경우는 합치지 않는다.
    (문장이 잘라 낸 그림에서 잘리고, '그림 속 글자'로 AI에게 가고, 숫자 대조의 근거가 되므로)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page, center=(250, 290), r=150)
    page.insert_text((420, 160), "본문 문장 2024년 조사", fontsize=14, fontname=KOREAN)
    _legend(page, 420, 380, ["전공", "취업", "흥미", "기타"], step=22)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and "본문" not in " ".join(figs[0].inner_text)


def test_sparse_vertical_legend_is_merged(tmp_path):
    """색 칸이 작고 칸 사이가 글자 높이만큼 벌어진 세로 범례도 한 범례로 보고 합친다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page)
    _legend(page, 530, 200, ["전공 필수", "취업 준비", "흥미", "기타"], size=10, step=36)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and "취업 준비" in " ".join(figs[0].inner_text)


def test_wide_legend_below_small_pie_is_merged(tmp_path):
    """작은 원그래프 아래의 넓은 가로 범례: 끝 칸이 그래프에서 멀어도, 가장 가까운 칸이 가까우면 합친다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page, center=(330, 250), r=80)   # 250~410
    for k, (label, color) in enumerate(zip(["전공", "취업", "흥미", "기타"], PIE_COLORS)):
        x = 40 + k * 100   # 왼쪽 끝 칸은 그래프에서 150pt 넘게 떨어져 있다
        page.draw_rect(pymupdf.Rect(x, 350, x + 16, 366), color=None, fill=color)
        page.insert_text((x + 24, 363), label, fontsize=14, fontname=KOREAN)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    assert all(label in " ".join(figs[0].inner_text) for label in ("전공", "취업", "흥미", "기타"))


def _two_line_chart(page, x0=140, y0=140, x1=560, y1=420, colors=PIE_COLORS[:2]):
    """축 + 색이 다른 꺾은선 두 개 + 점."""
    page.draw_line((x0, y1), (x0, y0), color=(0, 0, 0))
    page.draw_line((x0, y1), (x1, y1), color=(0, 0, 0))
    for s, color in enumerate(colors):
        pts = [pymupdf.Point(x0 + 20 + i * (x1 - x0 - 40) / 5, y1 - 40 - 30 * ((i + 2 * s) % 5) - 20 * s) for i in range(6)]
        page.draw_polyline(pts, color=color, width=2.5)
        for p in pts:
            page.draw_circle(p, 3, color=color, fill=color)


def _line_legend(page, x, y, labels, colors=PIE_COLORS[:2], step=28, marker=True):
    """꺾은선그래프 범례: 짧은 선(가운데 점) + 오른쪽 글자."""
    for k, (label, color) in enumerate(zip(labels, colors)):
        cy = y + k * step
        page.draw_line((x, cy), (x + 24, cy), color=color, width=2.5)
        if marker:
            page.draw_circle((x + 12, cy), 3, color=color, fill=color)
        page.insert_text((x + 32, cy + 5), label, fontsize=14, fontname=KOREAN)


@pytest.mark.parametrize("marker", [True, False], ids=["점 있음", "선만"])
def test_line_chart_legend_is_part_of_the_figure(tmp_path, marker):
    """꺾은선그래프의 범례(색 칸 대신 짧은 선)도 그래프 영역에 합친다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _two_line_chart(page)
    _line_legend(page, 600, 240, ["출생률", "사망률"], marker=marker)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    joined = " ".join(figs[0].inner_text)
    assert "출생률" in joined and "사망률" in joined


def test_same_color_short_lines_next_to_line_chart_are_not_a_legend(tmp_path):
    """꺾은선그래프 옆의 같은 색 짧은 선 + 글자 목록은 범례가 아니다. (칸마다 색이 달라야 범례)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _two_line_chart(page)
    blue = PIE_COLORS[0]
    _line_legend(page, 600, 240, ["밑줄 친 본문 하나", "밑줄 친 본문 둘"], colors=[blue, blue], marker=False)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and figs[0].bbox[2] < 590


def _left_legend(page, x, y, labels, colors=PIE_COLORS, across=False, size=16, step=28, item_w=110):
    """글자가 왼쪽에 있는 범례: '전공 ■'. x 는 색 칸의 왼쪽 끝 (가로면 첫 칸)."""
    font = pymupdf.Font(KOREAN)
    for k, (label, color) in enumerate(zip(labels, colors)):
        sx, sy = (x + k * item_w, y) if across else (x, y + k * step)
        page.draw_rect(pymupdf.Rect(sx, sy, sx + size, sy + size), color=None, fill=color)
        # 띄어쓴 글자는 잰 폭보다 넓게 찍힌다. 1.2배로 잡아 글자가 색 칸에 겹치지 않게 (틈 약 8~14pt)
        page.insert_text((sx - 8 - 1.2 * font.text_length(label, 14), sy + size - 3), label, fontsize=14, fontname=KOREAN)


def test_legend_with_labels_on_the_left_is_merged(tmp_path):
    """글자가 색 칸 왼쪽에 있는 세로 범례도 그래프 영역에 합친다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page, center=(650, 290))   # 500~800
    _left_legend(page, 470, 234, ["전공 필수", "취업 준비", "흥미", "기타"])
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    joined = " ".join(figs[0].inner_text)
    assert all(label in joined for label in ("전공 필수", "취업 준비", "흥미", "기타"))


def test_across_legend_with_labels_on_the_left_keeps_each_label(tmp_path):
    """'전공 ■  취업 ■' 처럼 글자가 왼쪽에 있는 가로 범례: 첫 칸이 다음 항목 글자를 제 것으로 가져가지 않고,
    맨 앞 글자까지 그림에 들어간다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _pie(page, center=(330, 260), r=120)   # 140~380, 210~330
    # 칸 사이를 좁게: 첫 칸 오른쪽 약 14.4pt 뒤에 다음 항목 글자('취업')가 있다. 자기 글자('전공')는 왼쪽 약 13.6pt
    # 양쪽 모두 글자로 잇는 거리 안이다. 더 붙어 있는 자기 글자를 고르는지 본다
    _left_legend(page, 260, 400, ["전공", "취업", "흥미", "기타"], across=True, item_w=72)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    joined = " ".join(figs[0].inner_text)
    assert all(label in joined for label in ("전공", "취업", "흥미", "기타"))


def _underlined(page, x, y, parts, size=11):
    """본문 한 줄. parts = [(낱말, 밑줄 색 또는 None)]. 밑줄은 글자 바닥선 1.5pt 아래 0.8pt 선."""
    font = pymupdf.Font(KOREAN)
    for word, color in parts:
        width = font.text_length(word, size)
        page.insert_text((x, y), word, fontsize=size, fontname=KOREAN)
        if color:
            page.draw_line((x, y + 1.5), (x + width, y + 1.5), color=color, width=0.8)
        page.insert_text((x + width, y), " ", fontsize=size, fontname="helv")   # 낱말을 가르는 빈칸 글자
        x += width + 3


@pytest.mark.parametrize("layout", ["옆 세로", "아래 한 줄"])
def test_colored_underlines_in_body_text_are_not_a_line_legend(tmp_path, layout):
    """본문에서 계열 색으로 밑줄 친 낱말('출생률', '사망률')은 꺾은선 범례가 아니다. 본문 문장이 그림에 들어오면 안 된다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _two_line_chart(page)   # 140~560, 140~420
    blue, orange = PIE_COLORS[:2]
    if layout == "옆 세로":
        _underlined(page, 600, 250, [("출생률", blue), ("은", None), ("감소", None)])
        _underlined(page, 600, 270, [("사망률", orange), ("은", None), ("감소", None)])
    else:
        _underlined(page, 150, 442, [("출생률", blue), ("은", None), ("감소", None),
                                     ("사망률", orange), ("은", None), ("감소", None)])
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and "감소" not in " ".join(figs[0].inner_text)
    assert figs[0].bbox[2] < 590 and figs[0].bbox[3] < 432


def test_line_legend_with_hollow_marker_is_merged(tmp_path):
    """가운데 점이 속이 흰 동그라미인 꺾은선 범례(엑셀·matplotlib에서 흔함)도 합친다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _two_line_chart(page)
    for k, (label, color) in enumerate(zip(["출생률", "사망률"], PIE_COLORS[:2])):
        cy = 240 + k * 28
        page.draw_line((600, cy), (624, cy), color=color, width=2.5)
        page.draw_circle((612, cy), 3.5, color=color, fill=(1, 1, 1), width=1.5)
        page.insert_text((632, cy + 5), label, fontsize=14, fontname=KOREAN)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and "사망률" in " ".join(figs[0].inner_text)


def test_touching_line_charts_keep_their_own_line_legend(tmp_path):
    """붙어 있는 꺾은선그래프 둘은 선 범례를 합쳐도 한 그림이 되지 않고, 범례는 제 그래프로 간다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _two_line_chart(page, 40, 200, 460, 480, colors=PIE_COLORS[:2])
    _two_line_chart(page, 464, 200, 884, 480, colors=PIE_COLORS[2:])
    for x, labels, colors in ((80, ["출생률", "사망률"], PIE_COLORS[:2]), (504, ["이입", "이출"], PIE_COLORS[2:])):
        for k, (label, color) in enumerate(zip(labels, colors)):
            lx = x + k * 120
            page.draw_line((lx, 170), (lx + 24, 170), color=color, width=2.5)
            page.insert_text((lx + 32, 175), label, fontsize=14, fontname=KOREAN)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 2
    a, b = (" ".join(f.inner_text) for f in figs)
    assert "출생률" in a and "사망률" in a and "이입" not in a
    assert "이입" in b and "이출" in b and "출생률" not in b


def test_many_small_shapes_next_to_chart_keep_legend_search_quick(tmp_path):
    """그래프 옆에 작은 도형이 수천 개(외곽선 글자, 점무늬 배경) 있어도 범례 찾기는 금방 끝난다.
    (이런 쪽은 PyMuPDF의 표 찾기·도형 묶기 자체가 수십 초 걸려서, extract() 전체가 아니라 범례 찾기만 잰다.
    extract() 전체 속도는 11절 test_page_with_thousands_of_isolated_dots_is_quick 에서 본다)"""
    import time
    from app.services.pdf.figures import _with_legends
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _two_line_chart(page)
    shape = page.new_shape()   # 도형 하나씩 draw_rect 하면 느려서 한꺼번에 그린다 (그래도 도형은 3000개)
    for i in range(3000):
        x, y = 580 + (i % 60) * 6, 20 + (i // 60) * 10
        shape.draw_rect(pymupdf.Rect(x, y, x + 4, y + 4))
        shape.finish(color=None, fill=(0.5, 0.5, 0.5))
    shape.commit()
    page = pymupdf.open(_save(doc, tmp_path))[0]
    drawings = page.get_drawings()
    start = time.perf_counter()
    _with_legends(page, [pymupdf.Rect(140, 140, 560, 420)], [], drawings)
    assert time.perf_counter() - start < 1


# ---------------------------------------------------------------- 8) 코드 리뷰에서 찾은 것 (글자마다 갈린 줄, 밑줄)

def test_check_mark_on_its_own_line_is_still_a_bullet(tmp_path):
    """체크 표시가 낱말과 따로 한 줄로 뽑혀도('√' 줄 + 'IoT' 줄) 다시 모은 줄에 글머리표 규칙을 똑같이 쓴다.
    '√ IoT', '√ Wi-Fi'는 수식이 아니고, '√ A + B'는 기호를 뗀 'A + B'만 수식이다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    kfont = pymupdf.Font("korea")
    for i, rest in enumerate(["IoT", "Wi-Fi", "A + B"]):
        y = 175 + 36 * i
        for x, text, font in ((44 + kfont.text_length("√", fontsize=20) + 6, rest, pymupdf.Font("tiro")), (44, "√", kfont)):
            tw = pymupdf.TextWriter(page.rect)   # 낱말을 먼저, 기호를 나중에 써서 기호가 따로 한 줄이 되게
            tw.append((x, y), text, font=font, fontsize=20)
            tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["A + B"]
    assert p.fragments == []


@pytest.mark.parametrize("word", ["Force", "F"])
def test_underlined_word_in_formula_line_keeps_formula(tmp_path, word):
    """식 줄의 낱말에 밑줄을 긋고 바로 아래에 설명 줄이 있으면, 밑줄은 분수선이 아니다.
    (아래 줄이 밑줄 끝을 넘어 이어지므로 분모가 아니다) 식은 그대로 읽고 뒤섞인 조각을 만들지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    font = pymupdf.Font("tiro")
    tw = pymupdf.TextWriter(page.rect)
    tw.append((100, 200), word + " = m × a", font=font, fontsize=20)
    tw.append((100, 224), "where m is mass and a is acceleration", font=font, fontsize=20)
    tw.write_text(page)
    page.draw_rect(pymupdf.Rect(99, 203, 101 + font.text_length(word, fontsize=20), 204), color=None, fill=(0, 0, 0))
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == [word + " = m × a"]
    assert p.fragments == []


def test_glyph_row_continued_by_ordinary_text_is_not_read_alone(tmp_path):
    """글자마다 갈린 'x = 4' 바로 뒤에 보통 줄 '+ 3y - 2z = 10'이 이어지면 'x = 4'는 식의 앞부분일 뿐이다.
    따로 수식으로 읽지 않는다. ('확인 필요'로 알린다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    x = _scattered(page, [("x = 4", "base")])
    tw = pymupdf.TextWriter(page.rect)
    tw.append((x + 4, 300), "+ 3y - 2z = 10", font=pymupdf.Font("tiro"), fontsize=20)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert "x = 4" not in [f.latex for f in p.formulas]
    assert "x = 4" in p.fragments


def test_big_operator_does_not_turn_row_into_scripts(tmp_path):
    """줄 맨 앞의 큰 ∑ 하나 때문에 뒤 보통 글자를 모두 첨자로 보지 않는다. ('∑_{xi = 5}'로 읽히던 것)
    큰 연산자가 든 줄은 범위(첨자) 자리를 알 수 없으므로 수식으로 읽지 않고 '확인 필요'로 알린다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    tw.append((100, 304), "∑", font=pymupdf.Font("tiro"), fontsize=32)
    tw.write_text(page)
    _scattered(page, [("x", "base"), ("i", "sub"), (" = 5", "base")], x=100 + pymupdf.Font("tiro").text_length("∑", fontsize=32) + 2)
    p = extract(_save(doc, tmp_path))[0]
    assert not any(f.latex.startswith("∑_{") for f in p.formulas)
    assert p.formulas == []
    assert len(p.fragments) == 1 and "x_{i} = 5" in p.fragments[0]


def test_many_single_glyph_lines_are_quick(tmp_path):
    """한 글자짜리 줄이 아주 많아도(좁은 세로 칸에 4천 개) 오래 걸리지 않는다."""
    import time
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=5400)
    tw = pymupdf.TextWriter(page.rect)
    font = pymupdf.Font("tiro")
    for k in range(4000):
        tw.append((100 + (k % 4) * 3, 20 + k * 1.3), "1", font=font, fontsize=6 if k % 400 else 40)
    tw.write_text(page)
    path = _save(doc, tmp_path)
    start = time.time()
    extract(path)
    assert time.time() - start < 2.0


def _stacked_scripts(page):
    """'y = x' 뒤에 아래첨자 i 와 위첨자 2 를 같은 자리에 겹쳐 쓴다."""
    font = pymupdf.Font("tiro")
    end = _scattered(page, [("y = x", "base")])
    _scattered(page, [("i", "sub")], x=end)
    tw = pymupdf.TextWriter(page.rect)
    tw.append((end, 291), "2", font=font, fontsize=12)
    tw.write_text(page)


def _crossed(page):
    """'y = 4 + b' 위를 가로지르는 도형 (근호 윗줄처럼)"""
    end = _scattered(page, [("y = 4 + b", "base")])
    page.draw_line((140, 282), (end, 282))


@pytest.mark.parametrize("build,expected", [
    (lambda page: _scattered(page, [("y = 4 +", "base")]), "y = 4 +"),   # 끝이 연산 기호: 뒤가 잘렸다
    (_crossed, "y = 4 + b"),                                              # 도형이 걸친다: 근호 같은 글자가 빠졌다
    (_stacked_scripts, "y = x_{i}^{2}"),                                  # 첨자가 겹쳐 쌓였다
], ids=["끝잘림", "도형걸침", "첨자겹침"])
def test_unsure_glyph_row_is_reported_not_read(tmp_path, build, expected):
    """다시 모은 줄이 틀리게 읽힐 수 있으면 수식으로 읽지 않고 '확인 필요' 조각으로 알린다."""
    doc = pymupdf.open()
    build(doc.new_page(width=960, height=540))
    p = extract(_save(doc, tmp_path))[0]
    assert p.formulas == []
    assert p.fragments == [expected]


def test_symbol_pieces_of_word_split_korean_sentence_are_not_reported(tmp_path):
    """낱말마다 줄이 갈린 한글 문장('면적 : 3 m × 3 m 이다')의 기호 조각은 다시 모아 '확인 필요'로 알리지 않는다.
    (곤충생태학 10쪽)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    x, words = 100.0, []
    for w in ["면적", ":", "3", "m", "×", "3", "m", "이다"]:
        font = pymupdf.Font("korea") if "가" <= w[0] <= "힣" else pymupdf.Font("tiro")
        words.append((x, w, font))
        x += font.text_length(w, fontsize=20) + 5
    tw = pymupdf.TextWriter(page.rect)
    for x, w, font in reversed(words):   # 오른쪽부터 써서 낱말마다 줄이 갈리게
        tw.append((x, 300), w, font=font, fontsize=20)
    tw.write_text(page)
    path = _save(doc, tmp_path)
    assert len(_lines_with_scripts(pymupdf.open(path)[0])) >= 6   # 정말로 낱말마다 줄이 갈렸는지
    p = extract(path)[0]
    assert p.formulas == [] and p.fragments == []


# ---------------------------------------------------------------- 10) 상자와 연결선으로 된 도식 (순서도·조직도)

def _box(page, r, text):
    """글자가 든 테두리 상자 (도식의 한 칸)."""
    page.draw_rect(pymupdf.Rect(r), color=(0, 0, 0), width=1)
    page.insert_text((r[0] + 8, (r[1] + r[3]) / 2 + 5), text, fontsize=12, fontname=KOREAN)


def _arrow(page, a, b):
    """a 에서 b 로 가는 가로·세로 화살표: 선 + 끝의 작은 채운 삼각형."""
    page.draw_line(a, b, color=(0, 0, 0), width=1)
    (ax, ay), (bx, by) = a, b
    if ax == bx:
        d = 1 if by > ay else -1
        head = [(bx - 4, by - 6 * d), (bx, by), (bx + 4, by - 6 * d)]
    else:
        d = 1 if bx > ax else -1
        head = [(bx - 6 * d, by - 4), (bx, by), (bx - 6 * d, by + 4)]
    page.draw_polyline(head, color=(0, 0, 0), fill=(0, 0, 0), closePath=True)


def _org_chart(page):
    """위아래 조직도: 맨 위 상자 하나에서 가로 줄기로 세 갈래, 그 아래에 한 칸씩 더."""
    _box(page, (380, 80, 580, 130), "총장")
    page.draw_line((480, 130), (480, 170), color=(0, 0, 0))
    page.draw_line((230, 170), (730, 170), color=(0, 0, 0))
    for x, name in [(130, "교무처"), (380, "학생처"), (630, "기획처")]:
        page.draw_line((x + 100, 170), (x + 100, 210), color=(0, 0, 0))
        _box(page, (x, 210, x + 200, 260), name)
        page.draw_line((x + 100, 260), (x + 100, 300), color=(0, 0, 0))
        _box(page, (x, 300, x + 200, 350), name[:2] + "팀")


def _flowchart(page):
    """세로 순서도: 상자 넷을 화살표로 잇는다."""
    ys = [60, 150, 240, 330]
    for i, (y, name) in enumerate(zip(ys, ["시작", "입력 받기", "계산", "출력"])):
        _box(page, (380, y, 580, y + 50), name)
        if i:
            _arrow(page, (480, ys[i - 1] + 50), (480, y))


def _flow_rows(page, y0=120, arrows=False):
    """두 줄 순서도: 한 줄에 상자 셋, 줄 끝에서 아래 줄로 내려간다. 화살촉 없이 선만으로 이을 수도 있다."""
    xs = [100, 380, 660]
    link = _arrow if arrows else (lambda p, a, b: p.draw_line(a, b, color=(0, 0, 0)))
    for r, y in enumerate([y0, y0 + 120]):
        for c, x in enumerate(xs):
            _box(page, (x, y, x + 200, y + 60), f"단계 {r * 3 + c + 1}")
            if c:
                link(page, (xs[c - 1] + 200, y + 30), (x, y + 30))
    link(page, (760, y0 + 60), (760, y0 + 120))


def _tree(page):
    """가지 그림: 층마다 가로 줄기로 갈라진다."""
    _box(page, (400, 60, 560, 100), "루트")
    page.draw_line((480, 100), (480, 130), color=(0, 0, 0))
    page.draw_line((240, 130), (720, 130), color=(0, 0, 0))
    for x in (240, 480, 720):
        page.draw_line((x, 130), (x, 160), color=(0, 0, 0))
        _box(page, (x - 80, 160, x + 80, 200), "노드")
        page.draw_line((x, 200), (x, 230), color=(0, 0, 0))
        page.draw_line((x - 60, 230), (x + 60, 230), color=(0, 0, 0))
        for dx in (-60, 60):
            page.draw_line((x + dx, 230), (x + dx, 260), color=(0, 0, 0))
            _box(page, (x + dx - 50, 260, x + dx + 50, 300), "잎")


@pytest.mark.parametrize("draw", [_org_chart, _flowchart, _flow_rows, lambda p: _flow_rows(p, arrows=True), _tree],
                         ids=["조직도", "세로순서도", "선으로이은순서도", "화살표순서도", "가지그림"])
def test_diagram_of_boxes_and_connectors_is_not_a_table(tmp_path, draw):
    """상자와 연결선으로 된 도식을 find_tables()가 표로 잡아도, 빈칸투성이 표가 아니라 그림(도형) 하나로 넘긴다.
    (표로 남으면 스크린리더가 빈칸만 잔뜩 읽고, 그림 설명도 받지 못한다)"""
    doc = pymupdf.open()
    draw(doc.new_page(width=960, height=540))
    path = _save(doc, tmp_path)
    assert pymupdf.open(path)[0].find_tables().tables, "시험 도식이 표로 잡히는 모양이어야 한다"
    p = extract(path)[0]
    assert p.tables == []
    assert [f.kind for f in p.figures] == ["vector"]


def test_table_and_flowchart_on_same_page(tmp_path):
    """표 바로 아래에 순서도가 있으면 표는 표로, 순서도는 그림으로. 표의 '표 1.' 캡션이 순서도에 가까이 있어도
    순서도를 표로 되돌리지 않는다. (캡션은 이웃 표의 것일 수 있으므로 도식 판단에 쓰지 않는다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _grid_table(page, [["구분", "1회", "2회"], ["A", "12", "15"], ["B", "9", "11"]], x0=240, y0=30, col_w=160, row_h=30)
    page.insert_text((240, 150), "표 1. 측정 결과", fontsize=14, fontname=KOREAN)
    _flow_rows(page, y0=190, arrows=True)
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [[["구분", "1회", "2회"], ["A", "12", "15"], ["B", "9", "11"]]]
    assert [f.kind for f in p.figures] == ["vector"]
    assert p.figures[0].bbox[1] >= 180   # 그림은 아래 순서도


def test_real_table_with_boxed_cells_stays_table(tmp_path):
    """선으로 그린 진짜 표에서 강조하려고 칸 몇 개에 따로 상자를 둘러도 도식이 아니다.
    (표 선이 상자에 닿아 연결선처럼 보이지만, 글자 대부분이 상자 밖 보통 칸에 있다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    rows = [["과목", "중간", "기말"], ["국어", "82", "88"], ["수학", "95", "91"], ["영어", "77", "84"]]
    x0, y0, cw, rh = 150, 130, 150, 36
    for r in range(len(rows) + 1):
        page.draw_line((x0, y0 + r * rh), (x0 + 3 * cw, y0 + r * rh), color=(0, 0, 0))
    for c in range(4):
        page.draw_line((x0 + c * cw, y0), (x0 + c * cw, y0 + len(rows) * rh), color=(0, 0, 0))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            page.insert_text((x0 + c * cw + 8, y0 + (r + 1) * rh - 12), text, fontsize=12, fontname=KOREAN)
    for r, c in [(2, 1), (3, 2)]:   # 강조 상자 (칸 안쪽으로 4pt 들여서)
        page.draw_rect(pymupdf.Rect(x0 + c * cw + 4, y0 + r * rh + 4, x0 + (c + 1) * cw - 4, y0 + (r + 1) * rh - 4),
                       color=(0.85, 0.1, 0.1), width=2)
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [rows]
    assert p.figures == []


# ---------------------------------------------------------------- 11) 작은 도형이 많은 쪽의 속도

def _random_shapes(page, seed):
    """크기·모양·자리가 제각각인 도형: 네모(칠함·선만), 가로·세로·비스듬한 선, 곡선, 맞붙은 점 무리, 떨어진 점,
    같은 자리에 두 번 그린 것, 쪽 밖으로 걸친 것."""
    import random
    rnd = random.Random(seed)
    sh = page.new_shape()
    for _ in range(rnd.randint(150, 500)):
        x, y = rnd.uniform(-40, 1000), rnd.uniform(-40, 580)
        kind = rnd.random()
        if kind < 0.35:
            w, h = rnd.choice([(rnd.uniform(1, 8), rnd.uniform(1, 8)), (rnd.uniform(5, 220), rnd.uniform(5, 160))])
            sh.draw_rect(pymupdf.Rect(x, y, x + w, y + h))
            sh.finish(color=None if rnd.random() < 0.5 else (0, 0, 0), fill=(0.4, 0.5, 0.7) if rnd.random() < 0.6 else None)
            if rnd.random() < 0.1:   # 같은 자리에 한 번 더
                sh.draw_rect(pymupdf.Rect(x, y, x + w, y + h))
                sh.finish(color=(0, 0, 0))
        elif kind < 0.7:
            dx, dy = rnd.choice([(rnd.uniform(-300, 300), 0), (0, rnd.uniform(-200, 200)),
                                 (rnd.uniform(-60, 60), rnd.uniform(-60, 60))])
            sh.draw_line((x, y), (x + dx, y + dy))
            sh.finish(color=(0, 0, 0), width=rnd.choice([0.5, 1, 2]))
        elif kind < 0.8:
            sh.draw_bezier((x, y), (x + 20, y - 30), (x + 40, y + 30), (x + rnd.uniform(5, 90), y + rnd.uniform(-20, 20)))
            sh.finish(color=(0.8, 0.2, 0.2))
        else:   # 점 무리: 맞붙은 것(틈 2pt)과 떨어진 것(틈 6pt)
            step = rnd.choice([6, 10])
            for k in range(rnd.randint(2, 30)):
                px, py = x + (k % 6) * step, y + (k // 6) * step
                sh.draw_rect(pymupdf.Rect(px, py, px + 4, py + 4))
                sh.finish(color=None, fill=(0.5, 0.5, 0.5))
    sh.commit()


@pytest.mark.parametrize("seed", range(12))
def test_own_drawing_clusters_match_pymupdf(tmp_path, seed):
    """PyMuPDF cluster_drawings()를 빠르게 다시 쓴 _cluster_drawings()는 결과(묶음 영역과 순서)가 똑같아야 한다."""
    from app.services.pdf.figures import _cluster_drawings
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _random_shapes(page, seed)
    if seed % 3 == 0:   # 차트·범례·표가 섞인 쪽
        _bar_chart(page, 40, 60, 400, 300)
        _pie(page, center=(700, 300), r=120)
        _legend(page, 840, 200, ["가", "나", "다", "라"])
        _grid_table(page, [["가", "나"], ["1", "2"]], x0=100, y0=360, col_w=80, row_h=30)
    page = pymupdf.open(_save(doc, tmp_path))[0]
    drawings = page.get_drawings()
    assert [tuple(r) for r in _cluster_drawings(page, drawings)] == \
        [tuple(r) for r in page.cluster_drawings(drawings=drawings)]


def _isolated_dots(page, n, x0=600, y0=20, step=8):
    """서로 떨어진 4pt 점 n 개 (틈 4pt: PyMuPDF가 이웃으로 보는 3pt보다 멀다). 점무늬 배경·흩뿌린 점 그림처럼."""
    sh = page.new_shape()
    cols = int((940 - x0) // step)
    for i in range(n):
        x, y = x0 + (i % cols) * step, y0 + (i // cols) * step
        sh.draw_rect(pymupdf.Rect(x, y, x + 4, y + 4))
        sh.finish(color=None, fill=(0.5, 0.5, 0.5))
    sh.commit()


def test_page_with_thousands_of_isolated_dots_is_quick(tmp_path):
    """서로 떨어진 작은 점이 수천 개인 쪽도 몇 초 안에 끝난다. (PyMuPDF의 표 찾기·도형 묶기가 점마다 남은 점 전체를 다시
    훑어서 2천 개에 십여 초, 4천 개에 수십 초 걸리던 것) 결과는 그대로: 꺾은선그래프 하나, 표 없음."""
    import time
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _line_chart(page, 40, 120, 540, 400)
    _isolated_dots(page, 2500)
    path = _save(doc, tmp_path)
    start = time.perf_counter()
    p = extract(path)[0]
    assert time.perf_counter() - start < 3
    assert p.tables == [] and [f.kind for f in p.figures] == ["vector"]


def test_dashed_border_table_is_kept_on_page_with_many_dots(tmp_path):
    """점이 많아 표 찾기에서 떨어진 작은 점을 빼더라도, 짧은 조각(3pt, 틈 2pt)을 이어 그린 점선 테두리 표는 그대로 찾는다.
    (조각끼리는 3pt 안으로 붙어 있어서 '떨어진 점'이 아니다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    sh = page.new_shape()
    x0, y0, cw, rh = 60, 130, 150, 36
    rows = [["구분", "1회", "2회"], ["A", "12", "15"], ["B", "9", "11"], ["C", "7", "8"]]

    def dashed(ax, ay, bx, by):
        length, t = max(bx - ax, by - ay), 0.0
        while t < length:
            e = min(t + 3, length)
            sh.draw_line((ax, ay + t), (ax, ay + e)) if ax == bx else sh.draw_line((ax + t, ay), (ax + e, ay))
            sh.finish(color=(0, 0, 0), width=0.8)
            t += 5
    for r in range(len(rows) + 1):
        dashed(x0, y0 + r * rh, x0 + 3 * cw, y0 + r * rh)
    for c in range(4):
        dashed(x0 + c * cw, y0, x0 + c * cw, y0 + len(rows) * rh)
    sh.commit()
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            page.insert_text((x0 + c * cw + 8, y0 + (r + 1) * rh - 12), text, fontsize=12, fontname=KOREAN)
    _isolated_dots(page, 600, x0=600)
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [rows]


def test_page_characters_are_read_once_for_formulas(tmp_path, monkeypatch):
    """수식 찾기는 쪽의 글자 정보(rawdict)를 한 번만 읽는다. (줄 읽기·분수 묶기·글자 줄 모으기가 따로 읽어 쪽마다 2~3번
    읽던 것. 75쪽 강의자료에서 전체 시간의 절반 넘게 이것이었다) 결과는 그대로.
    (PyMuPDF의 find_tables()도 자기 설정으로 따로 한 번 읽는데, 그것은 PyMuPDF 안이라 여기서 세지 않는다)"""
    from app.services.pdf.formulas import _formulas
    doc = pymupdf.open()
    _editor_fraction_line(doc.new_page(width=960, height=540))   # 분수선이 있어 분수 묶기도 글자를 본다
    page = pymupdf.open(_save(doc, tmp_path))[0]
    drawings = page.get_drawings()
    calls = []
    original = pymupdf.Page.get_text

    def counting(self, option="text", *a, **k):
        calls.append(option)
        return original(self, option, *a, **k)
    monkeypatch.setattr(pymupdf.Page, "get_text", counting)
    found, _, _ = _formulas(page, [], drawings)
    assert calls.count("rawdict") == 1
    assert [f.latex for f in found] == [r"\frac{dN}{dt} = rN(1 − \frac{N}{K})"]


# ---------------------------------------------------------------- 12) 코드 리뷰에서 찾은 것 (도식 판단·표 찾기 속도)

def _lined_table(page, rows, shaded=(), x0=120, y0=120, col_w=200, row_h=32):
    """선으로 그린 표: 몇 줄만 바탕색 띠를 칠한다(머리 줄, 줄무늬, 합계 줄). 띠를 먼저 칠하고 그 위에 표 선을 긋는다."""
    width = col_w * len(rows[0])
    for r in shaded:
        page.draw_rect(pymupdf.Rect(x0, y0 + r * row_h, x0 + width, y0 + (r + 1) * row_h), color=None,
                       fill=(0.85, 0.89, 0.96))
    for r in range(len(rows) + 1):
        page.draw_line((x0, y0 + r * row_h), (x0 + width, y0 + r * row_h), color=(0, 0, 0), width=0.8)
    for c in range(len(rows[0]) + 1):
        page.draw_line((x0 + c * col_w, y0), (x0 + c * col_w, y0 + len(rows) * row_h), color=(0, 0, 0), width=0.8)
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            page.insert_text((x0 + c * col_w + 8, y0 + (r + 1) * row_h - 11), text, fontsize=12, fontname=KOREAN)


BANDED_ROWS = [["과목 이름 여기에", "중간 시험 점수", "기말 시험 점수"], ["A", "1", "2"],
               ["응용 선형 대수학", "88 점", "91 점"], ["B", "3", "4"], ["확률과 통계 입문", "77 점", "84 점"]]


@pytest.mark.parametrize("rows,shaded", [
    (BANDED_ROWS, (0, 2, 4)),
    (BANDED_ROWS[:3], (0, 2)),
    ([["지역 이름", "올해 인구 수", "작년 인구 수"], ["서울", "938", "941"], ["합계 (전체 지역)", "1,284 만", "1,290 만"]], (0, 2)),
], ids=["줄무늬", "머리와둘째줄", "머리와합계줄"])
def test_table_with_shaded_bands_stays_table(tmp_path, rows, shaded):
    """머리 줄·줄무늬·합계 줄만 색칠한 선 표는 표다. 칠한 띠들이 서로 떨어져 있고 글자가 띠 안에 많아도,
    띠 테두리를 따라 그은 표 선은 연결선이 아니다. (연결선은 상자 테두리에 거의 직각으로 닿는다)"""
    doc = pymupdf.open()
    _lined_table(doc.new_page(width=960, height=540), rows, shaded)
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [rows]
    assert p.figures == []


def test_table_drawn_cell_by_cell_is_quick(tmp_path):
    """칸마다 따로 네모를 그린 큰 표(오피스 내보내기)에서 도식인지 보는 데 오래 걸리지 않는다. (상자끼리 견주기가 칸 수의 제곱:
    천 칸이면 몇 초). 쪽 전체가 아니라 도식 판단만 잰다. (칸마다 글자를 따로 읽는 _cell_text 가 이런 쪽에서 몇 초 걸리는 것은 예전부터)"""
    import time
    from app.services.pdf.tables import _is_diagram
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    sh = page.new_shape()
    for r in range(40):
        for c in range(25):
            sh.draw_rect(pymupdf.Rect(30 + c * 36, 20 + r * 12.5, 66 + c * 36, 32.5 + r * 12.5))
            sh.finish(color=(0, 0, 0), width=0.5)
    sh.commit()
    for r in range(40):
        for c in range(25):
            page.insert_text((32 + c * 36, 30 + r * 12.5), f"{r}{c}", fontsize=7)
    page = pymupdf.open(_save(doc, tmp_path))[0]
    drawings = page.get_drawings()
    start = time.perf_counter()
    assert not _is_diagram(page, pymupdf.Rect(30, 20, 930, 520), drawings)
    assert time.perf_counter() - start < 0.5


def test_table_is_found_despite_scattered_dots_snapping_its_lines(tmp_path):
    """흩어진 작은 점이 많으면 PyMuPDF가 세로선 위치를 맞출 때(한 축으로만 3pt 안 값을 이어 묶는다) 멀리 있는 점까지 이어 묶어
    표 선을 옮겨서 표를 놓쳤다. 떨어진 작은 점을 빼고 표를 찾으면 표가 보인다. (방법 B가 결과를 바꾸는 경우, 좋은 쪽으로)"""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    rows = [["가", "나", "다"], ["1", "2", "3"], ["4", "5", "6"]]
    xs, ys = [100, 200, 300, 400], [100, 130, 160, 190]
    for x in xs:
        page.draw_line((x, ys[0]), (x, ys[-1]))
    for y in ys:
        page.draw_line((xs[0], y), (xs[-1], y))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            page.insert_text((xs[c] + 5, ys[r] + 20), text, fontsize=10, fontname=KOREAN)
    sh = page.new_shape()
    for k in range(300):   # 왼쪽 끝이 1.25pt씩 늘어나는 떨어진 점 (60 ~ 434pt)
        x, y = 60 + 1.25 * k, 300 + (k % 30) * 15
        sh.draw_rect(pymupdf.Rect(x, y, x + 4, y + 4))
        sh.finish(color=(0.5, 0.5, 0.5), width=0.5)
    sh.commit()
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [rows]


def test_table_with_shaded_bands_and_segment_borders_stays_table(tmp_path):
    """칸 테두리를 칸마다 짧은 선으로 따로 그은 줄무늬 표(워드 내보내기)도 표다. 띠 사이 보통 줄의 세로 선 조각은
    띠 테두리에 직각으로 닿아 연결선처럼 보이지만, 띠 테두리를 따라 그은 가로 선이 있으면 표의 줄이다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    rows, x0, y0, cw, rh = BANDED_ROWS, 120, 120, 200, 32
    for r in (0, 2, 4):
        page.draw_rect(pymupdf.Rect(x0, y0 + r * rh, x0 + 3 * cw, y0 + (r + 1) * rh), color=None, fill=(0.85, 0.89, 0.96))
    for r in range(len(rows)):
        for c in range(3):
            cell = pymupdf.Rect(x0 + c * cw, y0 + r * rh, x0 + (c + 1) * cw, y0 + (r + 1) * rh)
            for a, b in [(cell.tl, cell.tr), (cell.bl, cell.br), (cell.tl, cell.bl), (cell.tr, cell.br)]:
                page.draw_line(a, b, color=(0, 0, 0), width=0.8)
            page.insert_text((cell.x0 + 8, cell.y1 - 11), rows[r][c], fontsize=12, fontname=KOREAN)
    p = extract(_save(doc, tmp_path))[0]
    assert [t.rows for t in p.tables] == [rows]
    assert p.figures == []


# ---------------------------------------------------------------- 그림 속 글자의 순서와 테두리에 걸친 눈금 (2026-11-19)

def test_two_line_box_text_stays_together():
    """흐름도 마름모(도형) 안의 두 줄('찾는 값과' + '같은가?')은 한 덩이로 읽는다.
    옆 상자의 '찾음: 끝'처럼 높이만 비슷한 글자가 두 줄 사이에 끼어들지 않고, 멀리 떨어진 것은 ' · '로 잇는다."""
    from app.services.pdf.figures import _inner_text
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    diamond = pymupdf.Rect(40, 235, 200, 315)
    page.draw_quad(pymupdf.Quad((120, 235), (200, 275), (40, 275), (120, 315)), color=(0, 0, 0))
    page.insert_text((60, 120), "가운데 값 고르기", fontsize=14, fontname=KOREAN)
    page.insert_text((90, 270), "찾는 값과", fontsize=14, fontname=KOREAN)
    page.insert_text((96, 288), "같은가?", fontsize=14, fontname=KOREAN)
    page.insert_text((300, 280), "찾음: 끝", fontsize=14, fontname=KOREAN)
    assert _inner_text(page, page.rect, [diamond]) == ["가운데 값 고르기", "찾는 값과 같은가? · 찾음: 끝"]
    # 도형이 없으면 예전처럼 낱말을 같은 줄끼리 읽는다 (상자인지 알 수 없으므로 묶지 않는다)
    assert "찾는 값과 같은가?" not in _inner_text(page, page.rect)


def test_column_text_is_read_row_by_row():
    """칸을 맞춰 적은 글(MATLAB 출력표처럼)은 행마다 읽는다. 위아래로 붙은 같은 열의 칸을 한 덩이로 묶지 않는다.
    (수치해석 28쪽: 열마다 묶으면 '1 0.5 -0.999023 initial' 같은 행이 흩어진다)"""
    from app.services.pdf.figures import _inner_text
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.draw_rect(pymupdf.Rect(40, 80, 600, 200), color=(0, 0, 0))   # 표를 두른 상자 (줄이 많아 한 덩이로 묶지 않음)
    rows = [["1", "0.5", "-0.999023", "initial"], ["2", "0.485858", "-0.999267", "search"],
            ["3", "0.472", "-0.999501", "search"]]
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            page.insert_text((60 + c * 130, 110 + r * 18), cell, fontsize=12)
    assert _inner_text(page, page.rect, [pymupdf.Rect(40, 80, 600, 200)]) == [
        "1 · 0.5 · -0.999023 · initial", "2 · 0.485858 · -0.999267 · search", "3 · 0.472 · -0.999501 · search"]


def test_axis_title_between_two_charts_goes_to_its_own_chart(tmp_path):
    """나란한 두 그래프 사이 틈에 놓인 축 이름은 옆 그래프로 넓혀 넣지 않는다. 넓힌 뒤에도 두 그림이 겹치지 않는다.
    (곤충생태학 72쪽: 두 번째 그래프의 '밀도'가 첫 그래프에 들어가 서로의 축 이름이 바뀌어 읽혔다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _small_bar_chart(page, 42, 345, 206, 126, PIE_COLORS[:2])
    _small_bar_chart(page, 253, 345, 206, 126, PIE_COLORS[:2])
    page.insert_text((240, 340), "밀도", fontsize=12, fontname=KOREAN)   # 두 번째 그래프 위, 첫 그래프 여백에 닿음
    figs = sorted(extract(_save(doc, tmp_path))[0].figures, key=lambda f: f.bbox[0])
    assert len(figs) == 2
    a, b = (pymupdf.Rect(f.bbox) for f in figs)
    assert not a.intersects(b)
    assert a.y0 >= 340   # 첫 그래프가 두 번째 그래프 위의 '밀도'까지 넓어지지 않는다


def test_axis_labels_on_the_chart_edge_are_kept_whole(tmp_path):
    """도형 그래프의 테두리에 걸친 축 눈금('600', '1천')은 영역에 넣어 잘리지 않게 한다.
    (예전에는 '0', '천'처럼 조각나고, AI가 받는 그림에서도 잘렸다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _bar_chart(page)                                        # 축 140~800, 120~400
    for k, label in enumerate(["0", "600", "1,200"]):     # 세로축 눈금: 오른쪽 끝이 축에 닿음
        page.insert_text((112, 404 - k * 56), label, fontsize=11)
    for k, label in enumerate(["1천", "2천", "1만6천"]):   # 가로축 눈금: 위쪽이 축에 닿음
        page.insert_text((150 + k * 250, 416), label, fontsize=11, fontname=KOREAN)
    page.insert_text((60, 480), "이 그래프는 입력이 커질수록 실행 시간이 늘어나는 모습을 보여 준다.",
                     fontsize=14, fontname=KOREAN)   # 떨어져 있는 본문 문장
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    joined = " ".join(figs[0].inner_text)
    for label in ("600", "1,200", "1천", "2천", "1만6천"):
        assert label in joined
    assert figs[0].bbox[0] < 115 and figs[0].bbox[3] > 410   # 잘라 낸 그림에도 눈금이 들어간다
    assert "실행 시간이" not in joined


def test_long_sentence_touching_chart_edge_is_not_pulled_in(tmp_path):
    """그래프 테두리에 걸쳐 있어도 긴 문장은 눈금이 아니므로 그림 영역을 넓히지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _bar_chart(page)
    page.insert_text((300, 412), "표본은 무작위로 뽑았고 응답률은 높았다", fontsize=12, fontname=KOREAN)
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1 and figs[0].bbox[3] < 410


# ---------------------------------------------------------------- 도형으로 그린 막대·대괄호·천장 기호 (2026-11-19)
# PowerPoint 수식(Cambria Math)은 절댓값 막대와 대괄호도 글자가 아니라 도형 한 쌍으로 그린다.
# 막대가 빠지면 |C|(원소 개수)·|x|(절댓값) 같은 '뜻이 갈리는 자리'가 사라져 뜻 고르기를 하지 못한다.

def _drawn_bar_pair(page, left: float, right: float, top: float, bottom: float, w: float = 1.4):
    """절댓값 막대 한 쌍: 가늘고 긴 네모 둘을 채운 도형 하나. (AI를위한수학 10쪽 P(|X − 𝔼[X]| ≥ a)의 막대와 같은 짜임)"""
    sh = page.new_shape()
    sh.draw_rect(pymupdf.Rect(left, top, left + w, bottom))
    sh.draw_rect(pymupdf.Rect(right - w, top, right, bottom))
    sh.finish(fill=(0, 0, 0), color=None)
    sh.commit()


def _drawn_square_pair(page, left: float, right: float, top: float, bottom: float, kind: str = "[]",
                       w: float = 4.3, t: float = 0.8):
    """대괄호 '[ ]'(kind '[]'), 천장 '⌈ ⌉'('⌈⌉'), 바닥 '⌊ ⌋'('⌊⌋') 한 쌍: 직선만으로 된 닫힌 윤곽 둘을 채운 도형 하나.
    윤곽은 세로 기둥과 위(아래) 팔로 된 다각형이다. (AI를위한수학 3쪽 𝔼[X], 18쪽 ⌈n^{3/4}⌉와 같은 짜임)"""
    top_arm, bottom_arm = kind in "[]⌈⌉", kind in "[]⌊⌋"
    sh = page.new_shape()
    for x0, opening in ((left, True), (right - w, False)):
        stem0, stem1 = (x0, x0 + 1.6) if opening else (x0 + w - 1.6, x0 + w)
        arm_end = x0 + w if opening else x0
        stem_out, stem_in = (stem0, stem1) if opening else (stem1, stem0)
        pts = [(stem_out, top)]
        pts += [(arm_end, top), (arm_end, top + t), (stem_in, top + t)] if top_arm else [(stem_in, top)]
        pts += [(stem_in, bottom - t), (arm_end, bottom - t), (arm_end, bottom)] if bottom_arm else [(stem_in, bottom)]
        pts += [(stem_out, bottom), (stem_out, top)]
        sh.draw_polyline(pts)
    sh.finish(fill=(0, 0, 0), color=None, closePath=True)
    sh.commit()


def _abs_line(page, base=200.0, size=24):
    """'P(|X − E[X]| ≥ a) ≤ 1' 을 괄호·막대·대괄호만 도형으로 그려 쓴다. → 글자로는 'PX − EX ≥ a ≤ 1' 만 뽑힌다."""
    tw = pymupdf.TextWriter(page.rect)
    top, bottom = base - 0.75 * size, base + 0.2 * size
    x = _write(tw, 100, base, "P", size)
    p0 = x
    b0 = x + 8
    x = _write(tw, b0 + 4, base, "X − E", size)
    s0 = x
    x = _write(tw, s0 + 6, base, "X", size)
    _drawn_square_pair(page, s0, x + 6, top, bottom)
    x += 6
    _drawn_bar_pair(page, b0, x + 4, top, bottom)
    x = _write(tw, x + 8, base, " ≥ a", size)
    _drawn_paren_pair(page, p0, x + 8, top, bottom)
    _write(tw, x + 8, base, " ≤ 1", size)
    tw.write_text(page)


def test_drawn_bars_and_brackets_are_restored(tmp_path):
    """도형으로 그린 괄호·막대·대괄호를 모두 알아보고 제자리에 되살린다. 바깥 괄호가 바깥에 온다(P(|…|), P|(…)| 가 아님)."""
    doc = pymupdf.open()
    _abs_line(doc.new_page(width=960, height=540))
    page = pymupdf.open(_save(doc, tmp_path))[0]
    assert sorted(p[3] for p in _drawn_parens(page.get_drawings())) == ["()", "[]", "||"]
    p = extract(_save(doc, tmp_path, "u.pdf"))[0]
    assert [f.latex.replace(" ", "") for f in p.formulas] == ["P(|X−E[X]|≥a)≤1"]


@pytest.mark.parametrize("kind", ["⌈⌉", "⌊⌋"])
def test_drawn_ceil_and_floor_are_restored(tmp_path, kind):
    """천장·바닥 기호도 윗팔·아랫팔 모양으로 가려 되살린다. ('⌈n/2⌉', 대괄호로 잘못 넣지 않는다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    x = _write(tw, 100, 200, "k = ", 24)
    x0 = x
    x = _write(tw, x0 + 8, 200, "n/2", 24)
    _drawn_square_pair(page, x0, x + 8, 182, 205, kind=kind)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex.replace(" ", "") for f in p.formulas] == [f"k={kind[0]}n/2{kind[1]}"]


def test_two_thin_bars_without_text_between_are_not_inserted(tmp_path):
    """막대 모양이어도 사이에 글자가 없으면(장식 선) 넣지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _drawn_bar_pair(page, 100, 140, 185, 204)
    page.insert_text((300, 200), "x = 3", fontsize=20)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["x = 3"]


@pytest.mark.parametrize("text, expected", [
    ("P(ℇ_{1)}≤P(ℇ_{2)}", "P(ℇ_{1})≤P(ℇ_{2})"),     # 첨자 뒤의 닫는 괄호가 첨자 안에 들어간 것
    ("𝔼[𝑋^{𝑘]}", "𝔼[𝑋^{𝑘}]"),
    ("⌈𝑛^{3/4⌉}", "⌈𝑛^{3/4}⌉"),
    ("x^{(n−1)}", "x^{(n−1)}"),                       # 첨자 안에서 짝이 맞는 괄호는 그대로
    ("a_{)}", "a_{)}"),                                # 첨자가 괄호뿐이면 건드리지 않는다
])
def test_unmatched_closer_moves_out_of_script(text, expected):
    from app.services.pdf.formula_lines import _closers_out
    assert _closers_out(text) == expected


def _hbar_chart(page, x0=220, y0=115, x1=820, y1=390, items=(("파이썬", 64), ("C", 41), ("자바", 33))):
    """가로 막대그래프: 틀(축) + 막대 + 막대 끝 값. 항목 이름은 틀 왼쪽에 8pt 떨어뜨려 쓴다. (자료구조_01 4쪽과 같은 짜임)"""
    page.draw_line((x0, y0), (x0, y1), color=(0, 0, 0))
    page.draw_line((x0, y1), (x1, y1), color=(0, 0, 0))
    step = (y1 - y0) / len(items)
    for i, (name, v) in enumerate(items):
        top = y0 + i * step + 10
        page.draw_rect(pymupdf.Rect(x0, top, x0 + v * 8, top + 30), color=None, fill=(0.9, 0.5, 0.1))
        page.insert_text((x0 + v * 8 + 6, top + 20), str(v), fontsize=11)
        w = pymupdf.get_text_length(name, fontname=KOREAN, fontsize=11)
        page.insert_text((x0 - 8 - w, top + 20), name, fontsize=11, fontname=KOREAN)


def test_labels_just_beside_the_chart_are_kept(tmp_path):
    """테두리에 닿지 않아도 바로 옆(EDGE_LABEL_GAP 안)에 나란히 놓인 항목 이름과 단위는 그림에 넣는다.
    (예전에는 가로 막대그래프의 '파이썬'이 잘려 AI가 막대 이름을 추측해야 했다)
    옆으로 비껴 놓인 글자와 멀리 떨어진 글자는 넣지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _hbar_chart(page)
    page.insert_text((777, 405), "(단위: %)", fontsize=10, fontname=KOREAN)           # 틀 아래 7pt
    page.insert_text((40, 105), "학습 언어", fontsize=11, fontname=KOREAN)           # 틀 왼쪽 위로 비껴 놓인 글
    page.insert_text((300, 440), "그림 3. 학생들이 쓰는 언어", fontsize=12, fontname=KOREAN)   # 캡션: 50pt 아래
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    joined = " ".join(figs[0].inner_text)
    for label in ("파이썬", "자바", "64", "(단위: %)"):
        assert label in joined
    assert "학습 언어" not in joined and "학생들이" not in joined
    assert figs[0].bbox[0] < 200 and figs[0].bbox[3] > 400   # 잘라 낸 그림에도 이름과 단위가 들어간다


def test_last_tick_label_centered_on_axis_end_is_kept(tmp_path):
    """맨 끝 눈금 글자는 축 끝을 가운데로 두고 찍혀 절반이 그래프 가로 범위 밖으로 나간다. 그래도 그림에 넣는다.
    (경제학원론 1쪽: '2025'가 잘린 그림에서 '202'로 보여, AI가 '잘려서 확인이 필요하다'고 설명했다)
    글자 가운데가 그래프 범위 밖에 있는 글자는 예전처럼 넣지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _line_chart(page)                     # x 140~800, 아래 축 y=400
    for i, year in enumerate(range(2020, 2026)):
        x = 140 + i * (800 - 140) / 5
        w = pymupdf.get_text_length(str(year), fontsize=11)
        page.insert_text((x - w / 2, 418), str(year), fontsize=11)   # 축 아래 7pt쯤, 점 아래 가운데
    page.insert_text((870, 440), "far", fontsize=11)   # 그래프 오른쪽 아래로 멀리 떨어진 글자
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    w2025 = pymupdf.get_text_length("2025", fontsize=11)
    assert figs[0].bbox[2] >= 800 + w2025 / 2 - 0.5   # 잘라 낸 그림에 '2025'가 다 들어간다
    assert figs[0].bbox[2] < 860                       # 멀리 떨어진 글자는 넣지 않는다
    assert "2025" in " ".join(figs[0].inner_text)


# ---------------------------------------------------------------- 글꼴 글자표가 잘못되어 깨져 뽑힌 글자 (2026-11-20)

class _FakePage:
    """get_texttrace(글자 모양 번호)와 get_text('rawdict')(뽑히는 글자)만 흉내 내는 쪽. chars: [(글자, 모양 번호), …] 한 줄."""

    def __init__(self, chars):
        self.chars = [(c, g, (100.0 + 10 * i, 200.0)) for i, (c, g) in enumerate(chars)]

    def get_texttrace(self):
        return [{"chars": [(ord(c), g, o, (o[0], o[1] - 10, o[0] + 9, o[1])) for c, g, o in self.chars]}]

    def get_text(self, kind):
        assert kind == "rawdict"
        return {"blocks": [{"lines": [{"spans": [{"chars": [{"c": c, "origin": o} for c, _, o in self.chars]}]}]}]}


@pytest.mark.parametrize("chars, expected", [
    ([("𝑉", 1848), ("𝑉", 1853), ("𝑉", 1870), ("(", 5), ("𝑋", 9), (")", 6)], ["𝑉𝑉𝑉"]),   # 'Var' 의 세 모양이 모두 𝑉 로 적힘
    ([("𝑥", 7), ("𝑥", 7)], []),                                                          # 같은 모양이 이어진 것은 정상 (xx)
    ([("l", 3), ("l", 3), ("o", 4)], []),                                                  # hello 의 ll
    ([("가", 1), ("가", 2)], []),                                                          # 영어·수학용 글자만 본다
])
def test_broken_glyph_runs_are_found(chars, expected):
    """서로 다른 글자 모양이 같은 글자로 이어져 뽑힌 덩이를 찾는다. 원래 글자는 지어내지 않고 알리기만 한다."""
    from app.services.pdf.formulas import _broken_glyphs
    assert _broken_glyphs(_FakePage(chars)) == expected


def test_broken_glyphs_are_reported_on_the_page(tmp_path, monkeypatch):
    """깨진 글자가 있는 쪽은 결과의 쪽 알림(확인 필요)에 그 글자 덩이와 함께 남긴다."""
    import app.services.pdf_extract as pe
    from app.services.pipeline import BROKEN_GLYPH_MESSAGE, run
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(pe, "_broken_glyphs", lambda page, raw=None: ["𝑉𝑉𝑉"])
    doc = pymupdf.open()
    doc.new_page(width=960, height=540).insert_text((100, 200), "x = 3", fontsize=20)
    result = run(_save(doc, tmp_path), "강의")
    notices = result["pages"][0]["notices"]
    assert {"level": "check", "message": BROKEN_GLYPH_MESSAGE, "items": ["𝑉𝑉𝑉"]} in notices


def test_formula_with_broken_glyphs_is_flagged_next_to_it(tmp_path, monkeypatch):
    """깨진 글자가 든 수식은 그 수식 옆의 '확인 필요'(unknown)에도 남긴다. (쪽 알림만으로는 어느 읽기가 틀렸는지 모른다)"""
    import app.services.pdf_extract as pe
    from app.services.pipeline import run
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(pe, "_broken_glyphs", lambda page, raw=None: ["VVV"])
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((100, 200), "VVV(X) = 3", fontsize=20)
    page.insert_text((100, 300), "y = 2", fontsize=20)
    formulas = run(_save(doc, tmp_path), "강의")["pages"][0]["formulas"]
    flagged = {f["source"]: f["unknown"] for f in formulas}
    assert flagged["VVV(X) = 3"] == ["VVV(글꼴 문제로 깨진 글자)"] and flagged["y = 2"] == []


def test_broken_glyph_check_failure_is_reported(tmp_path, monkeypatch):
    """깨진 글자 찾기가 오류로 멈추면 조용히 넘기지 않고 쪽 오류 알림으로 남긴다. 나머지 결과는 그대로 만든다."""
    import app.services.pdf_extract as pe

    def boom(page, raw=None):
        raise RuntimeError("시험용 오류")
    monkeypatch.setattr(pe, "_broken_glyphs", boom)
    doc = pymupdf.open()
    doc.new_page(width=960, height=540).insert_text((100, 200), "x = 3", fontsize=20)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex for f in p.formulas] == ["x = 3"]
    assert any("깨진 글자 알림이 빠졌을 수 있습니다" in e for e in p.errors)


# ---------------------------------------------------------------- 계열 색으로 쓴 값 글자 (2026-11-20)

def _two_series_with_colored_labels(page):
    """꺾은선 둘. 값 글자를 선 색(초록·파랑)으로 쓰고, 왼쪽 아래에서 두 선의 값 글자가 겹친다. 축 눈금은 검정."""
    green, blue = (0.3, 0.65, 0.35), (0.15, 0.4, 0.8)
    page.draw_line((140, 400), (140, 120), color=(0, 0, 0))
    page.draw_line((140, 400), (800, 400), color=(0, 0, 0))
    for color, ys, labels in ((green, (395, 380, 300, 150), ("12", "45", "180", "720")),
                              (blue, (398, 396, 394, 390), ("2", "4", "8", "16"))):
        pts = [pymupdf.Point(160 + i * 200, y) for i, y in enumerate(ys)]
        page.draw_polyline(pts, color=color, width=2.5)
        for p, label in zip(pts, labels):
            page.insert_text((p.x - 6, p.y - 6), label, fontsize=10, color=color)
    for k, tick in enumerate(("0", "600", "1,200")):
        page.insert_text((110, 404 - k * 100), tick, fontsize=10)


def test_colored_value_labels_are_grouped_by_color(tmp_path):
    """계열 색으로 쓴 값 글자는 색마다 한 줄로 모은다. (겹친 '12'와 '2'가 '12 2'처럼 섞여 AI가 읽지 못하던 것)
    검정 축 눈금은 그대로 두고, 같은 숫자를 두 번 넣지 않는다."""
    doc = pymupdf.open()
    _two_series_with_colored_labels(doc.new_page(width=960, height=540))
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    inner = figs[0].inner_text
    assert "초록색 글자: 12 · 45 · 180 · 720" in inner and "파란색 글자: 2 · 4 · 8 · 16" in inner
    joined = " ".join(inner)
    assert "600" in joined and joined.count("45") == 1 and joined.count("720") == 1


def test_one_colored_series_is_not_grouped(tmp_path):
    """색 있는 값 글자가 한 가지 색뿐이면(막대 하나짜리 그래프) 묶지 않고 지금처럼 읽는다."""
    from app.services.pdf.figures import _colored_labels
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    for i, v in enumerate(("48", "35", "22")):
        page.insert_text((200 + i * 100, 300), v, fontsize=11, color=(0.15, 0.4, 0.8))
    page = pymupdf.open(_save(doc, tmp_path))[0]
    assert _colored_labels(page, page.rect) == []


# ---------------------------------------------------------------- 분수 속 첨자 · 높은 글자 상자 · 쪼개진 줄 · 근호 (2026-11-20)
# 보내 준 수학 강의 PDF(PowerPoint 수식)의 Chebyshev 부등식 P(|X − 𝔼[X]| ≥ a) ≤ Var(X)/a² 가 '확인 필요' 조각으로만 나오던 것을 고친다.

def _ch(c, x, cy, size=20.0):
    from app.services.pdf.formula_lines import _Char
    return _Char(pymupdf.Rect(x, cy - 0.45 * size, x + 0.5 * size, cy + 0.45 * size), c, size)


def test_script_join_wraps_small_raised_and_lowered_letters():
    from app.services.pdf.formula_lines import _script_join
    assert _script_join([_ch("a", 100, 300), _ch("2", 110, 295, 14)]) == "a^{2}"
    assert _script_join([_ch("x", 100, 300), _ch("i", 110, 306, 14)]) == "x_{i}"
    assert _script_join([_ch("a", 100, 300), _ch("b", 112, 300)]) == "ab"
    assert _script_join([_ch("a", 100, 300), _ch("b", 112, 340)]) is None          # 두 줄
    assert _script_join([_ch("a", 100, 300), _ch("2", 110, 300, 14)]) is None      # 작은데 본 줄 높이: 첨자인지 모름


def test_fraction_with_squared_denominator_is_rebuilt(tmp_path):
    """분모에 위첨자가 있는 분수('y = 1/a²')도 첨자를 ^{ } 로 붙여 다시 묶는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    size, axis = 24, 300.0
    x = _write(tw, 150, axis + 0.3 * size, "y = ", size)
    page.draw_rect(pymupdf.Rect(x + 2, axis - 0.6, x + 30, axis + 0.6), color=None, fill=(0, 0, 0))
    _write(tw, x + 11, axis - 0.35 * size, "1", size)
    end = _write(tw, x + 6, axis + 0.95 * size, "a", size)
    _write(tw, end, axis + 0.95 * size - 7, "2", 16)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex.replace(" ", "") for f in p.formulas] == [r"y=\frac{1}{a^{2}}"]


def test_too_tall_glyph_box_is_rebuilt_from_baseline():
    """글자 크기의 몇 배나 되는 상자(Cambria Math)는 바닥선에서 글자 크기만큼으로 다시 잡고, 보통 상자는 그대로 둔다."""
    from app.services.pdf.formula_lines import _glyph_rect
    tall = _glyph_rect({"bbox": (100, 168, 112, 279), "origin": (100, 230)}, 20)
    assert (tall.y0, tall.y1) == (215, 234)
    assert tuple(_glyph_rect({"bbox": (100, 214, 112, 236), "origin": (100, 230)}, 20)) == (100, 214, 112, 236)


def test_sentence_words_stop_a_formula_but_function_names_do_not():
    """'For any positive r' 같은 영어 낱말(세 글자 이상)은 식의 경계지만, log·Var 같은 이름과 대문자 낱말(FAIL)은 식이다."""
    from app.services.pdf.formulas import _sentence_word_chars
    chars, x = [], 100.0
    for word in ("any", "r", "log", "FAIL", "dN"):
        for c in word:
            chars.append(_ch(c, x, 300))
            x += 10
        x += 15
    words = _sentence_word_chars(chars)
    assert "".join(c.c for c in chars if id(c) in words) == "any"


def test_split_line_after_drawn_bracket_is_joined():
    """같은 바닥선에서 바로 이어지는 줄은 한 줄로 잇는다. (도형 괄호 뒤의 위첨자에서 줄이 끊기던 것)
    빈칸 조각이 올라간 자리에 있어도 기준으로 삼지 않는다. 떨어진 줄과 바닥선이 다른 줄은 잇지 않는다."""
    from app.services.pdf.formula_lines import _joined_lines

    def line(x0, x1, spans):
        return {"dir": (1, 0), "bbox": (x0, 190, x1, 220),
                "spans": [{"size": sz, "origin": (x0, base), "chars": [{"c": c} for c in text]} for text, sz, base in spans]}
    a = line(163, 351, [("𝑉𝑉𝑉𝑋= 𝔼𝑋−𝔼𝑋", 20, 212.3)])
    b = line(366, 523, [("2", 14.6, 205.0), (" ", 20, 205.0), ("= 𝔼𝑋", 20, 212.3)])
    far = line(700, 800, [("x", 20, 212.3)])
    other = line(530, 600, [("y", 20, 240.0)])
    joined = _joined_lines([a, b, far, other])
    assert len(joined) == 3 and len(joined[0]["spans"]) == 4


def test_small_raised_span_is_superscript_without_the_flag():
    """위첨자 표시(flag)가 없어도 기준 조각보다 작고 바닥선이 올라간 조각은 위첨자다. ('𝔼[X²]'가 'X 2'로 읽히던 것)"""
    from app.services.pdf.formula_lines import _is_superscript
    ref = {"size": 20, "origin": (0, 212.3), "flags": 4}
    assert _is_superscript({"size": 14.6, "origin": (0, 205.0), "flags": 4}, ref, True, False)
    assert not _is_superscript({"size": 20, "origin": (0, 212.3), "flags": 4}, ref, True, False)


def _drawn_radical(page, x0, x1, top, bottom):
    """근호 하나: 체크 모양 + 위쪽 덮개를 직선만으로 그린 채운 윤곽. (AI를위한수학 3쪽 √Var(X) 와 같은 짜임)"""
    h, start = bottom - top, x0 + 12
    pts = [(start + 2, top), (x1, top), (x1, top + 1.3), (start + 2, top + 1.3), (start + 1, top + 1.3),
           (x0 + 7, bottom), (x0 + 6, bottom), (x0 + 2, top + 0.65 * h), (x0, top + 0.68 * h), (x0, top + 0.64 * h),
           (x0 + 3, top + 0.6 * h), (x0 + 6.5, bottom - 2.6), (start, top), (start + 2, top)]
    sh = page.new_shape()
    sh.draw_polyline(pts)
    sh.finish(fill=(0, 0, 0), color=None, closePath=True)
    sh.commit()


def test_drawn_radical_is_restored(tmp_path):
    """도형으로 그린 근호를 알아보고 덮개 아래 글자를 √( ) 로 감싼다. (빠진 채로 두면 'σ = Var'라는 틀린 식이 된다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    x = _write(tw, 100, 200, "s = ", 20)
    end = _write(tw, x + 14, 200, "v + 1", 20)
    _drawn_radical(page, x, end + 2, 180, 205)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert [f.latex.replace(" ", "") for f in p.formulas] == ["s=√(v+1)"]
    from app.services.math_describe import describe
    assert "루트 시작" in describe(p.formulas[0].latex)["reading"]


def test_mismapped_big_sum_glyph_is_read_as_sum():
    """수식 글꼴이 큰 ∑ 에 싱할라 문자 '෍'(U+0DCD)를 적어 둔 것은 ∑ 로 읽는다."""
    from app.services.pdf.formula_lines import MISMAPPED
    assert MISMAPPED["෍"] == "∑"


def test_continued_fraction_line_is_reported_not_read(tmp_path):
    """앞 줄에서 이어지는 분수 식 줄('≤ 1/2 + x')은 따로 수식으로 읽지 않고 '확인 필요' 조각 하나로 알린다.
    (그냥 두면 그 자리의 쪼개진 조각들이 하나씩 수식으로 읽혔다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    size, axis = 24, 300.0
    x = _write(tw, 150, axis + 0.3 * size, "≤ ", size)
    page.draw_rect(pymupdf.Rect(x + 2, axis - 0.6, x + 22, axis + 0.6), color=None, fill=(0, 0, 0))
    _write(tw, x + 6, axis - 0.35 * size, "1", size)
    _write(tw, x + 6, axis + 0.95 * size, "2", size)
    _write(tw, x + 26, axis + 0.3 * size, "+ x", size)
    tw.write_text(page)
    p = extract(_save(doc, tmp_path))[0]
    assert p.formulas == []
    assert [f.replace(" ", "") for f in p.fragments] == [r"≤\frac{1}{2}+x"]


def _drawn_brace_pair(page, left: float, right: float, top: float, bottom: float, w: float = 7.0):
    """중괄호 한 쌍: 곡선 조각이 많은 닫힌 윤곽 둘을 채운 도형 하나. 가운데 높이에 바깥으로 뾰족한 끝이 있다.
    (AI를위한수학 18쪽 C = {x ∈ S | …} 의 중괄호와 같은 짜임)"""
    h, mid = bottom - top, (top + bottom) / 2
    sh = page.new_shape()
    for x0, sign in ((left, 1), (right - w, -1)):
        def X(f):   # 왼쪽 중괄호 기준 가로 자리 f(0=뾰족한 끝 쪽, 1=끝) → 실제 x
            return x0 + f * w if sign == 1 else x0 + w - f * w
        outer = [(1, 0), (0.5, 0.05), (0.45, 0.2), (0.45, 0.4), (0, 0.5), (0.45, 0.6), (0.45, 0.8), (0.5, 0.95), (1, 1)]
        inner = [(1, 0.97), (0.7, 0.94), (0.65, 0.8), (0.65, 0.6), (0.3, 0.5), (0.65, 0.4), (0.65, 0.2), (0.7, 0.06),
                 (1, 0.03), (1, 0)]
        pts = [(X(f), top + g * h) for f, g in outer + inner]
        for a, b in zip(pts, pts[1:]):   # 조절점을 살짝 비켜 진짜 곡선으로 (일직선 곡선은 PyMuPDF가 직선으로 바꾼다)
            c1 = (a[0] + (b[0] - a[0]) / 3 + 0.3, a[1] + (b[1] - a[1]) / 3)
            c2 = (a[0] + 2 * (b[0] - a[0]) / 3 + 0.3, a[1] + 2 * (b[1] - a[1]) / 3)
            sh.draw_bezier(a, c1, c2, b)
    sh.finish(fill=(0, 0, 0), color=None)
    sh.commit()


def test_drawn_braces_are_restored(tmp_path):
    r"""도형으로 그린 중괄호를 알아보고 \{ \} 로 되살린다. ('중괄호 열고 … 중괄호 닫고'로 읽힌다)"""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    tw = pymupdf.TextWriter(page.rect)
    x = _write(tw, 100, 200, "C = ", 20)
    end = _write(tw, x + 10, 200, "a, b", 20)
    _drawn_brace_pair(page, x, end + 10, 182, 206)
    tw.write_text(page)
    page = pymupdf.open(_save(doc, tmp_path))[0]
    assert [p[3] for p in _drawn_parens(page.get_drawings())] == [(r"\{", r"\}")]
    p = extract(_save(doc, tmp_path, "u.pdf"))[0]
    assert [f.latex.replace(" ", "") for f in p.formulas] == [r"C=\{a,b\}"]
    from app.services.math_describe import describe
    assert "중괄호 열고" in describe(p.formulas[0].latex)["reading"]


def test_similar_series_colors_are_not_merged(tmp_path):
    """이름이 같은 비슷한 색(남색·파란색)의 두 계열은 섞지 않고 '파란색 1', '파란색 2'로 가른다."""
    from app.services.pdf.figures import _colored_labels
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    for i, (v, w) in enumerate((("10", "70"), ("20", "80"))):
        page.insert_text((200 + i * 100, 300), v, fontsize=11, color=(0.1, 0.2, 0.6))
        page.insert_text((200 + i * 100, 320), w, fontsize=11, color=(0.2, 0.45, 0.95))
    page = pymupdf.open(_save(doc, tmp_path))[0]
    groups = {}
    for _, text, name in _colored_labels(page, page.rect):
        groups.setdefault(name, []).append(text)
    assert sorted(groups.values()) == [["10", "20"], ["70", "80"]] and all(n.startswith("파란색 ") for n in groups)


def test_stacked_scripts_are_not_joined_wrongly():
    """위아래로 겹쳐 쓴 첨자(E_{t,i}² 가 'E t 2 ,i' 순서로 뽑힌 것)는 묶지 않는다. 이으면 겹아래첨자가 되어 t 가 빠진 채 읽혔다.
    (수치해석 15쪽, 2026-11-23 리뷰) 흔한 x_i² (아래 다음 위)와 본 글자를 사이에 둔 첨자는 그대로 묶는다."""
    from app.services.pdf.formula_lines import _script_join
    e_t2i = [_ch("E", 100, 300), _ch("t", 112, 306, 14), _ch("2", 118, 294, 14), _ch(",", 124, 306, 14), _ch("i", 128, 306, 14)]
    assert _script_join(e_t2i) is None
    assert _script_join([_ch("x", 100, 300), _ch("i", 110, 306, 14), _ch("2", 116, 294, 14)]) == "x_{i}^{2}"
    assert _script_join([_ch("x", 100, 300), _ch("i", 110, 306, 14), _ch("+", 118, 300), _ch("y", 130, 300),
                         _ch("j", 140, 306, 14)]) == "x_{i}+y_{j}"
    # 분수 바로 뒤의 위첨자 하나: 본 줄 글자 크기(big)로 재면 위첨자다 (그 덩이의 가장 큰 글자를 본 글자로 보지 않게)
    assert _script_join([_ch("2", 100, 294, 14)], mid=300, big=20) == "^{2}"


def test_drawn_bars_in_table_header_become_absolute_value(tmp_path):
    """머리글 칸 안에 선 하나씩으로 그린 절댓값 막대를 '|'로 되살리고, 첨자를 본 글자 뒤에 둔다.
    (수치해석 6장의 반복 계산표 머리글 |ε_a| (%) 가 'ε a (%)', |ε_t| (%) 가 'tε (%)' 로 뽑혔다)
    막대가 없는 칸과 몸통 칸은 예전처럼 읽는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _grid_table(page, [["i", "", "x"], ["0", "100.000", "0.5"], ["1", "76.322", "0.6"], ["2", "35.135", "0.7"]])
    # 가운데 칸(300~450, 130~166): | ε_t | (%)
    page.insert_text((320, 154), "ε", fontsize=16, fontname=KOREAN)
    page.insert_text((329, 158), "t", fontsize=10, fontname=KOREAN)
    page.insert_text((345, 154), "(%)", fontsize=14, fontname="Times-Roman")
    for x in (316, 336):
        page.draw_line((x, 138), (x, 160), color=(0, 0, 0), width=0.9)
    rows = extract(_save(doc, tmp_path))[0].tables[0].rows
    assert rows[0] == ["i", "|εt| (%)", "x"]
    assert rows[1] == ["0", "100.000", "0.5"]


def _spaceless_line(page, words, y, size=24, gap=0.37):
    """빈칸 글자 없이 낱말을 자리로만 띄워 쓴 줄 (iPhone으로 저장한 PDF 모양: 낱말 사이 틈이 글자 크기의 35~39%)"""
    font, x = pymupdf.Font(KOREAN), 60
    tw = pymupdf.TextWriter(page.rect)
    for w in words:
        tw.append((x, y), w, font=font, fontsize=size)
        x += font.text_length(w, fontsize=size) + gap * size
    tw.write_text(page)


def test_spaces_are_restored_where_words_are_only_set_apart(tmp_path):
    """빈칸 글자 없이 낱말을 자리로만 띄운 한글 줄은 띄어쓰기를 되살린다. 쪽 제목·쪽 글 모두.
    (DX 3 자료의 '운동부터운동화까지데이터로고객경험을통합하다'). 원래 빈칸이 있는 쪽은 그대로 읽는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _spaceless_line(page, ["운동부터", "운동화까지", "데이터로", "통합하다"], 60, size=28)
    _spaceless_line(page, ["스포츠", "신발,", "의류를", "판매함"], 140)
    page = doc.new_page(width=960, height=540)
    page.insert_text((60, 60), "보통 쪽의 제목", fontsize=28, fontname=KOREAN)
    pages = extract(_save(doc, tmp_path))
    assert pages[0].title == "운동부터 운동화까지 데이터로 통합하다"
    assert "스포츠 신발, 의류를 판매함" in pages[0].text
    assert pages[1].title == "보통 쪽의 제목"


def _bar_cell_table(page, header_cell_text, bars):
    _grid_table(page, [["i", "", "x"], ["0", "100.000", "0.5"], ["1", "76.322", "0.6"]])
    for x, text, size in header_cell_text:
        page.insert_text((x, 154), text, fontsize=size, fontname=KOREAN)
    for x in bars:
        page.draw_line((x, 138), (x, 160), color=(0, 0, 0), width=0.9)


def test_short_rules_without_text_between_are_not_bars(tmp_path):
    """칸 안의 짧은 세로선 두 개 사이에 글자가 없으면 절댓값 막대로 보지 않는다 (구분선 등). 칸은 예전처럼 읽는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    _bar_cell_table(page, [(310, "평균", 12), (400, "최대", 12)], (360, 380))
    rows = extract(_save(doc, tmp_path))[0].tables[0].rows
    assert rows[0][1] == "평균 최대" and "|" not in rows[0][1]
