"""수식 찾기: 수식편집기 분수 다시 묶기, 낱글자로 갈린 줄 모으기, 쪽의 수식·조각 모으기, 수식 이름, 깨진 글꼴 글자 알림.

전체 흐름과 판단 규칙은 pdf_extract.py 맨 위 설명에 있다.
"""
from collections import defaultdict
import itertools
import re
from typing import NamedTuple
import pymupdf
from ..math_describe import FUNC_NAMES, find_formulas, formula_fragment, has_math_signs
from .models import Formula
from .common import BULLET_ALIGN, BULLET_MARKS
from .geometry import _overlaps
from .formula_lines import Line, SCRIPT_SHIFT, _Char, _bullet_kind, _drawn_parens, _hangul, _join, _lines_with_scripts, _page_chars, _script_join


BAR_MAX_HEIGHT = 2.5   # 분수선으로 볼 가로 도형의 최대 두께 (pt)
REL_CHARS = "=≠≈≤≥<>"  # 다시 묶은 분수 식에 있어야 하는 관계 기호
CUT_START = "+-−×÷·/=≠≈≤≥<>:,;.)]}^_′"   # 이 글자로 시작하면 앞이 잘린 식
GLYPH_ROW_MIN = 3      # 글자가 하나씩 따로 줄로 뽑힌 것을 한 줄로 다시 모을 때, 이만큼 이상 모여야 한 줄로 본다
GLYPH_ROW_WORD = 12    #   모을 짧은 줄: 빈칸 없이 이 글자 수 이하 (낱글자, '57938708' 같은 숫자 덩어리)
GLYPH_ROW_SPACED = 4   #   또는 빈칸이 있어도 빈칸 아닌 글자가 이 수 이하 ('′ x', '2 =', '= ah')
OPEN_END = "+-−×÷·/=≠≈≅≃∝≤≥<>→⇒,(["   # 이 글자로 끝나면 뒤가 잘린 식


SENTENCE_WORD_MIN = 3   # 이 글자 수 이상 이어진 영어 낱말은 문장으로 본다 (dN, dt 같은 두 글자 변수는 식이다)
_SENTENCE_EDGE = re.compile(r"^(?:\s*[,;:]\s*|\s*(?:[A-Za-z]\.){2,}\s*,?\s*)+")   # 식 앞에 남은 ', ' ': ' 'i.e., '


def _sentence_word_chars(chars: list[_Char]) -> set[int]:
    """한 줄 글자 중 영어 문장 낱말을 이루는 글자의 id. 보통 알파벳(수학용 기울임 글자 말고)이 SENTENCE_WORD_MIN 글자 이상
    붙어 이어진 낱말이다. 함수·연산 이름(log, max, Var …)과 모두 대문자인 낱말(FAIL, MSE)은 식의 일부로 둔다."""
    out: set[int] = set()
    word: list[_Char] = []
    for c in sorted(chars, key=lambda c: c.rect.x0) + [None]:
        if c is not None and c.c.isascii() and c.c.isalpha() and (
                not word or c.rect.x0 - word[-1].rect.x1 <= 0.25 * c.size):
            word.append(c)
            continue
        text = "".join(w.c for w in word)
        if len(text) >= SENTENCE_WORD_MIN and text.lower() not in FUNC_NAMES and not text.isupper():
            out |= {id(w) for w in word}
        word = [c] if c is not None and c.c.isascii() and c.c.isalpha() else []
    return out


def _raw_fraction_text(items, size) -> str:
    """묶지 못한 분수 식을 '확인 필요'로 알릴 원문. 분수는 '분자/분모'로 쓰고 왼쪽부터 잇는다. ('V최대= a/b')
    items: (왼쪽 x, 오른쪽 x, 글자)"""
    out, prev = "", None
    for x0, x1, s in sorted(items, key=lambda t: t[0]):
        if prev is not None and x0 - prev > 0.25 * size:
            out += " "
        out += s
        prev = x1
    return out


def _editor_fractions(page, drawings, parens=(), raw=None) -> tuple[list[tuple[str, pymupdf.Rect]], list[tuple[str, pymupdf.Rect]]]:
    """수식편집기 분수를 다시 묶는다.
    → ([(\\frac 가 든 수식 한 줄, 그 식이 차지한 영역)], [(묶지 못한 분수 식의 원문, 그 근처 영역)])
    묶지 못한 것은 조용히 버리지 않도록 _formulas()가 '확인 필요' 조각으로 알린다.

    1) 분수선: 두께 BAR_MAX_HEIGHT 이하의 가로 도형. 바로 위 글자 한 줄이 분자, 바로 아래 글자 한 줄이 분모.
       분자·분모에 한글이 있으면 '말로 된 분수'(표 머리 등)라서 묶지 않는다.
    2) 본 줄: 분수선 높이(수식 축)에 가운데가 오는 글자들. 분수선에서 좌우로 글자 크기만큼 안 떨어진 것까지 잇는다.
    3) 묶지 않고 지금처럼 알리는 경우 (틀리게 묶을 수 있으므로)
       - 분자·분모에 첨자가 섞이거나 두 줄 이상이다
       - 식 영역 안에 분수선이 아닌 도형이 있다: 근호·절댓값 막대 같은 글자가 도형으로 그려져 글자로 뽑히지 않은 것
         (도형으로 그린 괄호류(parens, _drawn_parens: ( ) [ ] | | ⌈ ⌉ ⌊ ⌋)는 글자로 되살려 넣으므로 괜찮다)
       - 식 영역 근처에 묶지 못한 글자가 남는다: 첨자, 겹친 분수 등
       - 본 줄에 작은 글자(첨자)가 섞여 있다
    """
    bars = [d for d in drawings
            if d["rect"].height <= BAR_MAX_HEIGHT and 4 <= d["rect"].width <= 150
            and d["items"] and all(it[0] in ("l", "re") for it in d["items"])]
    if not bars:
        return [], []
    chars = [c for c in _page_chars(page, raw) if c.c.strip()]
    paren_rects = []
    for left, right, drect, marks in parens:   # 도형 괄호류 → 괄호 글자 (크기는 괄호 안 첫 글자를 따른다)
        inner = sorted((c for c in chars if left.x1 - 1 <= c.cx <= right.x0 + 1 and left.y0 <= c.cy <= left.y1),
                       key=lambda c: c.rect.x0)
        if inner:
            chars += [_Char(left, marks[0], inner[0].size), _Char(right, marks[1], inner[0].size)]
            paren_rects.append(drect)
    fracs = []   # (분수선 영역, 분자 글자, 분모 글자, 크기, 첨자가 섞이거나 두 줄 이상인지)
    for d in bars:
        r = d["rect"]
        axis = (r.y0 + r.y1) / 2
        inside = [c for c in chars if r.x0 - 1 <= c.cx <= r.x1 + 1]
        # 글자 가운데가 분수선에서 글자 크기의 0.4~1.3배 위·아래 (실제 수식편집기 분수는 0.7~0.8배, 본 줄 글자는 0.25배 안)
        num = [c for c in inside if 0.4 * c.size <= axis - c.cy <= 1.3 * c.size]
        den = [c for c in inside if 0.4 * c.size <= c.cy - axis <= 1.3 * c.size]
        if not num or not den:
            continue
        # 분자·분모의 작은 첨자(f(x_i)의 i)는 큰 글자 기준 1.3배 안까지 넣는다. (빠뜨리면 분모 첨자가 '남은 글자'가 된다)
        big = max(c.size for c in num + den)
        num = [c for c in inside if 0.4 * c.size <= axis - c.cy <= 1.3 * big]
        den = [c for c in inside if 0.4 * c.size <= c.cy - axis <= 1.3 * big]
        # 한 단계 첨자('a²', 'x_i')는 ^{ } _{ } 로 붙여 묶는다. 두 줄 이상이거나 첨자를 가를 수 없으면 묶지 않고 '확인 필요'로 알린다
        scripted = _script_join(num) is None or _script_join(den) is None
        if any(_hangul(c) for c in num + den):
            continue
        # 수식편집기 분수는 분자·분모가 분수선 가운데에 놓이고 분수선보다 넓지 않다.
        # (밑줄 친 글자 아래에 왼쪽 맞춤으로 놓인 다음 줄을 분모로 보지 않게)
        middle, size = (r.x0 + r.x1) / 2, max(c.size for c in num + den)
        if any(abs((min(c.rect.x0 for c in part) + max(c.rect.x1 for c in part)) / 2 - middle) > 0.3 * size
               or max(c.rect.x1 for c in part) - min(c.rect.x0 for c in part) > r.width + 0.5 * size
               for part in (num, den)):
            continue
        # 분자·분모 줄이 분수선 끝 너머로 이어지면 분수가 아니다: 밑줄 친 낱말('Force = m × a')과 그 아래 설명 줄
        if any(id(c) not in {id(q) for q in part} and abs(c.cy - sum(q.cy for q in part) / len(part)) <= 0.3 * size
               and (r.x0 - 0.5 * size < c.rect.x1 and c.cx < r.x0 - 1 or c.rect.x0 < r.x1 + 0.5 * size and c.cx > r.x1 + 1)
               for part in (num, den) for c in chars):
            continue
        fracs.append((r, num, den, max(c.size for c in num + den), scripted))
    used = {id(c) for _, num, den, *_ in fracs for c in num + den}
    out, missed, done = [], [], set()
    for k, (r, *_) in enumerate(fracs):
        if k in done:
            continue
        axis = (r.y0 + r.y1) / 2
        row_fracs = [i for i, f in enumerate(fracs) if abs((f[0].y0 + f[0].y1) / 2 - axis) <= 1.5]
        main = [c for c in chars if id(c) not in used and abs(c.cy - axis) <= 0.25 * c.size]
        # 본 줄의 한 단계 첨자: 본 글자보다 작고, 가운데가 수식 축에서 본 글자 크기의 SCRIPT_SHIFT~0.9배 위·아래 ('(X−𝔼[X])²')
        main_size = max((c.size for c in main if not _hangul(c)), default=0)
        main += [c for c in chars if id(c) not in used and c.size < 0.85 * main_size and c not in main
                 and SCRIPT_SHIFT * main_size <= abs(axis - c.cy) <= 0.9 * main_size]
        # 분수와 본 줄 글자를 왼쪽부터 늘어놓고, 첫 분수에서 좌우로 이어진 것만 한 식으로 본다.
        # 한글 글자와 영어 문장 낱말에서는 끊는다. ('따라서 확률 P = 1/6 이다' → 'P = 1/6',
        # 'Corollary: For any positive r, P(…) ≤ 1/r²' 의 앞 문장은 식에 넣지 않는다)
        words = _sentence_word_chars(main)
        items = sorted([(fracs[i][0].x0, fracs[i][0].x1, ("frac", i)) for i in row_fracs]
                       + [(c.rect.x0, c.rect.x1, ("stop" if _hangul(c) or id(c) in words else "char", c)) for c in main],
                       key=lambda t: t[0])
        start = next(j for j, t in enumerate(items) if t[2] == ("frac", k))
        size = max([fracs[i][3] for i in row_fracs] + [c.size for c in main])
        lo = hi = start
        while lo > 0 and items[lo - 1][2][0] != "stop" and items[lo][0] - items[lo - 1][1] <= size:
            lo -= 1
        while hi < len(items) - 1 and items[hi + 1][2][0] != "stop" and items[hi + 1][0] - items[hi][1] <= size:
            hi += 1
        run = items[lo:hi + 1]
        run_fracs = [t[2][1] for t in run if t[2][0] == "frac"]
        run_chars = [t[2][1] for t in run if t[2][0] == "char"]
        done.update(run_fracs)
        area = pymupdf.Rect()
        for i in run_fracs:
            for c in fracs[i][1] + fracs[i][2]:
                area |= c.rect
            area |= fracs[i][0]
        for c in run_chars:
            area |= c.rect
        near = area + (-size, -0.5 * size, size, 0.5 * size)
        mine = {id(c) for c in run_chars} | {id(c) for i in run_fracs for c in fracs[i][1] + fracs[i][2]}
        def prose(c):   # 식을 둘러싼 문장 글자(한글, 영어 낱말): 본 줄 높이에 본 줄 크기. (작거나 위아래로 붙은 한글은 V_최대 같은 첨자)
            return (_hangul(c) or id(c) in words) and c.size >= 0.85 * size and abs(c.cy - axis) <= 0.25 * c.size
        left = [c for c in chars if near.contains(pymupdf.Point(c.cx, c.cy)) and id(c) not in mine and not prose(c)]

        def miss():   # 묶지 않은 식의 원문: 분수와, 본 줄 높이(첨자 포함)에서 좌우로 이어진 글자(한글 문장 글자에서 끊음)
            items = [(fracs[i][0].x0, fracs[i][0].x1, _join(fracs[i][1]) + "/" + _join(fracs[i][2])) for i in run_fracs]
            x0, x1 = min(t[0] for t in items), max(t[1] for t in items)
            spot = pymupdf.Rect(area)   # 이 식이 차지한 글자 영역: 이 안에 거의 들어가는 줄은 따로 읽지 않는다
            pool = sorted((c for c in chars if id(c) not in used and abs(c.cy - axis) <= 0.6 * size and not prose(c)),
                          key=lambda c: c.rect.x0)
            picked, grew = set(), True
            while grew:   # 'V최대 = a/b': '최대' 자리 틈 때문에 본 줄 잇기에서 빠진 V 까지 모은다
                grew = False
                for c in pool:
                    if id(c) not in picked and x0 - size <= c.rect.x1 and c.rect.x0 <= x1 + size:
                        picked.add(id(c))
                        items.append((c.rect.x0, c.rect.x1, c.c))
                        spot |= c.rect
                        x0, x1, grew = min(x0, c.rect.x0), max(x1, c.rect.x1), True
            missed.append((_raw_fraction_text(items, size), spot))

        if any(fracs[i][4] for i in run_fracs):
            miss()
            continue   # 분자·분모에 첨자가 섞이거나 두 줄 이상 (한 줄로 이으면 x₁−x₀ 가 x1−x0 이 된다)
        # 본 글자 크기는 이 식에 묶인 글자로 잰다 (같은 높이의 다른 큰 글자로 재면 식의 보통 글자까지 '작은 글자'가 된다. 수치해석 21쪽)
        run_big = max((c.size for c in run_chars), default=0) or None
        if run_chars and _script_join(run_chars, mid=axis, big=run_big) is None:
            miss()
            continue   # 본 줄의 작은 글자가 첨자인지 가를 수 없음
        bar_rects = [fracs[i][0] for i in run_fracs]
        if any(d["rect"].intersects(area) and not d["rect"].contains(area)
               and not any(d["rect"] == b for b in bar_rects + paren_rects) for d in drawings):
            miss()
            continue   # 괄호·근호·절댓값 막대 같은 글자가 도형으로 그려져 있음 (식 전체를 감싼 바탕 상자만 괜찮다)
        if left:
            miss()
            continue   # 묶지 못한 글자가 근처에 남음 (첨자, 겹친 분수 등. 식을 둘러싼 한글 문장은 괜찮다)
        latex, prev, group = "", None, []

        pieces = []   # ("space"|"frac"|"chars", 값): 분수와, 그 사이 본 줄 글자 덩이
        def close():
            if group:
                pieces.append(("chars", list(group)))
                group.clear()
        for x0, x1, (kind, v) in run:   # 사이가 글자 크기의 0.15배보다 벌어진 곳만 띄운다
            if prev is not None and x0 - prev > 0.15 * size and (kind == "frac" or not group):
                close()
                pieces.append(("space", None))
            if kind == "frac":
                close()
                pieces.append(("frac", v))
            else:
                group.append(v)
            prev = x1
        close()
        # 본 줄 덩이의 첨자는 식 전체의 본 글자 크기로 잰다 (분수 바로 뒤의 위첨자 하나만 있는 덩이도 본 글자로 보지 않게)
        texts = [" " if kind == "space" else
                 "\\frac{" + _script_join(fracs[v][1]) + "}{" + _script_join(fracs[v][2]) + "}" if kind == "frac" else
                 _script_join(v, mid=axis, gap=0.15, big=run_big) for kind, v in pieces]
        if None in texts:
            miss()
            continue   # 덩이 하나의 첨자를 가를 수 없음 (겹쳐 쓴 첨자 등)
        latex = "".join(texts)
        # 문장에서 끊고 남은 앞뒤 문장 부호와 약어 조각(', i.e., 𝔼[X] = …', ': P(…) ≤ 2/3', '… = n/(n−k+1) ,')은 뗀다
        latex = _SENTENCE_EDGE.sub("", latex).rstrip(" ,;:")
        out.append((latex, area))
    return out, missed


class _GlyphRow(NamedTuple):
    line: Line
    sure: bool          # False 면 수식으로 읽지 않고 '확인 필요' 조각으로 알린다
    members: set        # 이 줄로 모은 원래 줄들의 영역 (tuple). 줄 단위 찾기에서 건너뛴다


def _crosses(d_rect, rect) -> bool:
    """도형이 영역에 걸치는지. (두께 0 인 가로선도 본다) 영역 전체를 감싼 바탕 상자는 걸친 것으로 보지 않는다."""
    if d_rect.contains(rect):
        return False
    return (d_rect.x0 <= rect.x1 and rect.x0 <= d_rect.x1 and d_rect.y0 <= rect.y1 and rect.y0 <= d_rect.y1)


def _nested_subscripts(glyphs, kinds) -> list[bool]:
    """첨자 안의 아래첨자인 글자. 같은 첨자 덩이(이어진 같은 종류 첨자) 안에서 덩이의 큰 글자보다 작고(0.9배 미만)
    그 글자들보다 눈에 띄게 아래에 있으면(크기의 0.1배 넘게) 첨자의 아래첨자다. 덩이의 첫 글자는 아니다.
    (수치해석 4쪽 e^{−x_i}: 'i'가 위첨자 '−x'보다 작고 낮은데, 예전에는 같은 위첨자로 묶여 'e^{−xi}'가 되고
    '마이너스 x i 제곱'으로 읽혀 아래첨자가 사라졌다)"""
    out = [False] * len(glyphs)
    k = 0
    while k < len(glyphs):
        if kinds[k] is None:
            k += 1
            continue
        j = k
        while j < len(glyphs) and kinds[j] == kinds[k]:
            j += 1
        top = max(c.size for c in glyphs[k:j])
        big = sorted(c.cy for c in glyphs[k:j] if c.size >= 0.9 * top)
        big_cy = big[len(big) // 2]
        for m in range(k + 1, j):
            c = glyphs[m]
            out[m] = c.size < 0.9 * top and c.cy > big_cy + 0.1 * c.size
        k = j
    return out


def _glyph_rows(page, avoid, drawings=(), skip_rects=(), raw=None) -> list[_GlyphRow]:
    """글자가 하나씩(또는 숫자 덩어리로) 따로 줄로 뽑힌 식을 위치로 다시 한 줄로 모은다. (수치해석 6장 대부분의 쪽)
    수식 그림을 글자 종류별로(괄호 전부, '1' 전부 …) 오른쪽부터 써 넣은 PDF는 PyMuPDF가 글자마다 줄을 새로 열어서,
    줄 단위로는 수식을 찾지 못하고 식이 아무 말 없이 빠진다.

    1) 모을 글자: 빈칸 없이 GLYPH_ROW_WORD 글자 이하이거나(낱글자, '57938708' 같은 숫자 덩어리), 빈칸이 있어도
       글자가 GLYPH_ROW_SPACED 개 이하인('′ x', '2 =') 짧은 줄의 글자. 한글이 든 줄과 표·그림 안 글자는 넣지 않는다.
    2) 잇기: 좌우 틈이 글자 크기 이하이고, 높이가 맞는 것끼리. 같은 크기면 가운데 높이 차이가 크기의 0.25배 이하,
       크기가 다르면(첨자) 큰 글자의 0.6배 이하. (분자·분모처럼 0.65배쯤 떨어진 줄은 본 줄에 섞지 않는다)
       글자를 높이 칸으로 나눠 이웃 칸끼리만 견준다. (글자가 수천 개인 쪽도 오래 걸리지 않게)
    3) 원래 줄 둘 이상을 이었고 글자가 GLYPH_ROW_MIN 개 이상인 것만 한 줄로 본다. 기준 크기는 그 크기의 글자가
       둘 이상인 가장 큰 크기다(큰 ∑ 하나는 기준이 아니다). 기준의 0.85배보다 작으면 첨자, 가운데가 기준 글자들보다
       아래면 아래첨자. (_lines_with_scripts 처럼 크기와 높이로 가른다)
    4) avoid(분수 모양 영역)에 한 글자라도 들어간 줄은 버린다. 분수 쪽에서 묶거나 '확인 필요'로 알린다.
    5) 수식으로 읽지 않고 '확인 필요'로 알리는 줄 (틀리게 읽을 수 있으므로)
       - 도형이 걸친다: 근호·절댓값 막대가 도형으로 그려져 그 글자가 빠졌다
       - 바로 위아래(기준 크기의 0.6배 안)에 얇은 가로 도형이 있다: 분수로 알아보지 못한 분수
         (분수선이 아주 긴 것)의 분자·분모다 (수치해석 22·23쪽)
       - 끝이 연산·관계 기호이거나(OPEN_END) 시작이 잘린 모양이다(CUT_START, 첨자로 시작): 앞이나 뒤가 잘렸다
       - 위첨자와 아래첨자가 겹쳐 쌓였다: 이어 쓰면 어느 것이 어디에 붙는지 알 수 없다
       - 기준보다 1.2배 넘게 큰 글자(큰 ∑·∫·괄호)가 있다: 범위(첨자)가 어디에 붙는지 알 수 없다
       - 같은 높이에 모으지 않은 글자(한글이 없는 보통 줄의 글자)가 바로 붙어 있다: 식의 일부만 모였다 ('x = 4' + '+ 3y = 10')
    6) 같은 높이에 한글 글자가 바로 붙어 있으면 낱말마다 줄이 갈린 문장의 일부다. 수식으로 보이지 않으면
       다시 모으지 않고 원래 줄 그대로 둔다. ('면적: 3 m × 3 m' 의 기호 조각을 '확인 필요'로 알리지 않게)
    줄 첫 글자가 글머리표 기호('√' '-')만 따로 뽑힌 줄이면 split_mark 를 켠다. (_formulas 가 글머리표 규칙을 똑같이 쓴다)
    """
    chars, hangul, others = [], [], []   # 모을 글자 (글자, 원래 줄 영역, 원래 줄 글자 수) / 한글 / 모으지 않을 글자
    for block in (page.get_text("rawdict") if raw is None else raw)["blocks"]:
        for line in block.get("lines", []):
            if abs(line["dir"][0] - 1) > 1e-3 or abs(line["dir"][1]) > 1e-3:
                continue
            got = [_Char(pymupdf.Rect(ch["bbox"]), ch["c"], sp["size"]) for sp in line["spans"] for ch in sp["chars"]]
            got = [c for c in got if not any(r.contains(pymupdf.Point(c.cx, c.cy)) for r in skip_rects)]
            hangul += [c for c in got if _hangul(c)]
            text = "".join(c.c for c in got).strip()
            glyphs = sum(1 for ch in text if not ch.isspace())
            short = glyphs <= GLYPH_ROW_SPACED or (glyphs <= GLYPH_ROW_WORD and not any(ch.isspace() for ch in text))
            if text and short and not any(_hangul(c) for c in got):
                key = tuple(pymupdf.Rect(line["bbox"]))
                chars += [(c, key, glyphs) for c in got if c.c.strip()]
            elif not any(_hangul(c) for c in got):   # 한글 문장 줄 옆의 식은 아래 6) 규칙으로 따로 본다
                others += [c for c in got if c.c.strip()]
    if len(chars) < GLYPH_ROW_MIN:
        return []
    group = list(range(len(chars)))

    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i

    def same_row(a, b):
        big, small = max(a.size, b.size), min(a.size, b.size)
        limit = 0.25 * big if small >= 0.85 * big else 0.6 * big
        return abs(a.cy - b.cy) <= limit and b.rect.x0 - a.rect.x1 <= big and a.rect.x0 - b.rect.x1 <= big

    # 높이 칸: 이을 수 있는 두 글자의 높이 차이(큰 글자의 0.6배)보다 칸이 높으므로, 이웃한 두 칸만 함께 보면 된다
    cell = 0.6 * max(c.size for c, _, _ in chars) + 1e-6
    cells = defaultdict(list)
    for i, (c, _, _) in enumerate(chars):
        cells[int(c.cy // cell)].append(i)
    for k, here in cells.items():
        near = sorted(here + cells.get(k + 1, []), key=lambda i: chars[i][0].rect.x0)
        widest = max(chars[i][0].size for i in near)
        for n, i in enumerate(near):
            a = chars[i][0]
            for j in near[n + 1:]:
                b = chars[j][0]
                if b.rect.x0 > a.rect.x1 + widest:
                    break   # x0 순으로 늘어놓았으므로 뒤는 더 멀다
                if same_row(a, b):
                    group[root(j)] = root(i)
    rows = defaultdict(list)
    for i, t in enumerate(chars):
        rows[root(i)].append(t)
    out = []
    for row in rows.values():
        members = {key for _, key, _ in row}
        row.sort(key=lambda t: t[0].rect.x0)
        glyphs = [c for c, _, _ in row]
        if len(members) < 2 or len(glyphs) < GLYPH_ROW_MIN:
            continue
        if any(a.contains(pymupdf.Point(c.cx, c.cy)) for c in glyphs for a in avoid):
            continue
        # 기준 크기: 그 크기(0.85~1.2배)의 글자가 둘 이상인 가장 큰 크기. 큰 ∑ 하나는 기준이 되지 않고,
        # 첨자 글자가 본 글자보다 많은 줄('ε_{t,i+1} ∝ ε_{t,i}')도 본 글자 크기가 기준이 된다
        base_size = next((z for z in sorted({c.size for c in glyphs}, reverse=True)
                          if sum(0.85 * z <= c.size <= 1.2 * z for c in glyphs) >= 2), max(c.size for c in glyphs))
        base = sorted(c.cy for c in glyphs if 0.85 * base_size <= c.size <= 1.2 * base_size)
        base_cy = base[len(base) // 2]
        kinds = [("_" if c.cy > base_cy else "^") if c.size < 0.85 * base_size else None for c in glyphs]
        nested = _nested_subscripts(glyphs, kinds)
        text, open_kind, open_nested, prev = "", None, False, None
        for c, kind, sub in zip(glyphs, kinds, nested):
            gap = prev is not None and c.rect.x0 - prev.rect.x1 > 0.2 * c.size
            if kind != open_kind:
                text += "}" if open_nested else ""
                text += "}" if open_kind else ""
                text += " " if gap else ""
                text += (kind + "{") if kind else ""
                open_kind, open_nested = kind, False
            elif gap:
                text += " "
            if sub != open_nested:   # 첨자 안의 아래첨자 (e^{−x_i} 의 i)
                text += "_{" if sub else "}"
                open_nested = sub
            text += c.c
            prev = c
        text += "}" if open_nested else ""
        text += "}" if open_kind else ""
        rect = pymupdf.Rect()
        for c in glyphs:
            rect |= c.rect

        def beside(c):   # 같은 높이에서 이 줄 좌우로 기준 크기 안에 붙은 글자
            return (abs(c.cy - base_cy) <= 0.5 * base_size
                    and rect.x0 - base_size <= c.rect.x1 and c.rect.x0 <= rect.x1 + base_size)

        # 같은 높이에 한글 글자가 바로 붙어 있으면 낱말마다 줄이 갈린 문장의 일부다 (곤충생태학 10쪽 '면적: 3 m × 3 m')
        if any(beside(h) for h in hangul) and not find_formulas(text):
            continue   # 수식이 아니면 다시 모으지 않는다 (원래 줄 그대로 줄 단위로 찾는다)
        scripts = [(c, k) for c, k in zip(glyphs, kinds) if k]
        stacked = any(ka != kb and a.rect.x0 < b.rect.x1 - 0.5 and b.rect.x0 < a.rect.x1 - 0.5
                      for (a, ka), (b, kb) in itertools.combinations(scripts, 2))
        reach = rect + (0, -0.6 * base_size, 0, 0.6 * base_size)   # 바로 위아래의 분수선(길어서 분수로 못 알아본 것)까지 본다
        sure = (not stacked and text.rstrip()[-1] not in OPEN_END and text.lstrip()[0] not in CUT_START
                and max(c.size for c in glyphs) <= 1.2 * base_size
                and not any(beside(c) for c in others)
                and not any(_crosses(d["rect"], rect)
                            or (d["rect"].height <= BAR_MAX_HEIGHT and _crosses(d["rect"], reach)) for d in drawings))
        mark_alone = glyphs[0].c in BULLET_MARKS and row[0][2] == 1   # 글머리표 기호만 따로 한 줄로 뽑힌 것
        out.append(_GlyphRow(Line(text, rect, mark_alone), sure, members))
    return out


def _line_formulas(line: Line, context: list[Line]) -> tuple[str | None, str, list[str]]:
    """줄 하나에서 수식을 찾는다. 줄 앞 글머리표('-'·'√')는 _bullet_kind 로 가려 떼고 찾는다.
    → (글머리표 판단, 글머리표를 뗀 본문, 찾은 수식들)"""
    kind = _bullet_kind(line, context)
    body = line.text[1:].lstrip() if kind == "bullet" else line.text   # 원문(source)은 그대로 둔다
    latexes = find_formulas(body)
    if kind == "bullet" and not latexes and find_formulas(line.text) and has_math_signs(body):
        # 글머리표를 떼서 수식이 사라지면 안 된다. ('√ A + B') 단, 기호가 없는 낱말('√ IoT')은 수식이 아니다
        latexes = [body]
    return kind, body, latexes


def _formulas(page, skip_rects, drawings=(), raw=None) -> tuple[list[Formula], list[str], list[str]]:
    """표·그림 영역 밖의 줄에서 수식을 찾는다. 수식처럼 보이지만 잘린 조각과,
    줄 앞 '-'·'√'를 기호로 읽었지만 글머리표일 수도 있는 줄은 따로 모은다.
    수식편집기 분수를 다시 묶은 식은 그 식을 이루던 줄들 대신 넣는다.
    분수 모양인데 묶지 못한 식(관계 기호가 있는 것)은 그 식을 이루던 줄들을 따로 읽지 않고, 식 전체 원문을 조각으로 알린다.
    (작은 한글 첨자가 붙은 'V_최대 = a/b'가 아무 말 없이 빠지던 것, 분자만 'f(x_i)'로 읽히던 것)
    글자가 하나씩 따로 줄로 뽑힌 식은 _glyph_rows()로 다시 한 줄로 모아 찾는다."""
    found, seen, fragments, unsure = [], set(), [], []
    parens = _drawn_parens(drawings)
    # 쪽의 글자 정보는 한 번만 읽어 나눠 쓴다 (읽기가 수식 찾기 시간의 대부분이다. 줄 읽기가 조각에 덧붙이는 "text" 말고는 고치지 않는다)
    raw = page.get_text("rawdict") if raw is None else raw
    lines = _lines_with_scripts(page, parens, raw)
    rebuilt, continued = [], []
    fraction_shapes, missed = _editor_fractions(page, drawings, parens, raw)
    for latex, area in fraction_shapes:
        if any(_overlaps(area, r, 0.3) for r in skip_rects):
            continue
        latex = latex.lstrip("•●◦▪■▶►").lstrip()   # 동그라미·네모 글머리표는 수식 기호가 아니다 (곤충생태학 31쪽 '• ΔN/Δt')
        if latex[:1] in BULLET_MARKS:   # 식 앞의 '-'·'√'가 그 자리 줄의 글머리표면 뗀다 (곤충생태학 33쪽 '- ΔN/Δt = …')
            mark_line = next((l for l in lines if l.text[:1] == latex[0] and abs(l.rect.x0 - area.x0) <= BULLET_ALIGN
                              and l.rect.y0 < area.y1 and area.y0 < l.rect.y1), None)
            if mark_line is not None and _bullet_kind(mark_line, lines) == "bullet":
                latex = latex[1:].lstrip()
        # 긴 식의 가운데만 묶인 것('+ f″(ξ)/2! E')은 쓰지 않는다: 관계 기호가 있고 앞이 잘리지 않은 식만
        if any(c in latex for c in REL_CHARS) and latex[0] not in CUT_START:
            rebuilt.append((latex, area))
        elif any(c in latex for c in REL_CHARS) and latex.lstrip()[:1] in REL_CHARS:
            # 앞 줄에서 이어지는 줄('≤ n²/n² + … ≤ 2n²'): 따로 수식으로 읽지 않고 조각으로 알린다.
            # (그냥 두면 그 자리의 쪼개진 줄 'n^{2}^{+}' 들이 하나씩 수식으로 읽혔다)
            continued.append((latex, area))
    # 글자가 하나씩 따로 줄로 뽑힌 식은 다시 한 줄로 모은다 (글자 두 개 이하짜리 줄은 줄 단위로는 찾지 못한다)
    glyph_rows = [g for g in _glyph_rows(page, [area for _, area in fraction_shapes] + [area for _, area in missed],
                                         drawings, skip_rects, raw)
                  if not any(_overlaps(g.line.rect, r, 0.3) for r in skip_rects)]
    merged = set().union(*(g.members for g in glyph_rows))
    # 묶지 못한 분수 식 중 알릴 것: 표·그림 밖이고 관계 기호가 있는 것. (관계 기호가 없으면 다시 묶을 때도 쓰지 않는
    # 긴 식의 가운데 조각이거나, 밑줄 위아래 낱말 같은 수식이 아닌 글이다)
    missed = [(raw, area) for raw, area in missed
              if any(c in REL_CHARS for c in raw) and not any(_overlaps(area, r, 0.3) for r in skip_rects)]
    missed += continued
    emitted = set()

    def add(latex, source, rect):
        if latex not in seen:
            seen.add(latex)
            found.append(Formula(latex=latex, source=source, bbox=tuple(rect)))

    def mostly_in(rect, area):
        """줄이 다시 묶은(또는 묶지 못한) 분수 식의 자리에 드는지: 절반 넘게 안에 있거나,
        같은 줄 높이(줄 높이의 절반 넘게 겹침)에서 식 자리와 겹친다. 뒤쪽은 식 앞에 문장이 붙은 줄
        ('Corollary: For any positive r, P(|X − 𝔼[X]|')이 식의 앞부분만 따로 수식으로 읽히지 않게 하려는 것이다."""
        inter = rect & area
        if inter.is_empty:
            return False
        return inter.get_area() >= 0.5 * rect.get_area() or inter.height >= 0.5 * rect.height

    for line in lines:
        text, rect = line.text, line.rect
        if any(_overlaps(rect, r, 0.3) for r in skip_rects):
            continue
        part_of = [k for k, (_, area) in enumerate(rebuilt) if mostly_in(rect, area)]
        if part_of:   # 다시 묶은 분수 식의 조각인 줄: 처음 만난 자리에 묶은 식을 넣는다
            for k in part_of:
                if k not in emitted:
                    emitted.add(k)
                    add(rebuilt[k][0], rebuilt[k][0], rebuilt[k][1])
            continue
        if any(mostly_in(rect, area) for _, area in missed):
            continue   # 묶지 못한 분수 식의 조각인 줄: 따로 읽지 않는다 (분자만 'f(x_i)'로 읽으면 틀린 읽기). 식 전체를 아래에서 알린다
        if tuple(rect) in merged:
            continue   # 다시 모은 줄에 들어간 짧은 줄('x_{i}', '57938708'): 모은 줄 쪽에서 찾는다
        kind, body, latexes = _line_formulas(line, lines)
        for latex in latexes:
            add(latex, text, rect)
        if kind == "unsure" and latexes and text not in unsure:
            unsure.append(text)
        if not latexes and formula_fragment(body) and body not in fragments:
            fragments.append(body)
    # 다시 모은 줄: 글머리표 규칙도 똑같이 쓴다 ('√' 기호만 따로 뽑힌 '√ IoT' 목록). 목록인지는 모은 줄과 남은 줄을 함께 보고 가린다
    context = [l for l in lines if tuple(l.rect) not in merged] + [g.line for g in glyph_rows]
    for line, sure, _ in glyph_rows:
        kind, body, latexes = _line_formulas(line, context)
        if sure:
            for latex in latexes:
                add(latex, line.text, line.rect)
            if kind == "unsure" and latexes and line.text not in unsure:
                unsure.append(line.text)
        if ((latexes and not sure) or (not latexes and formula_fragment(body))) and line.text not in fragments:
            fragments.append(line.text)   # 도형이 걸치거나 잘렸거나 첨자가 겹친 식, 잘린 조각: '확인 필요'
    for k, (latex, area) in enumerate(rebuilt):
        if k not in emitted:
            add(latex, latex, area)
    for raw, _ in missed:   # 묶지 못한 분수 식: 원문 전체를 조각으로 알린다
        if raw not in fragments:
            fragments.append(raw)
    return found, fragments, unsure


FORMULA_LABEL_MAX = 30    # 수식 이름으로 볼 글줄의 최대 길이 (띄어쓰기 빼고). 긴 문장은 이름이 아니다
FORMULA_LABEL_GAP = 1.0   # 이름 줄 아래 끝과 수식 위 끝 사이가 이름 글자 높이의 이만큼 안이어야 한다
FORMULA_LABEL_SIDE = 40   # 이름 줄이 수식보다 이만큼(pt) 넘게 왼쪽·오른쪽으로 비껴 있으면 이름으로 보지 않는다
_SENTENCE_END = ("다", "요", ".", "?", "!", "。", "음", "함", "임", "됨", "보자", "성립", "같이")
# 식을 가리키는 앞말이 든 줄 ('다음과 같이', '아래 식에서 n은 …')은 이름이 아니라 식을 소개하는 문장이다
_POINTER = re.compile(r"다음|아래|위의?\s*식")
# 이어지는 말로 끝나는 줄('다음과 같이 정의하면', '공식은')은 이름이 아니라 식으로 이어지는 문장의 앞부분이다
_LEAD_IN_END = ("면", "은", "는", "해서", "어서", "아서", "여서", "위해", "하고", "하며", "하여", ",", "，")
# 조사로 시작하는 줄('는 나이', '이면 → 오차 ↓')은 앞의 수식 기호가 빠진 문장 조각이다
_JOSA_START = re.compile(r"^(?:는|은|이|가|을|를|의|에|로|으로|이면|면|와|과|란|이란)(?:\s|$|[→,])")
_NOT_LABEL_WORDS = {"또는", "그리고", "즉", "따라서", "단", "풀이", "예", "예시", "여기서", "이때", "그러면", "증명"}
_LABEL_MATH = re.compile(r"[=<>≤≥≈≠→←↑↓⇒⇔∝±×÷√∑∫∂∞𝐀-𝟿]")


def _bullet_start(text: str) -> bool:
    """줄 앞이 글머리표인지. PowerPoint 장식 글머리표는 글꼴 전용 자리('')나 Wingdings 글자('Ø', '§')로 뽑힌다."""
    c = text[:1]
    return bool(c) and (c in "-–•·▪●◦*Ø§➢➤✓✔■□◆◇○" or "\ue000" <= c <= "\uf8ff")


def _formula_labels(formulas: list[Formula], lines, title: str, skip_rects=()) -> None:
    """수식 바로 위에 붙어 있는 짧은 글줄을 그 수식의 이름(label)으로 붙인다. (formulas 를 고친다)
    강의자료는 수식 위에 '버블 정렬의 비교 횟수', '도함수의 정의'처럼 무엇의 식인지 적는다.
    이것이 빠지면 학생은 기호 읽기만 듣고 그 식이 무엇인지 모른다. (NVDA 테스트 2026-11-26 문제 1)
    lines 는 눈에 보이는 줄로 이은 쪽의 글자 줄(_dict_lines)이다.

    이름으로 보는 줄: 수식 바로 위(이름 글자 높이만큼 안)에 있고, 수식과 가로로 겹치거나 FORMULA_LABEL_SIDE 안에 있으며,
    짧고(FORMULA_LABEL_MAX 자 이하), 그 자체가 수식이 아니고, 쪽 제목이 아닌 줄.
    문장('…이다.'), 식으로 이어지는 앞말('다음과 같이 정의하면'), 조사로 시작하는 조각('는 나이'), 글머리표 줄,
    수식 기호가 섞인 줄('이면 → 오차 ↓'), '또는'·'풀이' 같은 이음말은 이름으로 보지 않는다.
    줄 하나는 가장 가까운 수식 하나에만 붙인다. (이름 줄과 수식 사이에 다른 수식이 있으면 붙이지 않는다)"""
    if not formulas or not lines:
        return
    rects = [pymupdf.Rect(f.bbox) if f.bbox else None for f in formulas]
    used = set()
    for k in sorted(range(len(formulas)), key=lambda i: rects[i].y0 if rects[i] is not None else 0):
        r = rects[k]
        if r is None or r.is_empty:
            continue
        best = None
        for j, (text, lr, _) in enumerate(lines):
            text = text.strip()
            short = len(re.sub(r"\s", "", text))
            bare = text.rstrip(":：)").strip()
            if (j in used or not text or short > FORMULA_LABEL_MAX or text == title
                    or not re.search(r"[가-힣]{2}|[A-Za-z]{3}", text) or bare.endswith(_SENTENCE_END + _LEAD_IN_END)
                    or bare in _NOT_LABEL_WORDS or _bullet_start(text) or _JOSA_START.match(text) or _POINTER.search(text)
                    or _LABEL_MATH.search(text) or find_formulas(text)
                    or any(_overlaps(lr, o, 0.3) for o in skip_rects)):
                continue
            if not (lr.y0 < r.y0 and (lr.y0 + lr.y1) / 2 < r.y0 + 0.4 * r.height):
                continue   # 수식 위에 있어야 한다
            if r.y0 - lr.y1 > FORMULA_LABEL_GAP * lr.height:
                continue   # 수식과 떨어져 있다
            if max(lr.x0 - r.x1, r.x0 - lr.x1) > FORMULA_LABEL_SIDE:
                continue   # 옆으로 비껴 있다
            if any(o is not None and o is not r and lr.y1 <= o.y0 + 0.4 * o.height and o.y1 <= r.y0 + 0.4 * r.height
                   and o.y0 > lr.y0 for o in rects):
                continue   # 이름 줄과 이 수식 사이에 다른 수식이 있다
            if best is None or lr.y1 > lines[best][1].y1:
                best = j
        if best is not None:
            used.add(best)
            formulas[k].label = lines[best][0].strip().rstrip(":：").strip()


BROKEN_GLYPH_MIN = 2   # 같은 글자가 서로 다른 모양으로 이만큼 이상 이어지면 글자표가 잘못된 것으로 본다


def _broken_glyphs(page, raw=None) -> list[str]:
    """PDF 글꼴의 글자표(ToUnicode)가 잘못되어, 서로 다른 모양(글리프)이 같은 글자로 뽑힌 덩이를 찾는다. → ['𝑉𝑉𝑉', …]

    PowerPoint 수식(Cambria Math)에서 'Var'가 '𝑉𝑉𝑉', 'Cov'가 '𝐶𝐶𝐶', 'Bin'이 '𝐵𝐵𝐵'로 뽑혔다.
    글자 모양 번호는 셋 다 다른데 글자표가 모두 첫 글자로 적혀 있어서, 원래 글자가 무엇인지는 알 수 없다.
    그래서 고치지 않고(지어내지 않고) 찾아서 알리기만 한다. 같은 글자가 같은 모양으로 이어진 것('𝑥𝑥', 'll')은 정상이다.
    영어·수학용 글자만, 한 글꼴 조각(span) 안에서만 본다. (굵은 l 옆의 보통 l 처럼 글꼴이 다르면 모양 번호도 다르다.
    아랍 문자처럼 자리에 따라 모양이 바뀌는 글자는 정상적으로도 이렇게 보인다)
    raw: 이미 읽은 page.get_text("rawdict") (쪽 글자 읽기를 두 번 하지 않게)"""
    # 1) 같은 글자가 이어진 덩이 후보 (rawdict 만으로). 없으면 글자 모양 번호를 읽지 않는다 (대부분의 쪽)
    runs = []
    for block in (page.get_text("rawdict") if raw is None else raw)["blocks"]:
        for line in block.get("lines", []):
            for sp in line["spans"]:
                run = []
                for ch in list(sp["chars"]) + [None]:
                    if ch is not None and run and ch["c"] == run[-1]["c"]:
                        run.append(ch)
                        continue
                    if len(run) >= BROKEN_GLYPH_MIN and _latin_or_math(run[0]["c"]):
                        runs.append(run)
                    run = [ch] if ch is not None else []
    if not runs:
        return []
    # 2) 글자 모양 번호는 get_texttrace 에만 있다. 거기서는 글자 조각이 다르게 나뉘고 글자도 다르게 뽑힐 수 있어서,
    #    우리가 실제로 뽑는 글(rawdict)을 기준으로 보고 모양 번호만 글자 자리(origin)로 맞춰 가져온다
    gid = {}
    for span in page.get_texttrace():
        for c in span.get("chars", ()):
            gid[(round(c[2][0], 1), round(c[2][1], 1))] = c[1]
    out = []
    for run in runs:
        glyphs = [gid.get((round(ch["origin"][0], 1), round(ch["origin"][1], 1))) for ch in run]
        text = run[0]["c"] * len(run)
        if None not in glyphs and len(set(glyphs)) == len(glyphs) and text not in out:
            out.append(text)
    return out


def _latin_or_math(ch: str) -> bool:
    return ch.isalpha() and (ch.isascii() or "\U0001D400" <= ch <= "\U0001D7FF")
