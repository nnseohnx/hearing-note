"""수식 글줄 읽기의 바탕: 위·아래첨자 표시, 도형으로 그린 괄호·근호 되살리기, 글자 단위 위치 정보.

전체 흐름과 판단 규칙은 pdf_extract.py 맨 위 설명에 있다.
"""
from collections import defaultdict
import re
from typing import NamedTuple
import pymupdf
from .common import BULLET_ALIGN, BULLET_MARKS


def _is_subscript(span, ref, horizontal: bool) -> bool:
    """아래첨자인지: 줄의 기준 조각(ref)보다 작고, 글자 바닥선이 눈에 띄게 아래에 있다.

    PyMuPDF는 위첨자만 표시해 준다(flags 1번 비트, TEXT_FONT_SUPERSCRIPT). 아래첨자 표시는 따로 없다.
    위첨자 판단(바닥선이 글자 크기의 10%보다 더 위)을 거꾸로 써서, 아래로 10%보다 더 내려간 작은 글자를 아래첨자로 본다.
    크기가 같은데 높이만 다른 글자는 줄 묶음이 어긋난 것일 수 있어 건드리지 않는다.
    """
    return (horizontal
            and span["size"] < 0.9 * ref["size"]
            and span["origin"][1] > ref["origin"][1] + 0.1 * span["size"])


class Line(NamedTuple):
    text: str
    rect: pymupdf.Rect
    split_mark: bool = False   # 줄 첫 조각이 글머리표 기호('-'·'√') 하나뿐이고 바로 뒤 조각과 글꼴이 다르다


def _split_mark(spans) -> bool:
    first = spans[0]["text"].strip()
    return (len(first) == 1 and first in BULLET_MARKS and len(spans) > 1
            and spans[1]["font"] != spans[0]["font"])


def _is_superscript(span, ref, horizontal: bool, reordered: bool) -> bool:
    """위첨자인지. 보통은 PyMuPDF의 위첨자 표시(flags 1번 비트)를 믿는다.
    조각 순서가 위치와 어긋난 줄(reordered)에서는 그 표시가 엉뚱한 이웃 글자를 기준으로 붙으므로
    아래첨자 판단을 거꾸로 써서 크기와 높이로 본다. (기준 조각보다 작고, 바닥선이 글자 크기의 10%보다 더 위)"""
    raised = (horizontal and span["size"] < 0.9 * ref["size"]
              and span["origin"][1] < ref["origin"][1] - 0.1 * span["size"])
    if not reordered:
        # 위첨자 표시가 없어도 작고 올라간 조각은 위첨자다. (PowerPoint 수식은 표시 없이 '𝔼[X²]'의 2를 작게 올려 쓴다.
        # 아래첨자도 표시가 없어서 크기와 높이로 본다: _is_subscript)
        return bool(span["flags"] & pymupdf.TEXT_FONT_SUPERSCRIPT) or raised
    return raised


def _subpaths(items) -> list[list]:
    """도형의 선·곡선을 이어진 것끼리 나눈다. (앞 조각의 끝점과 다음 조각의 시작점이 다르면 새 윤곽)"""
    out, last = [], None
    for it in items:
        if not out or last is None or abs(it[1].x - last.x) > 0.05 or abs(it[1].y - last.y) > 0.05:
            out.append([])
        out[-1].append(it)
        last = it[-1]
    return out


def _points_rect(sub) -> pymupdf.Rect:
    pts = [p for it in sub for p in it[1:]]
    return pymupdf.Rect(min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts))


def _round_pair(d) -> tuple[pymupdf.Rect, pymupdf.Rect] | None:
    """소괄호 한 쌍 '( )'인지. 맞으면 (여는 쪽 영역, 닫는 쪽 영역).
      - 선과 곡선만으로 된 닫힌 윤곽이 딱 둘, 둘 다 곡선이 4개 이상이고 조각이 14개 이하
      - 왼쪽 윤곽의 맨 위 끝이 오른쪽에(왼쪽으로 불룩한 '('), 오른쪽 윤곽의 맨 위 끝이 왼쪽에(')')"""
    items = d["items"]
    if not 8 <= len(items) <= 30 or any(it[0] not in ("c", "l") for it in items):
        return None
    subs = _subpaths(items)
    if len(subs) != 2 or not all(sum(it[0] == "c" for it in s) >= 4 and len(s) <= 14 for s in subs):
        return None
    (left, lsub), (right, rsub) = sorted(((_points_rect(s), s) for s in subs), key=lambda g: g[0].x0)
    top_l = min((p for it in lsub for p in it[1:]), key=lambda p: p.y)
    top_r = min((p for it in rsub for p in it[1:]), key=lambda p: p.y)
    if top_l.x > left.x0 + 0.4 * left.width and top_r.x < right.x1 - 0.4 * right.width:
        return left, right
    return None


def _bar_pair(d) -> tuple[pymupdf.Rect, pymupdf.Rect] | None:
    """세로 막대 한 쌍 '| |'인지: 가늘고 긴 네모(re) 딱 둘. 맞으면 (왼쪽 막대, 오른쪽 막대).
    (AI를위한수학 Chebyshev 쪽의 P(|X − 𝔼[X]| ≥ a), |C| 의 막대가 이렇게 그려져 글자로 뽑히지 않았다)"""
    items = d["items"]
    if len(items) != 2 or any(it[0] != "re" for it in items):
        return None
    left, right = sorted((pymupdf.Rect(it[1]) for it in items), key=lambda r: r.x0)
    if not all(r.width <= 3 and r.width <= 0.2 * r.height for r in (left, right)):
        return None
    return left, right


def _square_side(sub, r) -> str | None:
    """직선만으로 된 윤곽 하나가 대괄호·바닥·천장 기호의 어느 쪽인지. → '[', ']', '⌈', '⌉', '⌊', '⌋' 또는 None
    세로 기둥이 왼쪽이면 여는 쪽, 오른쪽이면 닫는 쪽. 위·아래 끝에서 옆으로 뻗은 팔이 둘 다 있으면 대괄호,
    위에만 있으면 천장, 아래에만 있으면 바닥."""
    pts = [p for it in sub for p in it[1:]]
    # 기둥: 높이의 60% 넘게 이어지는 세로 선. (꼭짓점은 위아래 끝에만 있어서 꼭짓점으로는 기둥 자리를 알 수 없다)
    stem = [x for it in sub if it[0] == "l" and abs(it[1].x - it[2].x) < 0.05 and abs(it[1].y - it[2].y) >= 0.6 * r.height
            for x in (it[1].x, it[2].x)]
    if not stem:
        return None
    opening = sum(stem) / len(stem) < (r.x0 + r.x1) / 2

    def arm(rows):   # 위(또는 아래) 끝 점들이 가로로 거의 다 걸치면 팔이 있다
        xs = [p.x for p in rows]
        return bool(xs) and max(xs) - min(xs) >= 0.7 * r.width

    top = arm([p for p in pts if p.y <= r.y0 + 0.12 * r.height])
    bottom = arm([p for p in pts if p.y >= r.y1 - 0.12 * r.height])
    if top and bottom:
        return "[" if opening else "]"
    if top:
        return "⌈" if opening else "⌉"
    if bottom:
        return "⌊" if opening else "⌋"
    return None


def _brace_pair(d) -> tuple[pymupdf.Rect, pymupdf.Rect] | None:
    """중괄호 한 쌍 '{ }'인지: 곡선이 많은(조각 16개 이상, 곡선 8개 이상) 닫힌 윤곽이 딱 둘이고,
    왼쪽 윤곽의 가장 왼쪽 점과 오른쪽 윤곽의 가장 오른쪽 점(뾰족한 끝)이 가운데 높이(위아래 20% 안)에 있다.
    (AI를위한수학 18쪽 C = {x ∈ S | d ≤ x ≤ u} 의 중괄호가 이렇게 그려져 빠졌다. 소괄호는 조각이 14개 이하라 걸리지 않는다)"""
    items = d["items"]
    if len(items) < 32 or any(it[0] not in ("c", "l") for it in items):
        return None
    subs = _subpaths(items)
    if len(subs) != 2 or not all(len(s) >= 16 and sum(it[0] == "c" for it in s) >= 8 for s in subs):
        return None
    (left, lsub), (right, rsub) = sorted(((_points_rect(s), s) for s in subs), key=lambda g: g[0].x0)
    tip_l = min((q for it in lsub for q in it[1:]), key=lambda q: q.x)
    tip_r = max((q for it in rsub for q in it[1:]), key=lambda q: q.x)
    if all(abs(tip.y - (r.y0 + r.y1) / 2) <= 0.2 * r.height for tip, r in ((tip_l, left), (tip_r, right))):
        return left, right
    return None


def _radical(d) -> tuple[pymupdf.Rect, pymupdf.Rect] | None:
    """근호 '√ ̅'인지: 직선만으로 된 채운 윤곽 하나에서, 위쪽 가로줄(덮개)이 오른쪽 끝까지 뻗고
    아래 끝(체크 모양의 바닥)은 덮개가 시작하는 곳보다 왼쪽에만 있다. 맞으면 (체크 부분 영역, 오른쪽 끝의 가는 영역).
    (AI를위한수학 3쪽 σ_X = √Var(X) 의 근호가 이렇게 그려져, 빠진 채로 'σ_X = Var(X)'라는 틀린 식이 될 뻔했다)"""
    items = d["items"]
    if not 8 <= len(items) <= 30 or any(it[0] != "l" for it in items) or len(_subpaths(items)) != 1:
        return None
    r = d["rect"]
    pts = [q for it in items for q in it[1:]]
    top = [q.x for q in pts if q.y <= r.y0 + 0.12 * r.height]
    bottom = [q.x for q in pts if q.y >= r.y1 - 0.12 * r.height]
    if not top or not bottom or max(top) < r.x1 - 0.5 or max(top) - min(top) < 0.4 * r.width:
        return None
    start = min(top)   # 덮개가 시작하는 곳
    if max(bottom) >= start or start - r.x0 < 0.3 * r.height:   # 체크 부분은 높이의 30% 넘게 넓다 (덮개가 길어도)
        return None
    return pymupdf.Rect(r.x0, r.y0, start, r.y1), pymupdf.Rect(r.x1, r.y0, r.x1, r.y1)


SQUARE_PAIRS = {("[", "]"), ("⌈", "⌉"), ("⌊", "⌋")}


def _square_pair(d) -> tuple[pymupdf.Rect, pymupdf.Rect, str] | None:
    """대괄호 '[ ]', 천장 '⌈ ⌉', 바닥 '⌊ ⌋' 한 쌍인지: 직선만으로 된 닫힌 윤곽이 딱 둘(하나에 조각 4~12개).
    맞으면 (여는 쪽 영역, 닫는 쪽 영역, 두 글자)."""
    items = d["items"]
    if not 8 <= len(items) <= 24 or any(it[0] != "l" for it in items):
        return None
    subs = _subpaths(items)
    if len(subs) != 2 or not all(4 <= len(s) <= 12 for s in subs):
        return None
    (left, lsub), (right, rsub) = sorted(((_points_rect(s), s) for s in subs), key=lambda g: g[0].x0)
    pair = (_square_side(lsub, left), _square_side(rsub, right))
    if pair not in SQUARE_PAIRS:
        return None
    return left, right, pair[0] + pair[1]


def _drawn_parens(drawings) -> list[tuple[pymupdf.Rect, pymupdf.Rect, pymupdf.Rect, str]]:
    """수식편집기가 글자 대신 도형으로 그린 괄호류 한 쌍을 찾는다.
    → [(여는 쪽 영역, 닫는 쪽 영역, 도형 영역, 앞뒤 글자 '()' '[]' '||' '⌈⌉' '⌊⌋' 또는 근호 ('√(', ')'))]

    Cambria Math 식(PowerPoint)은 괄호류 한 쌍을 채우기만 한 도형 하나로 그려서 글자로 뽑히지 않는다.
    (곤충생태학 7강의 N(t+1) 이 'Nt+ 1' 로, AI를위한수학의 P(|X − 𝔼[X]| ≥ a) 가 'P(X−𝔼X ≥ a)' 로 뽑힘)
    절댓값 막대가 빠지면 '뜻이 갈리는 자리'(|A|: 절댓값·원소 개수·행렬식)도 사라져 뜻 고르기를 하지 못한다.
    모양마다 _round_pair, _bar_pair, _square_pair 의 조건을 보고, 공통으로 아래를 본다.
      - 채운 도형이고, 두 윤곽은 좌우로 떨어져 있으며, 높이가 도형 높이와 같고, 폭이 높이의 절반 이하(근호의 체크 부분은 빼고)
    사이에 글자가 있는지는 괄호를 넣을 때 따로 본다.
    """
    out = []
    for d in drawings:
        if d.get("fill") is None or d["rect"].height < 6:
            continue
        found = None
        if (pair := _round_pair(d)) is not None:
            found = (*pair, "()")
        elif (pair := _bar_pair(d)) is not None:
            found = (*pair, "||")
        elif (pair := _brace_pair(d)) is not None:
            found = (*pair, ("\\{", "\\}"))   # 그냥 { } 는 LaTeX에서 묶음 표시라 읽히지 않는다
        elif (pair := _radical(d)) is not None:
            found = (*pair, ("√(", ")"))   # 덮개 아래 글자를 √( … ) 로 감싼다 (math_describe 가 '루트 시작 … 루트 끝'으로 읽는다)
        else:
            found = _square_pair(d)
        if found is None:
            continue
        left, right, marks = found
        h = d["rect"].height
        narrow = marks[0] != "√("   # 근호의 체크 부분은 높이의 절반보다 넓을 수 있다
        if left.x1 >= right.x0 or not all(r.height >= 0.9 * h and (r.width <= 0.5 * r.height or not narrow)
                                          for r in (left, right)):
            continue
        out.append((left, right, pymupdf.Rect(d["rect"]), marks))
    return out


def _paren_marks(chars: list[tuple[float, float, tuple, bool]], parens) -> tuple[dict, dict, set]:
    """도형 괄호류를 넣을 자리. chars: (가운데 x, 가운데 y, 열쇠, 빈칸인지) 목록.
    → (열쇠 → 앞에 붙일 글자, 열쇠 → 뒤에 붙일 글자, 지울 빈칸 열쇠)
    괄호 사이(가로)에 가운데가 오고, 괄호 높이 안에 가운데가 오는 글자가 있을 때만 넣는다.
    괄호 도형 자리에 PyMuPDF가 끼워 넣은 빈칸은 지운다. ('N (t+1)' 이 아니라 'N(t+1)')"""
    before, after, drop = defaultdict(str), defaultdict(str), set()
    # 좁은(안쪽) 것부터 넣어야 같은 글자 앞에 두 괄호가 붙을 때 바깥 괄호가 바깥에 온다: P(|X|) 이지 P|(X)| 가 아니다
    for left, right, _, marks in sorted(parens, key=lambda p: p[1].x1 - p[0].x0):
        inner = sorted((c for c in chars if not c[3] and left.x1 - 1 <= c[0] <= right.x0 + 1
                        and left.y0 <= c[1] <= left.y1), key=lambda c: c[0])
        if inner:
            before[inner[0][2]] = marks[0] + before[inner[0][2]]
            after[inner[-1][2]] += marks[1]
            drop |= {c[2] for c in chars if c[3] and left.y0 <= c[1] <= left.y1
                     and (left.x0 <= c[0] <= left.x1 or right.x0 <= c[0] <= right.x1)}
    return before, after, drop


JOIN_GAP = 1.2   # 같은 바닥선의 두 줄 사이가 글자 크기의 이 배 안이면 한 줄로 잇는다


def _main_baseline(line: dict) -> tuple[float, float]:
    """줄의 본 글자(가장 큰 조각) 바닥선 높이와 크기."""
    spans = [sp for sp in line["spans"] if "".join(c["c"] for c in sp.get("chars", [])).strip()] or line["spans"]
    big = max(spans, key=lambda sp: sp["size"])   # 빈칸 조각은 빼고 본다 (올라간 자리에 놓인 빈칸이 기준이 되지 않게)
    return big["origin"][1], big["size"]


def _joined_lines(lines: list[dict]) -> list[dict]:
    """한 글상자 안에서 PyMuPDF가 한 줄을 여러 줄로 쪼갠 것을 다시 잇는다.
    PowerPoint 수식은 도형으로 그린 괄호 뒤의 위첨자에서 줄이 끊겨 'Var(X) = 𝔼[(X−𝔼[X])²]'가
    '𝑉𝑉𝑉(𝑋)= 𝔼[(𝑋−𝔼[𝑋])]' 와 '[2] = 𝔼[𝑋2] …' 로 뽑혔다. (AI를위한수학 3쪽)
    가로줄이고, 본 글자 바닥선이 같고(글자 크기의 15% 안), 뒤 줄이 앞 줄 끝에서 JOIN_GAP 안에 바로 이어질 때만 잇는다."""
    out: list[dict] = []
    for line in lines:
        if not line.get("spans"):
            continue
        prev = out[-1] if out else None
        flat = abs(line["dir"][0] - 1) < 1e-3 and abs(line["dir"][1]) < 1e-3
        if prev is not None and flat and abs(prev["dir"][0] - 1) < 1e-3 and abs(prev["dir"][1]) < 1e-3:
            (b0, s0), (b1, s1) = _main_baseline(prev), _main_baseline(line)
            size = max(s0, s1)
            gap = line["bbox"][0] - prev["bbox"][2]
            if abs(b0 - b1) <= 0.15 * size and -0.5 * size <= gap <= JOIN_GAP * size:
                out[-1] = {**prev, "spans": prev["spans"] + line["spans"],
                           "bbox": tuple(pymupdf.Rect(prev["bbox"]) | pymupdf.Rect(line["bbox"]))}
                continue
        out.append(line)
    return out


def _lines_with_scripts(page, parens=(), raw=None) -> list[Line]:
    """페이지의 글을 줄 단위로 읽는다. 위첨자는 ^{ }, 아래첨자는 _{ } 로 감싼다. (x2 → x^{2}, xi → x_{i})
    parens(_drawn_parens 결과)가 있으면 도형으로 그린 괄호를 그 자리에 ( ) 로 되살린다."""
    out = []
    for block in (page.get_text("rawdict") if raw is None else raw)["blocks"]:
        for line in _joined_lines(block.get("lines", [])):
            spans = line["spans"]
            if not spans:
                continue
            for sp in spans:
                for ch in sp["chars"]:
                    ch["c"] = MISMAPPED.get(ch["c"], ch["c"])
                sp["text"] = "".join(ch["c"] for ch in sp["chars"])
            horizontal = abs(line["dir"][0] - 1) < 1e-3 and abs(line["dir"][1]) < 1e-3
            # MathType은 아래첨자를 밑글자보다 먼저 써 넣는다: 조각 순서가 위치와 어긋나면 위치 순서로 다시 세운다
            reordered = horizontal and any(b["bbox"][0] < a["bbox"][0] - 1 for a, b in zip(spans, spans[1:]))
            if reordered:
                spans = sorted(spans, key=lambda sp: sp["bbox"][0])
            # 줄 높이 정도의 괄호만 줄 글자에 넣는다. 분수처럼 두 줄을 감싸는 큰 괄호는 줄마다 넣으면 원문이 깨지므로
            # 분수 다시 묶기(_editor_fractions)에서만 쓴다
            line_parens = [p for p in parens if p[2].height <= 1.5 * max(sp["size"] for sp in spans)]
            if line_parens and horizontal:
                keyed = [((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2, (i, j), not ch["c"].strip())
                         for i, sp in enumerate(spans) for j, ch in enumerate(sp["chars"])
                         for g in (_glyph_rect(ch, sp["size"]),)]
                before, after, drop = _paren_marks(keyed, line_parens)
                for i, sp in enumerate(spans):
                    sp["text"] = "".join(before.get((i, j), "") + ("" if (i, j) in drop else ch["c"])
                                         + after.get((i, j), "") for j, ch in enumerate(sp["chars"]))
            # 기준 글자: 글자 수가 가장 많은 조각(같으면 큰 것). 큰 ∑·∫·● 하나가 기준이 되어
            # 뒤의 보통 글자를 아래첨자로 잘못 보는 일을 막는다.
            ref = max(spans, key=lambda sp: (len(sp["text"].strip()), sp["size"]))
            parts = []
            for i, span in enumerate(spans):
                t = span["text"]
                if t.strip() and _is_superscript(span, ref, horizontal, reordered):
                    t = "^{" + t.strip() + "}"
                elif t.strip() and i > 0 and _is_subscript(span, ref, horizontal):
                    t = "_{" + t.strip() + "}"
                parts.append(t)
            text = _closers_out("".join(parts).strip())
            if text:
                out.append(Line(text, _line_rect(line, spans), _split_mark(spans)))
    return out


_SCRIPT_GROUP = re.compile(r"([_^])\{([^{}]*)\}")
_CLOSE_OF = {")": "(", "]": "[", "⌉": "⌈", "⌋": "⌊"}


def _closers_out(text: str) -> str:
    """첨자 괄호 끝에 붙은, 짝 없는 닫는 괄호를 첨자 밖으로 뺀다. ('P(ℇ_{1)}' → 'P(ℇ_{1})', '𝔼[𝑋^{𝑘]}' → '𝔼[𝑋^{𝑘}]')
    첨자 글자와 바로 뒤의 닫는 괄호가 한 조각으로 뽑히거나, 도형 괄호를 첨자 글자 뒤에 붙이면 이렇게 된다.
    첨자 안에서 짝이 맞는 괄호('^{(n−1)}')는 그대로 둔다."""
    def fix(m):
        body, tail = m.group(2), ""
        while body and body[-1] in _CLOSE_OF and body.count(body[-1]) > body.count(_CLOSE_OF[body[-1]]):
            tail, body = body[-1] + tail, body[:-1]
        return f"{m.group(1)}{{{body}}}{tail}" if body.strip() else m.group(0)
    return _SCRIPT_GROUP.sub(fix, text)


def _line_rect(line: dict, spans: list[dict]) -> pymupdf.Rect:
    """줄의 자리. 글자 상자가 비정상적으로 높은 줄(_glyph_rect 참고)은 글자 자리들을 합쳐 다시 잡는다.
    (줄 상자가 111pt 높이면 다시 묶은 분수 식의 자리 안에 있는지 판단하지 못해, 쪼개진 줄을 따로 수식으로 읽었다)"""
    r = pymupdf.Rect(line["bbox"])
    size = max(sp["size"] for sp in spans)
    if r.height <= TALL_GLYPH * size:
        return r
    out = pymupdf.Rect()
    for sp in spans:
        for ch in sp["chars"]:
            out |= _glyph_rect(ch, sp["size"])
    return out if not out.is_empty else r


def _bullet_kind(line: Line, lines: list[Line]) -> str | None:
    """줄 앞의 '-'·'√'가 글머리표인지. "bullet"(글머리표), "symbol"(마이너스·루트), "unsure"(판단이 안 섬), None(해당 없음).

    글자만으로는 '-x = 3'(음수)과 '-N1 = 14'(글머리표 + 식), '√2 = 1.414'와 '√ N0 + B = N1'(체크 표시 글머리표)을
    가를 수 없어서 같은 쪽의 배치를 본다.
      - 목록: 같은 쪽에서 같은 기호로 시작하는 줄이 같은 자리(BULLET_ALIGN 안)에 둘 이상 있다
      - 떨어진 조각: 기호가 뒤 글자와 다른 글꼴의 조각이거나('-' 굴림 + 수식 Cambria Math), 기호 뒤를 띄어 썼거나,
        기호만 따로 한 줄로 뽑혔다
    둘 다면 글머리표, 둘 다 아니면 수식 기호, 하나만이면 판단하지 않는다.
    """
    mark = line.text[:1]
    if not mark or mark not in BULLET_MARKS:
        return None
    if mark in "✓✔":   # 체크 표시는 수식 기호로 쓰이지 않는다
        return "bullet"
    in_list = sum(1 for o in lines if o.text[:1] == mark and abs(o.rect.x0 - line.rect.x0) <= BULLET_ALIGN) >= 2
    apart = line.split_mark or line.text[1:2].isspace() or len(line.text) == 1   # 기호만 따로 한 줄로 뽑힌 것도 떨어진 조각
    if in_list and apart:
        return "bullet"
    return "unsure" if in_list or apart else "symbol"


class _Char(NamedTuple):
    rect: pymupdf.Rect
    c: str
    size: float

    @property
    def cy(self) -> float:
        return (self.rect.y0 + self.rect.y1) / 2

    @property
    def cx(self) -> float:
        return (self.rect.x0 + self.rect.x1) / 2


# 수식 글꼴이 큰 연산자 모양에 엉뚱한 글자를 적어 둔 것 → 원래 글자. (AI를위한수학 7쪽: 큰 ∑ 가 싱할라 문자 '෍'(U+0DCD)로 뽑힘.
# 같은 쪽의 보통 크기 ∑ 는 제대로 뽑혀서, 같은 자리의 모양을 보고 정했다)
MISMAPPED = {"෍": "∑"}
TALL_GLYPH = 2.0   # 글자 상자 높이가 글자 크기의 이 배를 넘으면 글꼴 정보가 잘못된 것으로 보고 바닥선으로 다시 잡는다


def _glyph_rect(ch: dict, size: float) -> pymupdf.Rect:
    """글자 하나의 자리. 보통은 PyMuPDF가 준 상자 그대로다.
    PowerPoint 수식 글꼴(Cambria Math)은 글자 상자를 크기의 5배 넘게(20pt 글자에 111pt) 높게 내 주는 일이 있다.
    그러면 위아래 줄까지 한 식의 자리로 잡히고, 큰 괄호 안 글자의 높이도 틀리게 잰다. (AI를위한수학 Chebyshev 쪽)
    그런 상자는 바닥선(origin)에서 글자 크기만큼(위 0.75, 아래 0.2)으로 다시 잡는다."""
    r = pymupdf.Rect(ch["bbox"])
    if r.height > TALL_GLYPH * size and "origin" in ch:
        base = ch["origin"][1]
        return pymupdf.Rect(r.x0, base - 0.75 * size, r.x1, base + 0.2 * size)
    return r


def _page_chars(page, raw=None) -> list[_Char]:
    """가로줄 글자를 한 글자씩 위치와 함께 읽는다. 자리는 _glyph_rect 로 잡는다."""
    out = []
    for block in (page.get_text("rawdict") if raw is None else raw)["blocks"]:
        for line in block.get("lines", []):
            if abs(line["dir"][0] - 1) > 1e-3 or abs(line["dir"][1]) > 1e-3:
                continue
            for span in line["spans"]:
                out += [_Char(_glyph_rect(ch, span["size"]), MISMAPPED.get(ch["c"], ch["c"]), span["size"])
                        for ch in span["chars"]]
    return out


def _hangul(ch: _Char) -> bool:
    return "가" <= ch.c <= "힣"


def _join(chars: list[_Char]) -> str:
    """글자를 왼쪽부터 잇는다. 사이가 글자 크기의 1/4보다 벌어지면 한 칸 띄운다."""
    out, prev = "", None
    for ch in sorted(chars, key=lambda c: c.rect.x0):
        if prev is not None and ch.rect.x0 - prev.rect.x1 > 0.25 * ch.size and not out.endswith(" "):
            out += " "
        out += ch.c
        prev = ch
    return out


def _one_row(chars: list[_Char]) -> bool:
    """글자들이 한 줄(같은 높이, 같은 크기)에 있는지. 첨자가 섞인 분자·분모는 묶지 않는다."""
    sizes = [c.size for c in chars]
    return (max(c.cy for c in chars) - min(c.cy for c in chars) <= 0.3 * max(sizes)
            and min(sizes) >= 0.9 * max(sizes))


SCRIPT_SHIFT = 0.15   # 작은 글자의 가운데가 본 글자 줄에서 글자 크기의 이만큼 넘게 위(아래)면 위(아래)첨자


def _script_join(chars: list[_Char], mid: float | None = None, gap: float = 0.25,
                 big: float | None = None) -> str | None:
    """분자·분모·본 줄의 글자를 왼쪽부터 잇되, 작은 글자는 위첨자 ^{ } 나 아래첨자 _{ } 로 감싼다. ('a²' → 'a^{2}')
    아래를 만나면 묶지 않도록 None 을 돌려준다. (틀리게 묶으면 학생에게 틀린 식이 들린다)
      - 본 글자(가장 큰 글자의 85% 이상)가 한 줄에 있지 않다 (두 줄 이상)
      - 작은 글자가 본 줄 높이에 있어 위첨자인지 아래첨자인지 가를 수 없다
      - 본 글자 없이 첨자 덩이가 셋 이상 이어지거나, 같은 종류가 다시 나온다 ('E_t^2_{,i}': 위아래로 겹쳐 쓴 E_{t,i}^2.
        그대로 이으면 겹아래첨자가 되어 t 가 빠진 채 읽혔다. 수치해석 15쪽)
    mid: 본 줄 가운데 높이 (없으면 본 글자 가운데의 가운데값). gap: 이 비율(글자 크기)보다 벌어지면 한 칸 띄운다.
    big: 본 글자 크기 (없으면 이 글자들 중 가장 큰 것). 분수 바로 뒤의 위첨자처럼 작은 글자만 있는 덩이를 잴 때 준다."""
    big = big or max(c.size for c in chars)
    base = [c for c in chars if c.size >= 0.85 * big]
    if base and max(c.cy for c in base) - min(c.cy for c in base) > 0.3 * big:
        return None
    if mid is None:
        if not base:
            return None
        mid = sorted(c.cy for c in base)[len(base) // 2]
    out, mode, prev, scripts = "", "base", None, []   # scripts: 본 글자 뒤로 이어진 첨자 덩이의 종류들
    for c in sorted(chars, key=lambda c: c.rect.x0):
        kind = "base"
        if c.size < 0.85 * big:
            shift = (mid - c.cy) / big
            if abs(shift) < SCRIPT_SHIFT:
                return None   # 작은 글자가 본 줄 높이에 있다: 첨자인지 아닌지 모름
            kind = "sup" if shift > 0 else "sub"
        if kind != mode:
            out += "}" if mode != "base" else ""
            out += {"sup": "^{", "sub": "_{", "base": ""}[kind]
            if kind == "base":
                scripts = []
            else:
                if kind in scripts or len(scripts) >= 2:
                    return None   # 겹쳐 쓴 첨자: 위아래 순서를 알 수 없다
                scripts.append(kind)
            mode = kind
        elif prev is not None and c.rect.x0 - prev.rect.x1 > gap * c.size and not out.endswith((" ", "{")):
            out += " "
        out += c.c
        prev = c
    return out + ("}" if mode != "base" else "")
