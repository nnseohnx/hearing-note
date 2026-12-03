"""표 찾기와 칸 읽기: 차트·도식 가르기, 색칠한 바둑판 표, 칸 글자와 절댓값 막대, 한 칸에 쌓인 여러 행 나누기.

전체 흐름과 판단 규칙은 pdf_extract.py 맨 위 설명에 있다.
"""
from collections import defaultdict
import bisect
import itertools
import re
import pymupdf
from .common import CELL_GAP, NEAR
from .geometry import _clusters, _color, _inside, _nearest, _touching


CHART_FILLED_CELLS = 0.25  # 표 후보 칸 중 글자가 든 칸이 이 비율 미만이면 차트로 봄
CAPTIONED_CHART_FILLED = 0.5  # '그림' 캡션이 가까이 있으면 이 비율 미만까지 차트로 봄
FILLED_TABLE_TEXT = 0.5  # 색칠한 바둑판의 칸 중 글자가 든 칸이 이 비율 이상이어야 표로 봄
FILLED_MAX_RECTS = 600  # 쪽에 색칠한 네모가 이보다 많으면 표가 아니라 그림(열지도·픽셀 그림)으로 보고 바둑판 표를 찾지 않음
DIAGRAM_BOX_MIN = (20, 12)   # 도식 상자로 볼 닫힌 도형의 최소 가로·세로 (pt). 화살촉·점·밑줄은 상자가 아니다
DIAGRAM_GAP = 8        # 도식 상자끼리 서로 이만큼 이상 떨어져 있어야 함 (pt). 칸이 맞붙거나 흰 선(CELL_GAP)만큼 벌어진 표와 가른다
DIAGRAM_TEXT_IN_BOXES = 0.7   # 표 후보 안 낱말 중 이 비율 이상이 도식 상자 안에 있어야 함 (몇 칸만 강조 상자를 두른 진짜 표와 가른다)
DIAGRAM_EDGE = 2       # 상자 테두리 선 두께 여유 (pt): 테두리에서 이만큼 안쪽부터 '상자 안'
DIAGRAM_TOUCH = 8      # 연결선이 상자 테두리를 따라 겹쳐도 되는 길이 (pt, 또는 그 변의 1/4). 화살촉 너비 정도
DIAGRAM_MAX_BOXES = 60   # 상자가 이보다 많으면 도식인지 보지 않는다 (칸마다 네모를 그린 큰 표에서 오래 걸리지 않게)
TINY_SHAPE = 6         # 가로·세로가 모두 이 이하면 아주 작은 도형(점·작은 무늬) (pt)
ISOLATED_TINY_MAX = 200   # 떨어진 아주 작은 도형이 이보다 많은 쪽은 표 찾기에 그 도형들을 넘기지 않는다 (_table_paths)
FIGURE_CAPTION_RE = re.compile(r"^\s*(그림|Figure|Fig\.|차트|그래프)\s*\d+", re.I)


_PRIVATE_ONLY = re.compile(r"^[-\s]+$")   # 글꼴 전용 자리의 글자만 든 칸 (Symbol 글꼴의 ⋮ 가 ''로)
UNREADABLE_CELL = "(읽을 수 없는 기호)"


def _trim_table(rows: list[list[str]], running: set[str], top: bool = True, bottom: bool = True) -> list[list[str]]:
    """표 맨 위·맨 아래에 끌려 들어온 머리말·꼬리말 행과, 모든 칸이 빈 열을 뺀다.
    (표의 세로줄이 쪽 끝까지 내려가면 find_tables()가 꼬리말 'Applied Numerical Methods 6장 방정식의 근:'을 행으로 넣는다)
    행의 모든 낱말이 머리말·꼬리말의 낱말일 때만 뺀다. (낱말의 문장 부호는 떼고 본다: '근:' 과 ':' + '개방법')
    top·bottom: 표가 쪽 위·아래 끝(RUNNING_EDGE)에 닿아 있을 때만 그쪽 행을 본다. (머리말 낱말과 같은 '개체군' 한 칸짜리
    진짜 머리 행이 쪽 가운데 표에서 빠지지 않게)
    글꼴 전용 자리의 글자만 든 칸은 아무 소리도 나지 않으므로 '(읽을 수 없는 기호)'로 적는다."""
    def tokens(text):
        return [t for t in (re.sub(r"[^\w]", "", w) for w in text.split()) if t]

    words = {w for t in running for w in tokens(t)}

    def is_running(row):
        cells = tokens(" ".join(c for c in row if c))
        return bool(cells) and all(w in words for w in cells)

    while bottom and rows and is_running(rows[-1]):
        rows = rows[:-1]
    while top and rows and is_running(rows[0]):
        rows = rows[1:]
    keep = [k for k in range(max((len(r) for r in rows), default=0)) if any(k < len(r) and r[k] for r in rows)]
    return [[(UNREADABLE_CELL if (k < len(r) and r[k] and _PRIVATE_ONLY.match(r[k])) else (r[k] if k < len(r) else ""))
             for k in keep] for r in rows]


def _cell_words(page, cell) -> list:
    """표 한 칸의 단어(PyMuPDF words). 단어의 가운데가 칸 안에 있는 것만 넣는다.
    (표에 조금 겹쳐 놓인 설명 상자의 글이 끝 칸에 섞이지 않게)"""
    if cell is None:
        return []
    rect = pymupdf.Rect(cell)
    return [w for w in page.get_text("words", clip=rect)
            if rect.contains(pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2))]


def _word_lines(words) -> list[list]:
    """단어를 글자 줄로 묶는다. 세로 가운데가 앞 줄과 가까우면(큰 글자 높이의 절반 안) 같은 줄이다.
    아래첨자·위첨자는 바닥선이 몇 pt 어긋나도 같은 줄에 남아, 줄 안에서 왼쪽부터 읽힌다.
    (예전에는 바닥선을 3pt 단위로 나눠 'ε_a (%)'가 'ε (%) a'·'tε (%)'처럼 첨자가 앞뒤로 흩어졌다)"""
    lines: list[list] = []
    for w in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
        mid, h = (w[1] + w[3]) / 2, w[3] - w[1]
        if lines:
            last = lines[-1]
            last_mid = sum((v[1] + v[3]) / 2 for v in last) / len(last)
            if abs(mid - last_mid) <= 0.5 * max(h, max(v[3] - v[1] for v in last)):
                last.append(w)
                continue
        lines.append([w])
    return [sorted(line, key=lambda w: w[0]) for line in lines]


CELL_BAR_MIN_H = 6     # 칸 안의 짧은 세로선을 절댓값 막대로 보는 높이 (pt). 이보다 짧으면 장식·밑줄 조각
CELL_BAR_EDGE = 2      # 칸 테두리에서 이만큼 안쪽에 있어야 막대로 본다 (칸 선 자체를 막대로 잡지 않게)
CELL_SPACE_GAP = 0.25  # 글자 사이가 줄 높이의 이만큼보다 벌어지면 띄어 쓴다


def _cell_bars(drawings, cell) -> list[tuple]:
    """칸 안에 선 하나로 따로 그린 짧은 세로선(수식편집기가 그린 절댓값 막대). → 단어 모양 (x0, y0, x1, y1, '|')
    수치해석 6장의 반복 계산표 머리글 |ε_a| (%) 는 막대가 글자가 아니라 선이라 칸 글자에서 빠졌다."""
    if cell is None:
        return []
    rect = pymupdf.Rect(cell)
    out = []
    for d in drawings:
        items = d.get("items") or []
        if len(items) != 1 or items[0][0] != "l":
            continue
        a, b = items[0][1], items[0][2]
        top, bottom = min(a.y, b.y), max(a.y, b.y)
        if (abs(a.x - b.x) > 0.6 or not CELL_BAR_MIN_H <= bottom - top < rect.height
                or not rect.x0 + CELL_BAR_EDGE < a.x < rect.x1 - CELL_BAR_EDGE
                or top < rect.y0 - 1 or bottom > rect.y1 + 1):
            continue
        out.append((a.x, top, a.x, bottom, "|"))
    return out


def _chars_text(page, cell, bars) -> str:
    """칸 글자를 낱자 단위로 가로 가운데 순서에 맞춰 잇고, 막대(bars)를 그 자리에 끼운다.
    PyMuPDF 단어는 아래첨자를 앞 글자와 한 단어로 붙이며 순서를 뒤집기도 한다(ε_t 가 'tε').
    큰 ε 의 글자 상자가 첨자 t 와 막대까지 덮으므로 왼쪽 끝이 아니라 가운데로 줄 세운다."""
    rect = pymupdf.Rect(cell)
    chars = []
    for block in page.get_text("rawdict", clip=rect)["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for c in span["chars"]:
                    x0, y0, x1, y1 = c["bbox"]
                    if c["c"].strip() and rect.contains(pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)):
                        chars.append((x0, y0, x1, y1, c["c"]))
    out = []
    for line in _word_lines(chars + list(bars)):
        line.sort(key=lambda w: (w[0] + w[2]) / 2)
        gap = CELL_SPACE_GAP * max(w[3] - w[1] for w in line)
        text = ""
        for i, w in enumerate(line):
            if i and w[0] - line[i - 1][2] > gap:
                text += " "
            text += w[4]
        out.append(text)
    return " ".join(out)


def _cell_text(page, cell, drawings=()) -> str:
    """표 한 칸의 글자를 줄마다 왼쪽부터 읽어 잇는다. (글자 순서가 뒤섞이는 PDF 대비)
    선으로 그린 절댓값 막대가 짝으로 있는 칸만 낱자 단위로 다시 읽는다(_chars_text). 다른 칸은 예전과 같다.
    짝마다 두 막대 사이(가로)에 가운데가 오고 막대 높이에 걸친 글자가 있어야 막대로 본다.
    (글자 없이 칸 안에 그은 짧은 구분선 두 개를 '|'로 넣지 않게)"""
    bars = sorted(_cell_bars(drawings, cell), key=lambda b: b[0])
    words = _cell_words(page, cell)
    if bars and len(bars) % 2 == 0 and all(
            any(left[0] < (w[0] + w[2]) / 2 < right[0] and w[1] < left[3] and w[3] > left[1] for w in words)
            for left, right in zip(bars[::2], bars[1::2])):
        return _chars_text(page, cell, bars)
    return " ".join(w[4] for line in _word_lines(words) for w in line)


STACKED_MIN_LINES = 3      # 한 행 안에 글자 줄이 이만큼 이상 쌓여야 '여러 행이 한 칸에 모인 것'으로 본다
STACKED_MAX_WORDS = 4      # 나눈 칸 하나의 낱말이 평균 이만큼 이하여야 한다 (길게 줄바꿈된 글은 나누지 않는다)
STACKED_NUMERIC_SHARE = 0.6   # 나눈 칸 가운데 숫자 칸이 이만큼 이상이어야 한다 (반복 계산표·자료표)
_NUMERIC_CELL = re.compile(r"^[\s\d.,:%×xX+\-−<>()eE⋮…·]+$")


def _stacked_rows(page, cells) -> list[list[str]] | None:
    """몸통에 가로줄이 없는 표는 find_tables()가 여러 행을 한 칸에 줄바꿈으로 모아 '1행'으로 돌려준다.
    (수치해석 교재의 반복 계산표: 'i' 칸에 '0 1 2 … 10', 'x_i' 칸에 값 11개가 한 칸에 들어간다)
    이런 행을 글자 줄 높이로 다시 나눈다. 줄은 행 전체(모든 칸)의 단어로 정하므로, 어떤 칸이 비어 있어도(0행의 ε_a)
    값이 한 칸씩 밀리지 않는다. 숫자 칸이 대부분이고 칸마다 짧을 때만 나눈다 (긴 글이 줄바꿈된 행은 그대로).
    나눌 행이 아니면 None."""
    words = [_cell_words(page, c) for c in cells]
    lines = _word_lines([w for ws in words for w in ws])
    if len(lines) < STACKED_MIN_LINES:
        return None
    line_of = {id(w): k for k, line in enumerate(lines) for w in line}
    rows = [[" ".join(w[4] for w in sorted((w for w in ws if line_of[id(w)] == k), key=lambda w: w[0]))
             for ws in words] for k in range(len(lines))]
    filled = [c for r in rows for c in r if c]
    if (sum(1 for ws in words if len({line_of[id(w)] for w in ws}) >= STACKED_MIN_LINES) < 2
            or sum(len(c.split()) for c in filled) > STACKED_MAX_WORDS * len(filled)
            or sum(1 for c in filled if _NUMERIC_CELL.match(c)) < STACKED_NUMERIC_SHARE * len(filled)):
        return None
    return rows


def _table_paths(page, drawings) -> list[dict]:
    """find_tables(paths=…)에 넘길 도형. find_tables()가 닫힌 도형의 items 에 닫는 선을 덧붙이므로 복사해서 넘긴다.
    (그대로 넘기면 뒤에서 괄호 도형·분수선을 볼 때 도형 모양이 달라진다)

    떨어진 아주 작은 도형(가로·세로 TINY_SHAPE 이하이고 다른 도형과 NEAR 보다 멀리 떨어진 점·작은 무늬)이
    ISOLATED_TINY_MAX 개보다 많은 쪽에서는 그 도형들을 빼고 넘긴다. find_tables()는 도형마다 남은 도형 전체를 훑어서,
    이런 점이 수천 개면 표 찾기만 수십 초 걸린다. (PyMuPDF 안이라 고칠 수 없어서 넘기는 도형을 줄인다)
    그런 점은 다른 선과 NEAR 안으로 닿지 않아 표 선에 이어지거나(잇기) 칸 꼭짓점이 되지(만나기) 못하고, 혼자서는 칸 하나짜리
    표만 될 수 있다(extract()는 2줄 이상만 표로 쓴다). 그래도 결과가 달라질 수는 있다: PyMuPDF는 선 위치를 맞출 때 한 축으로만
    NEAR 안의 값을 이어 묶어서, 멀리 떨어진 점의 x·y 값이 줄줄이 이어지면 진짜 표의 선까지 옮겨 표를 놓친다.
    빼면 이것이 없어진다(표를 찾게 된다. 시험 test_table_is_found_despite_scattered_dots_snapping_its_lines).
    짧은 조각을 촘촘히 이어 그린 점선 테두리는 조각끼리 NEAR 안이라 '떨어진' 도형이 아니어서 그대로 넘긴다.
    점이 적은 보통 쪽은 아무것도 빼지 않는다.
    돌린 쪽(/Rotate)은 find_tables()가 돌리기 전 좌표로 도형을 다시 읽으므로 이것을 쓰지 않는다. (extract 에서 가린다)
    """
    keep = list(range(len(drawings)))
    boxes = [tuple(d["rect"]) for d in drawings]
    tiny = {i for i, b in enumerate(boxes) if b[2] - b[0] <= TINY_SHAPE and b[3] - b[1] <= TINY_SHAPE}
    if len(tiny) > ISOLATED_TINY_MAX and all(b[0] <= b[2] and b[1] <= b[3] for b in boxes):
        alone = {m[0] for _, m in _clusters(boxes, page.rect) if len(m) == 1 and m[0] in tiny}
        if len(alone) > ISOLATED_TINY_MAX:
            keep = [i for i in keep if i not in alone]
    return [dict(drawings[i], items=list(drawings[i]["items"]), rect=pymupdf.Rect(drawings[i]["rect"])) for i in keep]


def _is_chart(table, rect, caption: str, drawings) -> bool:
    """find_tables()가 잡은 표 후보가 사실은 차트인지."""
    figure_caption = bool(caption) and bool(FIGURE_CAPTION_RE.match(caption))
    if caption and not figure_caption:   # '표 1.' 캡션이면 표
        return False
    straight = slanted = 0   # 가로·세로 선과 네모 / 사선과 곡선(꺾은선, 원그래프, 점)
    for d in _inside(drawings, rect):
        for item in d["items"]:
            if item[0] == "l":
                a, b = item[1], item[2]
                if abs(a.x - b.x) > 1 and abs(a.y - b.y) > 1:
                    slanted += 1
                else:
                    straight += 1
            elif item[0] == "c":
                slanted += 1
            else:
                straight += 1
    if slanted >= 3 and slanted > straight:   # 머리칸 대각선 1~2개, 둥근 모서리 표는 여기 걸리지 않는다
        return True
    cells = [c for row in table.extract() for c in row if c is not None]   # None = 합친 칸에 덮인 자리
    if not cells:
        return figure_caption
    filled = sum(1 for c in cells if c.strip()) / len(cells)
    if len(cells) >= 6 and filled < CHART_FILLED_CELLS:
        return True
    # 옆·위 그림의 캡션이 가까이 있을 수도 있으므로, 캡션만 믿지 않고 칸이 절반 넘게 비었을 때만 차트로 본다
    return figure_caption and filled < CAPTIONED_CHART_FILLED


def _is_diagram(page, rect, drawings) -> bool:
    """find_tables()가 잡은 표 후보가 사실은 상자와 연결선으로 된 도식(순서도·조직도·가지 그림)인지.

    find_tables()는 상자 테두리와 연결선을 표 선으로 써서, 상자 사이 빈 곳까지 칸으로 나눈 빈칸투성이 표를 만든다.
    아래를 모두 만족할 때만 도식으로 본다. (진짜 표를 그림으로 보내면 칸 내용을 표로 읽을 수 없게 되므로 좁게 잡는다)
      - 글자가 든 닫힌 도형(상자)이 둘 이상이고, 상자끼리 모두 DIAGRAM_GAP 이상 떨어져 있다.
        진짜 표의 칸은 맞붙어 있다. (칸마다 테두리를 그린 표, 색칠한 칸 표, 머리 줄만 색칠한 표, 칸 사이 흰 선)
      - 상자 테두리를 따라 그은 다른 선이 없다. 진짜 표에서 머리 줄·줄무늬·합계 줄만 칠한 띠는 서로 떨어져 있고 글자도
        많이 품지만, 그 테두리를 따라 표 선이 지나간다. 도식 상자는 테두리를 상자 도형이 스스로 그린다.
      - 상자 바깥의 선이나 화살표가 상자 테두리에 거의 직각으로 닿아 있다(연결선). 연결선 없이 떨어진 상자만 늘어놓은 것은
        지금처럼 둔다. 테두리를 따라 길게 닿는 선은 연결선이 아니다.
      - 표 후보 안 낱말의 DIAGRAM_TEXT_IN_BOXES 이상이 상자 안에 있다. (선으로 그린 진짜 표에서 몇 칸만 강조 상자를
        두르면, 표 선이 그 상자에 닿아 연결선처럼 보이지만 글자 대부분은 상자 밖 보통 칸에 있다)
    캡션은 쓰지 않는다. 도식 바로 위 표의 '표 1.' 캡션이 가까이 있을 수 있기 때문이다. (차트와 달리 모양만으로 가를 수 있다)
    빈칸 비율도 쓰지 않는다. 빈칸이 조금 있는 진짜 표와 상자 사이를 칸으로 나눈 도식이 겹치기 때문이다.
    상자가 DIAGRAM_MAX_BOXES 개보다 많으면 보지 않는다(표로 둔다). 칸마다 네모를 따로 그린 큰 표에서 상자끼리 견주기가
    칸 수의 제곱만큼 걸리기 때문이다.
    20×12pt 이상의 닫힌 장식 도형(굵은 화살표·갈매기 모양·그림자)도 상자로 세므로, 그런 것으로 이은 도식은 표로 남는다.
    """
    E = DIAGRAM_EDGE
    boxes, others = [], []
    for d in _inside(drawings, rect):
        r = tuple(d["rect"])
        closed = (d.get("fill") is not None or d.get("closePath")
                  or any(it[0] in ("re", "qu") for it in d["items"]))
        if closed and r[2] - r[0] >= DIAGRAM_BOX_MIN[0] and r[3] - r[1] >= DIAGRAM_BOX_MIN[1]:
            boxes.append(r)
        else:
            others.append((r, d))
    if len(boxes) < 2 or len(boxes) > DIAGRAM_MAX_BOXES:
        return False
    centers = [((w[0] + w[2]) / 2, (w[1] + w[3]) / 2) for w in page.get_text("words", clip=rect)]

    def holds(b, x, y):
        return b[0] <= x <= b[2] and b[1] <= y <= b[3]

    def contains(a, b):
        return a[0] <= b[0] and a[1] <= b[1] and b[2] <= a[2] and b[3] <= a[3]

    # 다른 상자를 품은 큰 도형(표·도식 전체를 두른 테두리, 바탕)은 상자가 아니다. 같은 자리에 두 번 그린 것은 하나로
    boxes = [b for b in boxes if not any(o != b and contains(b, o) for o in boxes)]
    boxes = list({tuple(round(v, 1) for v in b): b for b in boxes}.values())
    text_boxes = [b for b in boxes if any(holds(b, x, y) for x, y in centers)]
    if len(text_boxes) < 2:
        return False
    for a, b in itertools.combinations(boxes, 2):
        dx, dy = max(b[0] - a[2], a[0] - b[2], 0), max(b[1] - a[3], a[1] - b[3], 0)
        if dx * dx + dy * dy < DIAGRAM_GAP * DIAGRAM_GAP:
            return False   # 맞붙은 칸이 있다: 표
    inside = sum(1 for x, y in centers if any(holds(b, x, y) for b in text_boxes))
    if inside < DIAGRAM_TEXT_IN_BOXES * len(centers):
        return False

    def ruled(b):   # 상자 테두리 한 변의 절반 이상을 따라 다른 선이 지나간다: 표의 줄·칸이다
        top = bottom = left = right = 0.0
        for r, _ in others:
            if r[3] - r[1] <= 2 * E:   # 가로선
                along = min(r[2], b[2]) - max(r[0], b[0])
                cy = (r[1] + r[3]) / 2
                top += along if along > 0 and abs(cy - b[1]) <= E else 0
                bottom += along if along > 0 and abs(cy - b[3]) <= E else 0
            if r[2] - r[0] <= 2 * E:   # 세로선
                along = min(r[3], b[3]) - max(r[1], b[1])
                cx = (r[0] + r[2]) / 2
                left += along if along > 0 and abs(cx - b[0]) <= E else 0
                right += along if along > 0 and abs(cx - b[2]) <= E else 0
        w, h = b[2] - b[0], b[3] - b[1]
        return max(top, bottom) >= 0.5 * w or max(left, right) >= 0.5 * h
    if any(ruled(b) for b in text_boxes):
        return False

    def connects(r, d):   # 상자 밖에서 상자 테두리에 거의 직각으로 닿는 선·화살촉 (흰 선은 칸 사이 구분선이라 보지 않는다)
        if all(c is None or _color(c) == (1.0, 1.0, 1.0) for c in (d.get("color"), d.get("fill"))):
            return False
        for b in text_boxes:
            ix0, iy0, ix1, iy1 = b[0] + E, b[1] + E, b[2] - E, b[3] - E
            if r[0] < ix1 and ix0 < r[2] and r[1] < iy1 and iy0 < r[3]:
                continue   # 상자 안으로 들어간다
            if not (b[0] - NEAR <= r[2] and r[0] <= b[2] + NEAR and b[1] - NEAR <= r[3] and r[1] <= b[3] + NEAR):
                continue   # 닿지 않는다
            along_x = min(r[2], b[2]) - max(r[0], b[0])   # 위·아래 테두리를 따라 겹친 길이
            along_y = min(r[3], b[3]) - max(r[1], b[1])   # 왼쪽·오른쪽 테두리를 따라 겹친 길이
            if (r[3] <= iy0 or r[1] >= iy1) and along_x <= max(DIAGRAM_TOUCH, 0.25 * (b[2] - b[0])):
                return True
            if (r[2] <= ix0 or r[0] >= ix1) and along_y <= max(DIAGRAM_TOUCH, 0.25 * (b[3] - b[1])):
                return True
        return False
    return any(connects(r, d) for r, d in others)


def _fill_rects(drawings, page_rect) -> list[pymupdf.Rect]:
    """바탕색만 칠한 네모(칸 후보). 쪽 절반 이상을 덮는 배경, 아주 작은 점·선은 뺀다. 같은 네모를 두 번 그린 것은 하나로."""
    out, seen = [], set()
    for d in drawings:
        items = d["items"]
        if d.get("fill") is None or len(items) != 1 or items[0][0] != "re":
            continue
        r = pymupdf.Rect(items[0][1]).normalize()
        key = tuple(round(v, 1) for v in r)
        if r.width < 10 or r.height < 8 or r.get_area() > 0.5 * page_rect.get_area() or key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def _grid_lines(values) -> list[float]:
    """칸 경계 좌표를 CELL_GAP 안에서 하나로 모은다. (흰 선 틈 때문에 1~2pt씩 어긋난 경계)"""
    out = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= CELL_GAP:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(g) / len(g) for g in out]


def _filled_tables(page, drawings) -> list[tuple[pymupdf.Rect, list[list[str]]]]:
    """테두리 선 없이 칸마다 바탕색 네모를 칠한 표를 찾는다. (디지털 트랜스포메이션(DX) 9쪽의 '구분/정의/주요기업' 표)

    맞붙은 색 네모 묶음이 2행 2열 이상의 바둑판을 빈틈없이 한 겹으로 덮고, 칸 절반 이상에 글자가 있을 때만 표로 본다.
    (막대그래프의 막대는 사이가 떨어져 있고, 제목 띠 + 본문 상자는 한 열이라 걸리지 않는다)
    합친 칸은 덮은 자리 중 첫 자리에 글자를 두고 나머지는 빈칸으로 둔다.
    """
    rects = [tuple(r) for r in _fill_rects(drawings, page.rect)]   # 튜플로: pymupdf.Rect 속성 읽기는 느리다
    if len(rects) > FILLED_MAX_RECTS:
        return []   # 색 네모가 이렇게 많으면 표가 아니라 그림(열지도·픽셀 그림)이다. 묶기만 해도 오래 걸린다
    groups, left = [], list(range(len(rects)))
    while left:   # 맞붙은 네모끼리 묶기
        todo, group = [left.pop()], []
        while todo:
            i = todo.pop()
            group.append(rects[i])
            near = [j for j in left if _touching(rects[i], rects[j])]
            left = [j for j in left if j not in near]
            todo += near
        if len(group) >= 4:
            groups.append(group)
    found, words = [], None
    for group in groups:
        xs = _grid_lines([v for r in group for v in (r[0], r[2])])
        ys = _grid_lines([v for r in group for v in (r[1], r[3])])
        if len(xs) < 3 or len(ys) < 3:
            continue
        # 네모마다 덮는 칸(행·열 번호)을 매긴다. 빈 자리나 두 번 덮인 자리가 있으면 바둑판이 아니다
        owner, tiled = {}, True
        for n, r in enumerate(group):
            c0, c1 = _nearest(xs, r[0]), _nearest(xs, r[2])
            r0, r1 = _nearest(ys, r[1]), _nearest(ys, r[3])
            if c1 <= c0 or r1 <= r0:
                tiled = False
                break
            for a in range(r0, r1):
                for b in range(c0, c1):
                    tiled = tiled and (a, b) not in owner
                    owner[(a, b)] = n
        if not tiled or len(owner) != (len(xs) - 1) * (len(ys) - 1):
            continue
        # 쪽의 낱말을 한 번만 읽어, 가운데가 든 칸의 네모에 나눠 담는다
        if words is None:
            words = page.get_text("words")
        texts = defaultdict(list)
        for w in words:
            cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
            if xs[0] <= cx <= xs[-1] and ys[0] <= cy <= ys[-1]:
                n = owner.get((max(0, bisect.bisect_right(ys, cy) - 1), max(0, bisect.bisect_right(xs, cx) - 1)))
                if n is not None:
                    texts[n].append(w)
        if len(texts) < FILLED_TABLE_TEXT * len(group):
            continue
        rows = [[""] * (len(xs) - 1) for _ in range(len(ys) - 1)]
        for n, r in enumerate(group):   # 합친 칸은 덮은 자리 중 첫 자리에 글자를 둔다
            ws = sorted(texts.get(n, []), key=lambda w: (round(w[3] / 3), w[0]))
            rows[_nearest(ys, r[1])][_nearest(xs, r[0])] = " ".join(w[4] for w in ws)
        rows = [r for r in rows if any(r)]
        if len(rows) >= 2:
            found.append((pymupdf.Rect(xs[0], ys[0], xs[-1], ys[-1]), rows))
    return found
