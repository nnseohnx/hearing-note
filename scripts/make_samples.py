"""예시 강의자료 PDF 만들기: 그림 10장 · 표 5장 · 수식 5장 = 슬라이드 20장.

AI Hub 차트 데이터와 같은 종류(세로 막대, 가로 막대, 꺾은선, 원)의 그래프와
흐름도·구조도, 작은 표·큰 표(6행 이상), 수식(시그마·제곱·적분·극한·미분)을 넣는다.
숫자는 모두 연습용으로 지어낸 값이다. (실제 통계 아님)

실행: python scripts/make_samples.py
만들어지는 것:
  samples/강의예시/과목_번호.pdf 4개 (각 5쪽)
  samples/강의예시/목록표.csv     쪽마다 그림·표·수식이 무엇인지 적은 정답표
  data/testset/pdfs/ 에도 PDF를 복사하고, data/testset/annotations.csv 에 정답 줄을 추가
"""
import csv, math, pathlib, shutil
import pymupdf

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "samples" / "강의예시"
TESTSET = ROOT / "data" / "testset"
W, H = 960, 540                      # 16:9 슬라이드
# 한글 글꼴: 윈도우 맑은 고딕 → 리눅스 문천역 → PyMuPDF 기본 한글 글꼴 순서로 찾음
FONT_FILES = ["C:/Windows/Fonts/malgun.ttf", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
              "/System/Library/Fonts/AppleSDGothicNeo.ttc"]
FONT_FILE = next((f for f in FONT_FILES if pathlib.Path(f).exists()), None)
FONT = pymupdf.Font(fontfile=FONT_FILE) if FONT_FILE else pymupdf.Font("korea")
COLORS = [(0.16, 0.42, 0.75), (0.90, 0.49, 0.13), (0.30, 0.65, 0.35),
          (0.78, 0.25, 0.30), (0.55, 0.40, 0.72), (0.45, 0.45, 0.45)]
BLACK, GRAY = (0, 0, 0), (0.6, 0.6, 0.6)


# ---------------- 글자 ----------------
def text(page, x, y, s, size=14, color=BLACK, align="left"):
    w = FONT.text_length(s, size)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    if FONT_FILE:
        page.insert_text((x, y), s, fontsize=size, fontname="kr", fontfile=FONT_FILE, color=color)
    else:
        page.insert_text((x, y), s, fontsize=size, fontname="korea", color=color)


def fmt(v):
    return f"{v:,}" if isinstance(v, int) else f"{v:g}"


def slide(doc, title, subject):
    page = doc.new_page(width=W, height=H)
    text(page, 40, 60, title, 30)
    page.draw_line((40, 75), (W - 40, 75), color=GRAY, width=1)
    text(page, W - 40, H - 20, subject, 11, GRAY, "right")
    return page


def note(page, lines, y=470):
    for i, s in enumerate(lines):
        text(page, 60, y + i * 24, "• " + s, 16)


def caption(page, s, y):
    text(page, W / 2, y, s, 15, align="center")


# ---------------- 그래프 ----------------
def axes(page, r, vmax, unit, steps=5):
    """왼쪽 세로축과 눈금. r = 그래프 영역"""
    sh = page.new_shape()
    sh.draw_line(r.bl, r.tl); sh.draw_line(r.bl, r.br)
    sh.finish(color=BLACK, width=1, closePath=False); sh.commit()
    for i in range(steps + 1):
        v = vmax * i / steps
        y = r.y1 - r.height * i / steps
        text(page, r.x0 - 6, y + 4, fmt(int(v) if v == int(v) else v), 11, align="right")
        if i:
            page.draw_line((r.x0, y), (r.x1, y), color=(0.88, 0.88, 0.88), width=0.5)
    text(page, r.x0 - 6, r.y0 - 12, unit, 11, align="right")


def vbar(page, r, labels, values, unit, vmax):
    axes(page, r, vmax, unit)
    n = len(values); slot = r.width / n; bw = slot * 0.55
    for i, (lab, v) in enumerate(zip(labels, values)):
        x0 = r.x0 + slot * i + (slot - bw) / 2
        y0 = r.y1 - r.height * v / vmax
        page.draw_rect(pymupdf.Rect(x0, y0, x0 + bw, r.y1), color=None, fill=COLORS[0])
        text(page, x0 + bw / 2, y0 - 5, fmt(v), 12, align="center")
        text(page, x0 + bw / 2, r.y1 + 18, lab, 12, align="center")


def hbar(page, r, labels, values, unit, vmax):
    sh = page.new_shape()
    sh.draw_line(r.tl, r.bl); sh.draw_line(r.bl, r.br)
    sh.finish(color=BLACK, width=1, closePath=False); sh.commit()
    n = len(values); slot = r.height / n; bh = slot * 0.6
    for i, (lab, v) in enumerate(zip(labels, values)):
        y0 = r.y0 + slot * i + (slot - bh) / 2
        x1 = r.x0 + r.width * v / vmax
        page.draw_rect(pymupdf.Rect(r.x0, y0, x1, y0 + bh), color=None, fill=COLORS[1])
        text(page, r.x0 - 8, y0 + bh / 2 + 5, lab, 12, align="right")
        text(page, x1 + 6, y0 + bh / 2 + 5, fmt(v), 12)
    text(page, r.x1, r.y1 + 18, f"(단위: {unit})", 11, align="right")


def line(page, r, xlabels, series, unit, vmax, show_values=True):
    axes(page, r, vmax, unit)
    n = len(xlabels); step = r.width / (n - 1)
    for i, lab in enumerate(xlabels):
        text(page, r.x0 + step * i, r.y1 + 18, lab, 12, align="center")
    lx = r.x1 - 150
    for k, (name, vals) in enumerate(series.items()):
        pts = [(r.x0 + step * i, r.y1 - r.height * v / vmax) for i, v in enumerate(vals)]
        sh = page.new_shape()
        sh.draw_polyline(pts); sh.finish(color=COLORS[k], width=2.5, closePath=False)
        for p in pts:
            sh.draw_circle(p, 3.5)
        sh.finish(color=COLORS[k], fill=COLORS[k]); sh.commit()
        if show_values:
            for p, v in zip(pts, vals):
                text(page, p[0], p[1] - 9, fmt(v), 11, COLORS[k], "center")
        if len(series) > 1:   # 범례
            page.draw_rect(pymupdf.Rect(lx, r.y0 + k * 20, lx + 14, r.y0 + k * 20 + 10),
                           color=None, fill=COLORS[k])
            text(page, lx + 20, r.y0 + k * 20 + 10, name, 12)


def pie(page, c, rad, labels, values):
    total = sum(values); start = -90.0
    for k, (lab, v) in enumerate(zip(labels, values)):
        ang = 360 * v / total
        pts = [c] + [(c[0] + rad * math.cos(math.radians(start + ang * t / 40)),
                      c[1] + rad * math.sin(math.radians(start + ang * t / 40))) for t in range(41)] + [c]
        sh = page.new_shape()
        sh.draw_polyline(pts)
        sh.finish(color=(1, 1, 1), fill=COLORS[k], width=1.5); sh.commit()
        mid = math.radians(start + ang / 2)
        text(page, c[0] + rad * 0.65 * math.cos(mid), c[1] + rad * 0.65 * math.sin(mid) + 5,
             f"{v}%", 14, (1, 1, 1), "center")
        lx, ly = c[0] + rad + 50, c[1] - len(values) * 14 + k * 28
        page.draw_rect(pymupdf.Rect(lx, ly, lx + 16, ly + 16), color=None, fill=COLORS[k])
        text(page, lx + 24, ly + 13, f"{lab} {v}%", 15)
        start += ang


def boxes(page, items, arrows, size=14):
    """흐름도·구조도: items = {이름: (x, y, w, h, 글자, 모양)}, arrows = [(from, to, 글자)]"""
    for key, (x, y, w, h, label, shape) in items.items():
        r = pymupdf.Rect(x, y, x + w, y + h)
        sh = page.new_shape()
        if shape == "diamond":
            sh.draw_polyline([(r.x0 + w / 2, r.y0), (r.x1, r.y0 + h / 2), (r.x0 + w / 2, r.y1),
                              (r.x0, r.y0 + h / 2), (r.x0 + w / 2, r.y0)])
        elif shape == "round":
            sh.draw_rect(r, radius=0.4)
        else:
            sh.draw_rect(r)
        sh.finish(color=COLORS[0], fill=(0.92, 0.95, 1), width=1.5); sh.commit()
        for i, part in enumerate(label.split("\n")):
            n = len(label.split("\n"))
            text(page, r.x0 + w / 2, r.y0 + h / 2 + 5 + (i - (n - 1) / 2) * (size + 4), part, size,
                 align="center")
    for a, b, label in arrows:
        ax, ay, aw, ah = items[a][:4]; bx, by, bw, bh = items[b][:4]
        ca, cb = (ax + aw / 2, ay + ah / 2), (bx + bw / 2, by + bh / 2)
        dx, dy = cb[0] - ca[0], cb[1] - ca[1]
        if abs(dy) >= abs(dx):   # 위아래로 연결
            p0 = (ca[0], ay + ah if dy > 0 else ay); p1 = (cb[0], by if dy > 0 else by + bh)
        else:                    # 옆으로 연결
            p0 = (ax + aw if dx > 0 else ax, ca[1]); p1 = (bx if dx > 0 else bx + bw, cb[1])
        page.draw_line(p0, p1, color=BLACK, width=1.5)
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        tip = [p1, (p1[0] - 10 * math.cos(ang - 0.4), p1[1] - 10 * math.sin(ang - 0.4)),
               (p1[0] - 10 * math.cos(ang + 0.4), p1[1] - 10 * math.sin(ang + 0.4))]
        sh = page.new_shape(); sh.draw_polyline(tip + [p1]); sh.finish(color=BLACK, fill=BLACK); sh.commit()
        if label:
            text(page, (p0[0] + p1[0]) / 2 + 8, (p0[1] + p1[1]) / 2 + 4, label, 12)


# ---------------- 표 ----------------
def table(page, x, y, col_w, rows, row_h=30, size=14):
    tw = sum(col_w)
    for i, row in enumerate(rows):
        top = y + i * row_h
        if i == 0:
            page.draw_rect(pymupdf.Rect(x, top, x + tw, top + row_h), color=None, fill=(0.88, 0.92, 0.98))
        cx = x
        for j, cell in enumerate(row):
            align = "left" if j == 0 else "center"
            tx = cx + 10 if align == "left" else cx + col_w[j] / 2
            text(page, tx, top + row_h / 2 + size / 2 - 1, str(cell), size, align=align)
            cx += col_w[j]
    # 칸 선 (선이 있어야 표로 인식됨)
    sh = page.new_shape()
    for i in range(len(rows) + 1):
        sh.draw_line((x, y + i * row_h), (x + tw, y + i * row_h))
    cx = x
    for wcol in [0] + col_w:
        cx += wcol
        sh.draw_line((cx, y), (cx, y + len(rows) * row_h))
    sh.finish(color=BLACK, width=0.8); sh.commit()
    return y + len(rows) * row_h


# ---------------- 수식 ----------------
def formulas(page, items, y=110):
    """items = [(설명, HTML 수식)]. <sup>, <sub>로 위·아래 첨자를 넣는다."""
    html = "".join(f'<p style="font-size:17px;color:#555;margin:14px 0 2px 0">{d}</p>'
                   f'<p style="font-size:30px;margin:0 0 6px 30px">{f}</p>' for d, f in items)
    page.insert_htmlbox(pymupdf.Rect(60, y, W - 60, H - 30), html)


# =============== 강의 내용 ===============
ANSWERS = []   # 정답표 줄


def ans(file, page, kind, no, summary, key, chart="", memo=""):
    ANSWERS.append([file, page, kind, no, summary, key, chart, "", memo])


def stats():
    f, s = "통계학_01.pdf", "통계학 1주차 · 자료의 정리"
    doc = pymupdf.open()
    p = slide(doc, "학과별 통계학 수강생 수", s)
    vbar(p, pymupdf.Rect(130, 130, 830, 400), ["경영", "경제", "심리", "컴퓨터", "간호"],
         [48, 35, 22, 61, 17], "명", 70)
    caption(p, "그림 1. 2026년 2학기 학과별 통계학 수강생 수", 450)
    ans(f, 1, "그림", 1, "컴퓨터학과 수강생이 61명으로 가장 많고 간호학과가 17명으로 가장 적음",
        "경영 48 / 경제 35 / 심리 22 / 컴퓨터 61 / 간호 17", "세로 막대")

    p = slide(doc, "설문: 통계학을 수강한 이유", s)
    pie(p, (330, 290), 150, ["전공 필수", "취업 준비", "흥미", "기타"], [52, 27, 15, 6])
    caption(p, "그림 2. 수강 이유 응답 비율 (응답자 183명)", 475)
    ans(f, 2, "그림", 2, "전공 필수라서 수강한 학생이 52%로 절반이 넘음",
        "전공 필수 52 / 취업 준비 27 / 흥미 15 / 기타 6", "원")

    p = slide(doc, "분반별 중간고사 결과", s)
    caption(p, "표 1. 분반별 중간고사 평균과 최고점", 140)
    table(p, 180, 155, [160, 150, 150, 150],
                [["분반", "학생 수", "평균", "최고점"], ["1분반", 42, 71.5, 98],
                 ["2분반", 38, 68.2, 95], ["3분반", 45, 74.9, 100]], row_h=40, size=16)
    ans(f, 3, "표", 1, "3분반 평균이 74.9점으로 가장 높고 2분반이 68.2점으로 가장 낮음",
        "1분반 71.5 / 2분반 68.2 / 3분반 74.9", memo="작은 표 (3행 4열)")

    p = slide(doc, "평균: 자료의 중심", s)
    formulas(p, [("표본 평균 (n개 자료의 합을 n으로 나눔)", "x̄ = (1/n) Σ x<sub>i</sub>"),
                 ("모평균", "μ = (1/N) Σ X<sub>i</sub>"),
                 ("예: 자료 2, 4, 9의 평균", "x̄ = (2 + 4 + 9) / 3 = 5")])
    ans(f, 4, "수식", 1, "표본 평균은 자료의 합을 개수로 나눈 값", "x̄ = (1/n) Σ xi", memo="시그마, 아래첨자, 분수")

    p = slide(doc, "분산과 표준편차: 흩어진 정도", s)
    formulas(p, [("분산", "σ<sup>2</sup> = (1/n) Σ (x<sub>i</sub> − μ)<sup>2</sup>"),
                 ("표준편차 (분산의 제곱근)", "σ = √(σ<sup>2</sup>)"),
                 ("표본분산 (n − 1로 나눔)", "s<sup>2</sup> = Σ (x<sub>i</sub> − x̄)<sup>2</sup> / (n − 1)")])
    ans(f, 5, "수식", 2, "분산은 평균과의 차이를 제곱해 평균낸 값, 표준편차는 그 제곱근",
        "σ² = (1/n) Σ (xi − μ)²", memo="제곱, 제곱근, 시그마")
    return f, doc


def ds():
    f, s = "자료구조_01.pdf", "자료구조 3주차 · 알고리즘 분석"
    doc = pymupdf.open()
    p = slide(doc, "입력 크기에 따른 실행 시간", s)
    line(p, pymupdf.Rect(140, 120, 800, 400), ["1천", "2천", "4천", "8천", "1만6천"],
         {"선형 탐색": [2, 4, 8, 16, 32], "이진 탐색": [1, 1, 1, 2, 2], "버블 정렬": [12, 45, 180, 720, 2880]},
         "ms", 3000)
    caption(p, "그림 1. 입력 크기(n)별 실행 시간 비교", 455)
    ans(f, 1, "그림", 1, "버블 정렬은 n이 2배가 될 때 시간이 약 4배로 급격히 늘어남",
        "n=1만6천일 때 선형 32 / 이진 2 / 버블 2880", "꺾은선", "선 3개")

    p = slide(doc, "이진 탐색의 흐름", s)
    boxes(p, {"s": (390, 95, 180, 40, "시작: 정렬된 배열", "round"),
              "m": (390, 165, 180, 40, "가운데 값 고르기", "rect"),
              "q": (380, 235, 200, 80, "찾는 값과\n같은가?", "diamond"),
              "e": (650, 255, 140, 40, "찾음: 끝", "round"),
              "n": (390, 350, 180, 50, "작으면 왼쪽 절반\n크면 오른쪽 절반", "rect")},
          [("s", "m", ""), ("m", "q", ""), ("q", "e", "예"), ("q", "n", "아니요")])
    text(p, 200, 380, "← 다시 가운데 값 고르기", 13)
    caption(p, "그림 2. 이진 탐색 흐름도", 450)
    ans(f, 2, "그림", 2, "가운데 값과 비교해 같으면 끝내고 아니면 절반을 버리고 반복",
        "", "흐름도", "도식")

    p = slide(doc, "자료구조별 연산 시간 복잡도", s)
    caption(p, "표 1. 자료구조별 평균 시간 복잡도", 115)
    table(p, 110, 130, [210, 160, 160, 160],
                [["자료구조", "탐색", "삽입", "삭제"], ["배열", "O(n)", "O(n)", "O(n)"],
                 ["정렬된 배열", "O(log n)", "O(n)", "O(n)"], ["연결 리스트", "O(n)", "O(1)", "O(1)"],
                 ["스택", "O(n)", "O(1)", "O(1)"], ["큐", "O(n)", "O(1)", "O(1)"],
                 ["해시 테이블", "O(1)", "O(1)", "O(1)"], ["이진 탐색 트리", "O(log n)", "O(log n)", "O(log n)"]],
                row_h=36)
    ans(f, 3, "표", 1, "해시 테이블은 탐색·삽입·삭제가 모두 O(1)로 가장 빠름",
        "배열 탐색 O(n) / 해시 O(1) / 이진 탐색 트리 O(log n)", memo="큰 표 (7행 4열)")

    p = slide(doc, "수업에서 사용하는 프로그래밍 언어", s)
    hbar(p, pymupdf.Rect(220, 115, 820, 390), ["파이썬", "C", "자바", "C++", "자바스크립트"],
         [64, 41, 33, 22, 12], "%", 70)
    caption(p, "그림 3. 학생들이 주로 쓰는 언어 (복수 응답)", 450)
    ans(f, 4, "그림", 3, "파이썬을 쓰는 학생이 64%로 가장 많음",
        "파이썬 64 / C 41 / 자바 33 / C++ 22 / 자바스크립트 12", "가로 막대")

    p = slide(doc, "빅오 표기법", s)
    formulas(p, [("버블 정렬의 비교 횟수", "T(n) = n(n − 1) / 2 = O(n<sup>2</sup>)"),
                 ("이진 탐색의 비교 횟수", "T(n) = log<sub>2</sub> n + 1 = O(log n)"),
                 ("크기 순서", "O(1) &lt; O(log n) &lt; O(n) &lt; O(n<sup>2</sup>) &lt; O(2<sup>n</sup>)")])
    ans(f, 5, "수식", 1, "버블 정렬은 n제곱, 이진 탐색은 로그 n에 비례", "n(n − 1)/2, log₂ n",
        memo="n제곱, 아래첨자, 부등호")
    return f, doc


def calc():
    f, s = "미적분학_01.pdf", "미적분학 5주차 · 극한과 미분"
    doc = pymupdf.open()
    p = slide(doc, "극한", s)
    formulas(p, [("x가 0에 가까워질 때", "lim<sub>x→0</sub> (sin x) / x = 1"),
                 ("무한대로 갈 때", "lim<sub>n→∞</sub> (1 + 1/n)<sup>n</sup> = e"),
                 ("함수의 연속", "lim<sub>x→a</sub> f(x) = f(a)")])
    ans(f, 1, "수식", 1, "sin x / x 는 x가 0으로 갈 때 1에 가까워짐", "lim (sin x)/x = 1", memo="극한, 무한대")

    p = slide(doc, "미분과 적분", s)
    formulas(p, [("도함수의 정의", "f′(x) = lim<sub>h→0</sub> {f(x + h) − f(x)} / h"),
                 ("거듭제곱의 미분", "d/dx x<sup>n</sup> = n x<sup>n−1</sup>"),
                 ("정적분", "∫<sub>0</sub><sup>1</sup> x<sup>2</sup> dx = 1/3")])
    ans(f, 2, "수식", 2, "x의 n제곱을 미분하면 n x의 n−1제곱, 0부터 1까지 x제곱의 적분은 1/3",
        "∫₀¹ x² dx = 1/3", memo="미분, 적분, 위첨자")

    p = slide(doc, "y = x² 과 y = 2x 의 그래프", s)
    line(p, pymupdf.Rect(140, 120, 800, 400), ["0", "1", "2", "3", "4", "5"],
         {"y = x²": [0, 1, 4, 9, 16, 25], "y = 2x": [0, 2, 4, 6, 8, 10]}, "y", 25)
    caption(p, "그림 1. x가 0~5일 때 y = x² 과 y = 2x", 455)
    ans(f, 3, "그림", 1, "x = 2에서 두 그래프가 만나고 그 뒤로 x²이 훨씬 빠르게 커짐",
        "x=5일 때 x² 25 / 2x 10", "꺾은선", "함수 그래프")

    p = slide(doc, "자주 쓰는 미분 공식", s)
    caption(p, "표 1. 기본 함수의 도함수", 120)
    table(p, 160, 135, [240, 240, 160],
                [["함수 f(x)", "도함수 f′(x)", "예시"], ["상수 c", "0", "(5)′ = 0"],
                 ["x^n", "n·x^(n-1)", "(x³)′ = 3x²"], ["sin x", "cos x", ""], ["cos x", "-sin x", ""],
                 ["e^x", "e^x", ""], ["ln x", "1 / x", ""]], row_h=38, size=16)
    ans(f, 4, "표", 1, "기본 함수 6개의 도함수 공식", "sin x → cos x / e^x → e^x / ln x → 1/x",
        memo="큰 표 (6행 3열), 빈칸 있음")

    p = slide(doc, "x 값에 따른 함수값과 기울기", s)
    caption(p, "표 2. y = x² 의 함수값과 접선의 기울기", 120)
    table(p, 230, 135, [160, 160, 180],
          [["x", "y = x²", "기울기 2x"], ["0", "0", "0"], ["1", "1", "2"], ["2", "4", "4"], ["3", "9", "6"]],
          row_h=40, size=16)
    ans(f, 5, "표", 2, "x가 커질수록 함수값과 기울기가 모두 커짐", "x=3일 때 y 9 / 기울기 6",
        memo="작은 표 (4행 3열)")
    return f, doc


def econ():
    f, s = "경제학원론_01.pdf", "경제학원론 7주차 · 물가와 고용"
    doc = pymupdf.open()
    p = slide(doc, "소비자물가 상승률 추이", s)
    line(p, pymupdf.Rect(140, 120, 800, 400), ["2020", "2021", "2022", "2023", "2024", "2025"],
         {"물가 상승률": [0.5, 2.5, 5.1, 3.6, 2.3, 2.0]}, "%", 6)
    caption(p, "그림 1. 연도별 소비자물가 상승률 (연습용 가상 수치)", 455)
    ans(f, 1, "그림", 1, "2022년에 5.1%로 가장 높았다가 이후 2.0%까지 낮아짐",
        "2020 0.5 / 2022 5.1 / 2025 2.0", "꺾은선")

    p = slide(doc, "가계 소비 지출 구성", s)
    pie(p, (330, 290), 150, ["식료품", "주거", "교통", "교육", "기타"], [28, 22, 15, 10, 25])
    caption(p, "그림 2. 한 달 소비 지출 비율 (연습용 가상 수치)", 475)
    ans(f, 2, "그림", 2, "식료품이 28%로 가장 크고 교육이 10%로 가장 작음",
        "식료품 28 / 주거 22 / 교통 15 / 교육 10 / 기타 25", "원")

    p = slide(doc, "지역별 고용 지표", s)
    caption(p, "표 1. 2025년 지역별 고용 지표 (연습용 가상 수치)", 115)
    table(p, 150, 130, [170, 160, 160, 160],
                [["지역", "실업률(%)", "고용률(%)", "취업자(만 명)"], ["서울", 4.1, 61.2, 512],
                 ["부산", 3.8, 57.4, 168], ["대구", 3.5, 58.9, 121], ["인천", 4.4, 62.7, 160],
                 ["광주", 3.2, 59.8, 74], ["대전", 3.0, 60.5, 77]], row_h=38)
    ans(f, 3, "표", 1, "인천 실업률이 4.4%로 가장 높고 대전이 3.0%로 가장 낮음",
        "서울 4.1 / 부산 3.8 / 대구 3.5 / 인천 4.4 / 광주 3.2 / 대전 3.0", memo="큰 표 (6행 4열)")

    p = slide(doc, "주요 수출 품목", s)
    hbar(p, pymupdf.Rect(220, 115, 820, 390), ["반도체", "자동차", "석유제품", "선박", "철강"],
         [1280, 710, 520, 310, 290], "억 달러", 1400)
    caption(p, "그림 3. 품목별 수출액 (연습용 가상 수치)", 450)
    ans(f, 4, "그림", 3, "반도체 수출이 1,280억 달러로 두 번째인 자동차의 약 1.8배",
        "반도체 1280 / 자동차 710 / 석유제품 520 / 선박 310 / 철강 290", "가로 막대")

    p = slide(doc, "경제 순환", s)
    boxes(p, {"h": (110, 200, 180, 70, "가계", "round"),
              "f": (670, 200, 180, 70, "기업", "round"),
              "g": (390, 370, 180, 60, "정부", "rect"),
              "m": (390, 110, 180, 60, "시장", "rect")},
          [("h", "m", "노동"), ("m", "f", "노동"), ("f", "h", "임금·상품"), ("h", "g", "세금"), ("g", "f", "")])
    caption(p, "그림 4. 가계·기업·정부의 경제 순환", 470)
    ans(f, 5, "그림", 4, "가계는 노동을 제공하고 임금을 받으며 정부에 세금을 냄", "", "구조도", "도식")
    return f, doc


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (TESTSET / "pdfs").mkdir(parents=True, exist_ok=True)
    names = []
    for make in (stats, ds, calc, econ):
        name, doc = make()
        doc.set_metadata({"title": name[:-4], "author": "들리는 강의노트 예시"})
        doc.subset_fonts()   # 쓴 글자만 남겨서 파일 크기 줄이기
        doc.save(OUT / name, garbage=3, deflate=True)
        shutil.copy(OUT / name, TESTSET / "pdfs" / name)
        names.append(name)
        print("만듦:", OUT / name)

    head = ["파일명", "쪽", "종류", "번호", "정답_한줄요약", "정답_핵심값", "그래프종류", "담당", "메모"]
    with open(OUT / "목록표.csv", "w", encoding="utf-8-sig", newline="") as fp:
        csv.writer(fp).writerows([head] + ANSWERS)

    # 정답표(annotations.csv)에 추가. 같은 파일 줄은 지우고 새로 씀.
    anno = TESTSET / "annotations.csv"
    old = []
    if anno.exists():
        with open(anno, encoding="utf-8-sig") as fp:
            rows = list(csv.reader(fp))
        head, old = rows[0], [r for r in rows[1:] if r and r[0] not in names]
    with open(anno, "w", encoding="utf-8-sig", newline="") as fp:
        csv.writer(fp).writerows([head] + old + ANSWERS)

    count = {k: sum(1 for a in ANSWERS if a[2] == k) for k in ("그림", "표", "수식")}
    print(f"슬라이드 {len(ANSWERS)}장 (그림 {count['그림']} · 표 {count['표']} · 수식 {count['수식']})")


if __name__ == "__main__":
    main()
