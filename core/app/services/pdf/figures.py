"""그림 찾기: 도형 묶기, 반복 배경·글상자 거르기, 범례·축 눈금 합치기, 그림 속 글자 읽기, 영역을 PNG로 자르기.

전체 흐름과 판단 규칙은 pdf_extract.py 맨 위 설명에 있다.
"""
from collections import defaultdict
import re
import struct
from typing import NamedTuple
import pymupdf
from ..verify import ARROWS
from .common import NEAR
from .geometry import _clusters, _color, _gap, _inside


REPEAT_MIN_PAGES = 3   # 같은 이미지가 이만큼 이상, 그리고
REPEAT_RATIO = 0.5     #   전체 쪽의 이 비율 이상에 나오고, 쪽 가장자리에 있거나 쪽 대부분을 덮으면 배경·로고로 봄
EDGE_BAND = 0.2        # 쪽 가장자리 띠의 너비 (쪽 크기의 비율). 머리 띠·꼬리 띠·구석 로고 자리
BACKGROUND_AREA = 0.6  # 쪽 넓이의 이 비율 이상을 덮으면 배경
TEXT_BOX_TEXT = 0.2    # 영역에서 글자가 이 비율 이상을 차지하고
TEXT_BOX_GRAPHIC = 0.02  #   테두리·글자 말고 다른 도형이 이 비율 미만이면 글상자로 봄
LEGEND_SWATCH = 24     # 범례 색 칸으로 볼 작은 도형의 최대 가로·세로 (pt)
LEGEND_LINE = 40       # 꺾은선그래프 범례로 볼 짧은 가로선의 최대 길이 (pt)
LEGEND_GAP = 80        # 그래프와 범례 사이에 둘 수 있는 거리 (pt)
LEGEND_ITEM_GAP = 60   # 한 범례 안에서 칸(색 칸 + 글자) 사이에 둘 수 있는 틈 (pt)
LEGEND_MAX_SWATCHES = 200   # 작은 색 도형(또는 짧은 선)이 이보다 많으면(점 그림·외곽선 글자) 그 종류로는 범례를 찾지 않는다 (오래 걸리지 않게)

CAPTION_RE = re.compile(r"^\s*(그림|표|Figure|Fig\.|Table|차트|그래프)\s*\d+", re.I)


def _caption_near(page, rect) -> str:
    """그림/표 바로 위나 아래에 있는 '그림 3. ...' 같은 캡션을 찾는다."""
    best, best_d = "", 1e9
    for b in page.get_text("blocks"):
        x0, y0, x1, y1, txt = b[:5]
        txt = " ".join(txt.split())
        if not CAPTION_RE.match(txt):
            continue
        d = min(abs(y0 - rect.y1), abs(rect.y0 - y1))
        if d < 60 and d < best_d:
            best, best_d = txt, d
    return best


EDGE_LABEL_MAX = 15   # 그림 테두리에 걸친 글자를 '축 눈금·단위'로 볼 최대 길이 (띄어쓰기 빼고). 문장은 넣지 않는다
EDGE_LABEL_GAP = 14   # 테두리에 닿지 않아도 이만큼 안에 나란히 놓인 짧은 글자는 그래프의 것으로 본다 (pt)
                      # 가로 막대그래프 왼쪽의 항목 이름('파이썬'), 아래의 '(단위: %)'. 자료구조_01 4쪽은 8pt 떨어져 있었다
EDGE_LABEL_WORDS = 3  # 떨어진 글자는 낱말이 이만큼 이하인 이름표만 넣는다 ('(단위: 억 달러)'). 그래프 바로 아래 본문 문장은 넣지 않는다
ARROW_NOTE_GAP = 60   # 화살표로 시작·끝나는 짧은 글('← 다시 가운데 값 고르기')은 이만큼(pt) 떨어져 있어도 그림의 것으로 본다
ARROW_NOTE_MAX = 30   # 그런 글의 최대 길이 (띄어쓰기 빼고)
ARROW_MARKS = ARROWS   # verify.ARROWS 와 같은 목록 (한 곳에서만 정한다)


def _with_edge_labels(rect, others, lines) -> pymupdf.Rect:
    """도형으로 그린 그래프는 그래프 선과 막대만으로 영역을 잡아서, 축 눈금 글자('600', '1천')가 테두리에 걸쳐 잘린다.
    테두리(여백 6pt 포함)에 걸쳐 있는 짧은 글자 줄은 그래프의 것으로 보고 영역을 넓힌다.
    (잘린 채로 두면 AI가 받는 그림에서 눈금이 잘리고, '그림 속 글자'도 '0', '천'처럼 조각난다)
    테두리에 닿지 않아도 EDGE_LABEL_GAP 안에서 그래프 옆에 나란히 놓인 짧은 이름표(낱말 EDGE_LABEL_WORDS 개 이하)도 넣는다.
    화살표로 시작하거나 끝나는 짧은 글(ARROW_NOTE_MAX 자 이하)은 ARROW_NOTE_GAP 안에 나란히 있으면 넣는다 (흐름도의 되돌아가기 글).
    '나란히'는 왼쪽·오른쪽 글자면 세로 가운데가, 위·아래 글자면 가로 가운데가 그래프 범위 안에 있다는 뜻이다.
    (가로 막대그래프의 항목 이름이 빠지면 AI가 막대 이름을 추측해야 한다)

    넣지 않는 것 (본문이나 옆 그림의 글이 섞이지 않게)
      - 그보다 멀리 떨어진 글자, 그래프 옆으로 비껴 놓인 글자, 긴 문장
      - 다른 그림·표(여백 포함)에 걸친 글자, 이 그래프보다 다른 그림·표에 더 가까운 글자 (나란한 그래프 사이의 축 이름)
    넓힌 영역이 다른 그림·표와 겹치게 되면 넓히지 않는다.
    others: 이 쪽의 다른 그림·표 영역. lines: 이 쪽의 글자 줄 (_text_lines(page))"""
    pad = rect + (-6, -6, 6, 6)
    out = pymupdf.Rect(rect)
    for r, text in lines:
        if pad.contains(r):
            continue
        touching = pad.intersects(r) and not (r & pad).is_empty
        # '나란히': 글자의 가운데가 그래프 범위 안. (맨 끝 눈금 '2025'는 축 끝을 가운데로 찍혀 절반이 범위 밖으로 나가므로,
        # 글자 전체가 범위 안이어야 한다고 하면 그 눈금만 빠져 잘린 그림에서 '202'로 보였다)
        mid_x, mid_y = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
        beside = (len(text.split()) <= EDGE_LABEL_WORDS
                  and ((rect.y0 <= mid_y <= rect.y1 and 0 < max(rect.x0 - r.x1, r.x0 - rect.x1) <= EDGE_LABEL_GAP)
                       or (rect.x0 <= mid_x <= rect.x1 and 0 < max(rect.y0 - r.y1, r.y0 - rect.y1) <= EDGE_LABEL_GAP)))
        # 흐름도 옆에 따로 적은 화살표 글('← 다시 가운데 값 고르기'): 선 없이 글만으로 되돌아가기를 나타낸다.
        # 빠지면 '반복'이 설명에서 사라진다 (NVDA 테스트 2026-11-26 문제 3, 자료구조_01 2쪽은 34pt 떨어져 있었다)
        note = text.strip()
        arrow = ((note[:1] in ARROW_MARKS or note[-1:] in ARROW_MARKS)
                 and len(re.sub(r"\s", "", text)) <= ARROW_NOTE_MAX
                 and ((rect.y0 <= mid_y <= rect.y1 and 0 < max(rect.x0 - r.x1, r.x0 - rect.x1) <= ARROW_NOTE_GAP)
                      or (rect.x0 <= mid_x <= rect.x1 and 0 < max(rect.y0 - r.y1, r.y0 - rect.y1) <= ARROW_NOTE_GAP)))
        if not (touching or beside or arrow):
            continue
        if len(re.sub(r"\s", "", text)) > EDGE_LABEL_MAX and not arrow:
            continue
        if any((o + (-6, -6, 6, 6)).intersects(r) or _gap(r, o) < _gap(r, rect) for o in others):
            continue
        out |= r
    if any(out.intersects(o) and not rect.intersects(o) for o in others):
        return pymupdf.Rect(rect)
    return out


def _text_lines(page, rect=None) -> list[tuple[pymupdf.Rect, str]]:
    """rect 안(없으면 쪽 전체)의 글자 줄과 그 자리. 한 줄 안의 조각(span)은 붙여서 읽는다.
    (낱말 단위로 읽으면 '1천'처럼 숫자와 한글의 글꼴이 다른 낱말이 '1'과 '천'으로 갈려 서로 다른 줄로 흩어진다)"""
    out = []
    for b in page.get_text("dict", clip=rect)["blocks"]:
        for line in b.get("lines", []):
            text, last = "", None
            for s in line["spans"]:
                t = s["text"]
                if not t.strip():
                    if text:
                        text += " "
                    continue
                # 띄어쓰기 글자 없이 자리만 띄워 둔 조각 사이에는 띄어쓰기를 넣는다
                if last is not None and text and not text.endswith(" ") and s["bbox"][0] - last > 0.15 * s["size"]:
                    text += " "
                text += t
                last = s["bbox"][2]
            text = " ".join(text.split())
            if text:
                out.append((pymupdf.Rect(line["bbox"]), text))
    return out


SHAPE_BOX_LINES = 3   # 도형 하나 안에 이만큼까지의 줄만 '한 상자의 글'로 묶는다 (더 많으면 표·코드 상자·그래프 틀)


def _shape_boxes(lines, shapes) -> list[tuple[pymupdf.Rect, str]]:
    """흐름도 상자처럼 도형 하나 안에 2~3줄만 들어 있으면 그 줄들을 한 덩이로 묶는다 → [(덩이 자리, 글)].
    예: 마름모 안의 '찾는 값과' + '같은가?' → '찾는 값과 같은가?'
    (옆 상자의 '찾음: 끝'처럼 높이만 비슷한 글자가 두 줄 사이에 끼어들지 않게)
    줄이 많은 도형(표, 코드 상자, 그래프 틀) 안의 줄과 도형 밖의 줄은 묶지 않는다."""
    used, out = set(), []
    for s in sorted(shapes, key=lambda r: r.get_area()):
        members = [i for i, (r, _) in enumerate(lines)
                   if i not in used and (r & s).get_area() >= 0.8 * r.get_area()]
        if not 2 <= len(members) <= SHAPE_BOX_LINES:
            continue
        # 위아래로 놓인 줄이어야 상자의 여러 줄이다. 한 줄 높이에 나란히 놓인 조각('0'과 '7')은 묶지 않는다
        members.sort(key=lambda i: (round(lines[i][0].y1 / 4), lines[i][0].x0))
        if len({round(lines[i][0].y1 / 4) for i in members}) < 2:
            continue
        box = pymupdf.Rect(lines[members[0]][0])
        for i in members[1:]:
            box |= lines[i][0]
        out.append((box, " ".join(lines[i][1] for i in members)))
        used.update(members)
    return out


COLOR_NAMES = ((15, "빨간색"), (45, "주황색"), (70, "노란색"), (170, "초록색"), (200, "하늘색"), (260, "파란색"),
               (300, "보라색"), (345, "분홍색"), (360, "빨간색"))   # 색상환 각도(도) 상한 → 이름
COLOR_LABELS_MIN = 2   # 색마다 숫자 글자가 이만큼 이상이고, 그런 색이 둘 이상이어야 색별로 묶는다 (계열이 여럿인 그래프)


def _color_name(srgb: int) -> str | None:
    """글자 색(sRGB 정수) → '초록색' 같은 이름. 검정·회색·흰색처럼 색이 옅으면 None."""
    import colorsys
    r, g, b = ((srgb >> 16) & 255) / 255, ((srgb >> 8) & 255) / 255, (srgb & 255) / 255
    h, sat, val = colorsys.rgb_to_hsv(r, g, b)
    if sat < 0.35 or val < 0.25:
        return None
    return next(name for limit, name in COLOR_NAMES if h * 360 < limit)


def _colored_labels(page, rect) -> list[tuple[pymupdf.Rect, str, str]]:
    """그래프 안에서 계열 색으로 쓴 숫자 글자 → [(자리, 글자, 색 이름)].
    꺾은선이 여럿이면 선마다 값 글자의 색이 다르고, 아래쪽에서 값 글자끼리 겹쳐 그림만 보고는 읽기 어렵다.
    (자료구조_01 1쪽: 초록 '12'와 파랑 '2', 주황 '1'이 겹침) 색이 둘 이상이고 색마다 둘 이상일 때만 돌려준다."""
    found = []   # (자리, 글자, 정확한 색값)
    for b in page.get_text("dict", clip=rect)["blocks"]:
        for line in b.get("lines", []):
            for sp in line["spans"]:
                text = sp["text"].strip()
                color = sp.get("color", 0)
                if any(c.isdigit() for c in text) and _color_name(color):
                    found.append((pymupdf.Rect(sp["bbox"]), text, color))
    counts: dict[int, int] = {}
    for _, _, color in found:
        counts[color] = counts.get(color, 0) + 1
    keep = [color for color, n in counts.items() if n >= COLOR_LABELS_MIN]
    if len(keep) < 2:
        return []
    # 정확한 색값으로 묶는다 (남색과 파란색은 이름이 같아도 다른 계열). 이름이 겹치면 '파란색 1', '파란색 2'로 가른다
    names: dict[int, str] = {}
    for color in keep:
        base = _color_name(color)
        same = [c for c in keep if _color_name(c) == base]
        names[color] = base if len(same) == 1 else f"{base} {same.index(color) + 1}"
    return [(r, t, names[color]) for r, t, color in found if color in names]


def _inner_text(page, rect, shapes=()) -> list[str]:
    """그림 영역 안의 글자. 낱말을 같은 줄(아래쪽 높이가 비슷한 것)끼리 묶어 위에서 아래로, 줄 안에서는 왼쪽부터 잇는다.
    - 흐름도 상자처럼 도형 하나 안의 2~3줄은 한 덩이로 읽는다 (_shape_boxes). shapes: 이 쪽의 도형 영역
    - 줄 안에서 멀리 떨어진 것(줄 높이의 세 배 넘게: 축 눈금, 흐름도의 옆 상자, 표의 칸)은 ' · '로, 가까운 것은 띄어쓰기로 잇는다
    - 계열 색으로 쓴 숫자(_colored_labels)는 줄에서 빼고 맨 뒤에 색마다 한 줄로 모은다 ('초록색 글자: 12 · 45 · 180').
      같은 숫자를 두 번 넣지 않는다. (숫자 넘침 검사 verify.overused_numbers 가 원본의 숫자 수를 세기 때문)"""
    words = page.get_text("words", clip=rect)
    if not words:
        return []
    height = sorted(w[3] - w[1] for w in words)[len(words) // 2]   # 보통 낱말 높이
    colored = _colored_labels(page, rect)
    if colored:
        words = [w for w in words if not any(r.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2))
                                             for r, _, _ in colored)]
    inside = [s for s in shapes if s.width >= 8 and s.height >= 8 and s.intersects(rect)]
    boxes = _shape_boxes(_text_lines(page, rect), inside) if inside else []
    items = []   # (같은 줄 열쇠, 왼쪽, 오른쪽, 글)
    loose = [w for w in words
             if not any(b.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2)) for b, _ in boxes)]
    for w in loose:
        items.append((round(w[3] / 4), w[0], w[2], w[4]))
    for b, text in boxes:
        # 덩이는 옆에 같은 높이로 놓인 글과 같은 줄로 읽는다 (흐름도에서 상자 옆의 '예', '찾음: 끝').
        # 옆 글의 세로 가운데가 덩이 높이 안에 있으면 그 글의 줄에 넣고, 없으면 덩이 가운데 높이의 줄로 둔다
        beside = [round(w[3] / 4) for w in loose if b.y0 <= (w[1] + w[3]) / 2 <= b.y1 and (w[2] <= b.x0 or w[0] >= b.x1)]
        key = max(set(beside), key=beside.count) if beside else round(((b.y0 + b.y1) / 2 + height / 2) / 4)
        items.append((key, b.x0, b.x1, text))
    rows: dict[int, list] = {}
    for key, x0, x1, text in items:
        rows.setdefault(key, []).append((x0, x1, text))
    out = []
    for key in sorted(rows):
        row = sorted(rows[key])
        text = row[0][2]
        for (_, a1, _), (b0, _, t) in zip(row, row[1:]):
            text += (" · " if b0 - a1 > 3 * height else " ") + t
        out.append(text)
    for name in dict.fromkeys(n for _, _, n in sorted(colored, key=lambda c: (c[0].y0, c[0].x0))):
        out.append(f"{name} 글자: " + " · ".join(t for r, t, n in sorted(colored, key=lambda c: c[0].x0) if n == name))
    return out


def _render(page, rect) -> bytes:
    return page.get_pixmap(clip=rect, dpi=150).tobytes("png")


def _float32(v: float) -> bool:
    return struct.unpack("f", struct.pack("f", v))[0] == v


def _cluster_drawings(page, drawings) -> list[pymupdf.Rect]:
    """page.cluster_drawings(drawings=drawings)와 결과(묶음 영역과 순서)가 같고 더 빠른 것. 규칙은 _clusters().
    쪽 안에 다 들어가는 도형만 묶고, 묶음을 아래·왼쪽 순으로 늘어놓은 뒤, 가로·세로가 NEAR 보다 큰 것만 돌려준다.
    PyMuPDF는 영역을 32비트 실수로 넓히므로, 좌표가 32비트 실수로 정확하지 않거나 뒤집힌 도형이 있으면
    결과가 조금이라도 달라지지 않게 PyMuPDF 것을 그대로 쓴다. (샘플 PDF에는 그런 도형이 없다)"""
    area = page.rect
    rects = [d["rect"] for d in drawings
             if d["rect"].x0 >= area.x0 and d["rect"].x1 <= area.x1 and d["rect"].y0 >= area.y0 and d["rect"].y1 <= area.y1]
    if any(r.x1 < r.x0 or r.y1 < r.y0 or not all(_float32(v) for v in r) for r in rects):
        return page.cluster_drawings(drawings=drawings)
    found = [pymupdf.Rect(b) for b, _ in _clusters([tuple(r) for r in rects], area)]
    found = sorted(set(found), key=lambda r: (r.y1, r.x0))   # PyMuPDF와 같은 정리 (같은 영역은 하나로)
    return [r for r in found if r.width > NEAR and r.height > NEAR]


def _repeated_images(infos_per_page: list[list[dict]]) -> set:
    """문서의 많은 쪽에 똑같이 나오는 이미지(배경·로고·머리 띠)의 지문(digest) 모음."""
    pages_of = defaultdict(set)
    for pno, infos in enumerate(infos_per_page):
        for info in infos:
            pages_of[info["digest"]].add(pno)
    need = max(REPEAT_MIN_PAGES, REPEAT_RATIO * len(infos_per_page))
    return {d for d, pages in pages_of.items() if len(pages) >= need}


def _decoration_spot(rect, page_rect) -> bool:
    """배경·로고가 놓이는 자리인지: 쪽 가장자리 띠 안에 있거나, 쪽 대부분을 덮는다.
    (같은 그래프를 쪽 가운데에 여러 번 보여 주는 단계별 슬라이드는 여기 걸리지 않게)"""
    w, h = page_rect.width, page_rect.height
    in_band = (rect.y1 <= page_rect.y0 + EDGE_BAND * h or rect.y0 >= page_rect.y1 - EDGE_BAND * h
               or rect.x1 <= page_rect.x0 + EDGE_BAND * w or rect.x0 >= page_rect.x1 - EDGE_BAND * w)
    return in_band or (rect & page_rect).get_area() >= BACKGROUND_AREA * page_rect.get_area()


def _is_text_box(page, rect, drawings) -> bool:
    """글상자인지: 글자가 영역의 큰 몫을 차지하고, 도형은 테두리·바탕이나 글자 모양 그대로의 선뿐이다.

    (파워포인트의 인용 상자, 글자에 효과를 줘서 글자 모양이 선으로도 그려진 것 등)
    글은 쪽 본문으로 이미 읽히므로 그림으로 또 보내지 않는다.
    """
    area = rect.get_area()
    words = [pymupdf.Rect(w[:4]) for w in page.get_text("words", clip=rect)]
    if area <= 0 or sum(w.get_area() for w in words) < TEXT_BOX_TEXT * area:
        return False
    graphic = 0.0
    for d in _inside(drawings, rect):
        r = pymupdf.Rect(d["rect"])
        if r.get_area() >= 0.8 * area:                                  # 테두리·바탕
            continue
        if sum((r & w).get_area() for w in words) >= 0.5 * r.get_area():  # 글자 위에 겹친 선
            continue
        graphic += r.get_area()
    return graphic < TEXT_BOX_GRAPHIC * area


class _LegendItem(NamedTuple):
    swatch: pymupdf.Rect   # 색 칸 (꺾은선 범례는 짧은 선)
    area: pymupdf.Rect     # 색 칸 + 그 옆 글자
    color: tuple


def _under_words(r, words) -> bool:
    """가로선 r 이 글자 밑줄·취소선인지: 선 높이가 낱말 안이나 바로 아래(3pt)이고, 그 낱말들이 선 길이의 절반 넘게 덮는다."""
    cy = (r.y0 + r.y1) / 2
    covered = sum(max(0.0, min(r.x1, w[2]) - max(r.x0, w[0])) for w in words if w[1] <= cy <= w[3] + 3)
    return covered > 0.5 * r.width


def _swatches(drawings, words, skip) -> list[tuple[pymupdf.Rect, tuple]]:
    """범례 색 칸 후보 → [(영역, 색)]
      - 막대·원그래프 범례: 칠한 작은 도형 (LEGEND_SWATCH 이하)
      - 꺾은선그래프 범례: 선만 그은 짧은 가로선 (LEGEND_LINE 이하). 선 색을 칸 색으로 본다.
        본문 글자의 밑줄·취소선은 빼고(색 밑줄 친 낱말이 범례가 되어 본문이 그림에 들어오지 않게),
        선 위에 찍은 점(같은 색이든 속이 흰 점이든)은 선에 붙여 한 칸으로 본다.
    그래프·표·이미지(skip) 안의 작은 도형(막대 조각, 점)은 보지 않는다.
    칠한 도형이나 선이 LEGEND_MAX_SWATCHES 개보다 많으면(점 그림·외곽선 글자) 그 종류는 범례로 보지 않는다. (오래 걸리지 않게)"""
    fills, lines = [], []
    for d in drawings:
        r = pymupdf.Rect(d["rect"])
        if d.get("fill") is not None and 3 <= r.width <= LEGEND_SWATCH and 3 <= r.height <= LEGEND_SWATCH:
            if not any(r.intersects(s) for s in skip):
                fills.append((r, _color(d["fill"])))
        elif (d.get("fill") is None and d.get("color") and d["items"] and all(it[0] == "l" for it in d["items"])
              and 8 <= r.width <= LEGEND_LINE and r.height <= 4):
            cy, half = (r.y0 + r.y1) / 2, max((d.get("width") or 1) / 2, 1)   # 가로선은 높이가 0이라 선 두께만큼 준다
            r = pymupdf.Rect(r.x0, cy - half, r.x1, cy + half)
            if not any(r.intersects(s) for s in skip):
                lines.append((r, _color(d["color"])))
    if len(fills) > LEGEND_MAX_SWATCHES:
        fills = []
    if len(lines) > LEGEND_MAX_SWATCHES:
        lines = []
    lines = [(r, c) for r, c in lines if not _under_words(r, words)]
    used, out = set(), []
    for r, color in lines:
        for i, (f, _) in enumerate(fills):   # 선 위의 점: 선과 겹치고 선 길이 안에 든다
            if i not in used and f.intersects(r) and r.x0 - 2 <= f.x0 and f.x1 <= r.x1 + 2:
                r = r | f
                used.add(i)
        out.append((r, color))
    return [f for i, f in enumerate(fills) if i not in used] + out


def _label(r, words, row, side: int) -> tuple[pymupdf.Rect, float] | None:
    """색 칸 r 의 한쪽(side 1=오른쪽, -1=왼쪽)에 붙은 같은 높이의 글자. → (색 칸 + 글자 영역, 첫 글자까지의 틈)
    띄어 쓴 낱말을 이어 붙이되, 같은 줄(row)의 다른 색 칸을 넘지 않는다. (가로로 늘어놓은 범례)"""
    cy = (r.y0 + r.y1) / 2
    tol = max(r.height / 2, 4) + 3
    if side > 0:
        stop = min((b.x0 for b in row if b.x0 > r.x1), default=float("inf"))
        line = sorted((w for w in words if abs((w[1] + w[3]) / 2 - cy) <= tol and r.x1 - 1 <= w[0] < stop),
                      key=lambda w: w[0])
    else:
        stop = max((b.x1 for b in row if b.x1 < r.x0), default=float("-inf"))
        line = sorted((w for w in words if abs((w[1] + w[3]) / 2 - cy) <= tol and stop < w[2] <= r.x0 + 1),
                      key=lambda w: -w[2])
    area, edge, first = pymupdf.Rect(r), (r.x1 if side > 0 else r.x0), None
    for w in line:
        gap = w[0] - edge if side > 0 else edge - w[2]
        if gap > max(r.height, w[3] - w[1]):
            break
        first = gap if first is None else first
        area |= pymupdf.Rect(w[:4])
        edge = w[2] if side > 0 else w[0]
    return None if first is None else (area, first)


def _legend_items(drawings, words, skip) -> list[_LegendItem]:
    """범례 칸 후보: 작은 색 칸(또는 짧은 선) 바로 옆에 같은 높이의 글자가 붙어 있는 것.
    글자는 오른쪽('■ 전공')이 보통이지만 왼쪽('전공 ■')일 수도 있다. 양쪽에 다 있으면 더 붙어 있는 쪽을 쓴다.
    ('전공 ■ 취업 ■' 에서 첫 칸이 다음 항목 글자 '취업'을 가져가지 않게: 자기 글자가 더 가깝다)"""
    boxes = _swatches(drawings, words, skip)
    out = []
    for r, color in boxes:
        cy = (r.y0 + r.y1) / 2
        row = [b for b, _ in boxes if b is not r and abs((b.y0 + b.y1) / 2 - cy) <= max(r.height / 2, 4)]
        sides = [s for s in (_label(r, words, row, 1), _label(r, words, row, -1)) if s]
        if sides:
            out.append(_LegendItem(r, min(sides, key=lambda s: s[1])[0], color))
    return out


def _legend_groups(items: list[_LegendItem]) -> list[list[_LegendItem]]:
    """한 범례에 드는 칸끼리 묶는다: 색 칸이 세로로 한 줄(왼쪽 끝이 같음)이거나 가로로 한 줄(높이가 같음)이고 가깝다."""
    def same_legend(a, b):
        size = max(a.swatch.height, b.swatch.height)
        # 세로 범례는 칸 사이가 글자 높이만큼 벌어지기도 한다 (색 칸이 글자보다 작은 성긴 범례)
        line = max(size, a.area.height, b.area.height)
        column = abs(a.swatch.x0 - b.swatch.x0) <= 2 and _gap(a.area, b.area) <= 1.5 * line
        row = (abs((a.swatch.y0 + a.swatch.y1) / 2 - (b.swatch.y0 + b.swatch.y1) / 2) <= 2
               and _gap(a.area, b.area) <= LEGEND_ITEM_GAP)
        return column or row
    groups, left = [], list(range(len(items)))
    while left:
        todo, group = [left.pop()], []
        while todo:
            i = todo.pop()
            group.append(items[i])
            near = [j for j in left if same_legend(items[i], items[j])]
            left = [j for j in left if j not in near]
            todo += near
        groups.append(group)
    return groups


def _chart_colors(drawings, rect) -> set:
    return {c for d in _inside(drawings, rect) for c in (_color(d.get("fill")), _color(d.get("color"))) if c}


def _with_legends(page, charts: list[pymupdf.Rect], others: list[pymupdf.Rect], drawings) -> list[pymupdf.Rect]:
    """도형 그래프(charts) 옆의 범례(작은 색 칸 + 글자)를 그래프 영역에 합친다. → 넓힌 그래프 영역 (charts 와 같은 순서)

    범례 색 칸은 작아서 그래프 묶음과 따로 잡히고 MIN_SIZE 에 걸려 버려진다. 그러면 잘라 낸 그림과 그림 속 글자에
    항목 이름이 빠져서 어느 조각이 무엇인지 알 수 없다. (경제학원론_01 2쪽, 통계학_01 2쪽의 원그래프)
    서로 다른 그래프의 것이나 본문 글을 합치지 않도록 아래를 모두 만족할 때만 합친다.
      - 칸마다 주인 그래프를 정한다: 칸의 색이 그 그래프 안에 쓰였고, 색이 맞는 다른 그래프보다 확실히(절반 이하 거리) 가깝다.
        한 범례에 주인을 정하지 못한 칸이 하나라도 있으면 그 범례는 합치지 않는다. (어느 그래프 것인지 분명하지 않음)
        (붙어 있는 두 그래프의 범례가 한 줄로 이어져 보여도, 색이 다르면 칸마다 제 그래프로 간다)
      - 한 그래프로 가는 칸이 2개 이상이고 칸마다 색이 다르다 (같은 색 네모 글머리표 목록은 범례가 아니다)
      - 그 칸들 중 가장 가까운 것이 그래프에서 LEGEND_GAP 안에 있다 (넓은 가로 범례는 끝 칸이 더 멀 수 있다)
      - 합친 영역이 다른 그래프·표·이미지 그림을 새로 덮지 않는다 (붙어 있는 그래프끼리 한 그림이 되지 않게)
      - 합친 영역에 범례도 그래프도 아닌 글자(본문 문장)가 새로 들어오지 않는다
        (들어오면 잘라 낸 그림에서 문장이 잘리고, 그 문장이 '그림 속 글자'로 AI에게 가며 숫자 대조의 근거도 된다)
    """
    words = page.get_text("words")
    items = _legend_items(drawings, words, charts + others)
    out = list(charts)
    if not items:
        return out
    colors = [_chart_colors(drawings, c) for c in charts]
    centers = [pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2) for w in words]
    for group in _legend_groups(items):
        owner = []
        for it in group:
            near = sorted((_gap(it.area, c), k) for k, c in enumerate(charts) if it.color in colors[k])
            owner.append(None if not near or (len(near) > 1 and near[1][0] <= 2 * near[0][0] + 1) else near[0][1])
        if None in owner:
            continue
        for k in set(owner):
            mine = [it for it, o in zip(group, owner) if o == k]
            if len(mine) < 2 or len({it.color for it in mine}) < len(mine):
                continue
            if min(_gap(it.area, charts[k]) for it in mine) > LEGEND_GAP:
                continue   # 그래프에서 멀다
            merged = pymupdf.Rect(out[k])
            for it in mine:
                merged |= it.area
            if any(merged.intersects(o) and not out[k].intersects(o)
                   for o in [o for j, o in enumerate(out) if j != k] + others):
                continue   # 합치면 다른 그림·표를 새로 덮게 된다
            if any(merged.contains(c) and not out[k].contains(c) and not any(it.area.contains(c) for it in mine)
                   for c in centers):
                continue   # 합치면 본문 글이 그림 안으로 들어온다
            out[k] = merged
    return out
