r"""PDF에서 페이지별 글, 표, 그림(그래프), 수식을 뽑아낸다.

그래프는 두 종류가 있다.
  1) 이미지로 붙여 넣은 그래프  → page.get_images()
  2) 선과 도형으로 그린 그래프(엑셀·파워포인트 차트 등) → page.cluster_drawings()
두 경우 모두 그 영역을 PNG로 잘라서 AI에게 보내고, 영역 안의 글자(축 이름·숫자)도 함께 뽑는다.

그림으로 보지 않고 거르는 것 (그림 하나마다 AI를 한 번 부르고, 스크린리더의 제목 이동도 그만큼 늘어나기 때문)
  - 쪽 크기에 비해 작은 것(아이콘·작은 로고)                         → MIN_SIZE
  - 몇 픽셀짜리 이미지를 크게 늘려 붙인 것(글자 효과·채우기 무늬)     → MIN_PIXELS
  - 문서의 절반 이상 쪽에 똑같이 되풀이되는 이미지(배경·로고·띠)      → _repeated_images()
  - 글자를 두른 테두리·바탕 상자(글상자, 인용 상자)                   → _is_text_box()
  - 그림자처럼 다른 그림과 많이 겹치는 조각은 한 그림으로 합친다.     → _overlaps()

find_tables()는 눈금선이 있는 차트도 표로 잡는다. 그래서 표 후보마다 _is_chart()로 한 번 더 본다.
  캡션이 '그림·Figure·차트'면 차트, '표·Table'이면 표. 캡션이 없으면 사선·곡선이 많거나 칸이 거의 비었는지 본다.
  차트로 판단한 영역은 표에서 빼고 그림(벡터)으로 넘긴다.

수식은 '글자로 뽑히는 수식'만 찾는다. ($\frac{a}{b}$ 같은 LaTeX, x² + y² = z² 같은 줄)
작게 위로 올라간 글자(위첨자)는 ^{ } 로, 작게 아래로 내려간 글자(아래첨자)는 _{ } 로 감싸서
x2 가 아니라 x^{2}, xi 가 아니라 x_{i} 로 읽히게 한다.
"""
from collections import defaultdict
from dataclasses import dataclass, field
import re
import pymupdf
from .math_describe import find_formulas

MIN_SIZE = 80          # 이보다 작은 그림(아이콘·로고)은 장식으로 보고 건너뜀 (pt 단위)
MIN_PIXELS = 10        # 가로나 세로가 이보다 적은 픽셀인 이미지는 늘려 붙인 무늬로 보고 건너뜀
REPEAT_MIN_PAGES = 3   # 같은 이미지가 이만큼 이상, 그리고
REPEAT_RATIO = 0.5     #   전체 쪽의 이 비율 이상에 나오면 배경·로고로 봄 (2~3쪽 다시 보여 주는 그림은 남김)
TEXT_BOX_TEXT = 0.2    # 영역에서 글자가 이 비율 이상을 차지하고
TEXT_BOX_GRAPHIC = 0.02  #   테두리·글자 말고 다른 도형이 이 비율 미만이면 글상자로 봄
CHART_EMPTY_CELLS = 0.25  # 표 후보 칸 중 글자가 든 칸이 이 비율 미만이면 차트로 봄

CAPTION_RE = re.compile(r"^\s*(그림|표|Figure|Fig\.|Table|차트|그래프)\s*\d+", re.I)
FIGURE_CAPTION_RE = re.compile(r"^\s*(그림|Figure|Fig\.|차트|그래프)\s*\d+", re.I)


@dataclass
class Table:
    rows: list[list[str]]
    caption: str = ""


@dataclass
class Figure:
    png: bytes
    bbox: tuple
    inner_text: list[str] = field(default_factory=list)  # 그림 영역 안의 글자 (축, 범례, 숫자)
    caption: str = ""
    kind: str = "image"   # image | vector


@dataclass
class Formula:
    latex: str         # 찾은 수식 원문 (LaTeX 또는 x² 같은 글자)
    source: str        # 수식이 들어 있던 줄 전체
    bbox: tuple = ()


@dataclass
class Page:
    number: int
    title: str
    text: str
    tables: list[Table] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    formulas: list[Formula] = field(default_factory=list)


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


def _inner_text(page, rect) -> list[str]:
    words = page.get_text("words", clip=rect)
    # 같은 줄(y가 비슷한) 단어를 묶어서 한 줄로
    lines: dict[int, list] = {}
    for w in words:
        lines.setdefault(round(w[3] / 4), []).append(w)
    out = []
    for k in sorted(lines):
        out.append(" ".join(w[4] for w in sorted(lines[k], key=lambda w: w[0])))
    return out


def _cell_text(page, cell) -> str:
    """표 한 칸의 글자를 단어 단위로 읽어 순서대로 잇는다. (글자 순서가 뒤섞이는 PDF 대비)"""
    if cell is None:
        return ""
    ws = page.get_text("words", clip=pymupdf.Rect(cell))
    ws.sort(key=lambda w: (round(w[3] / 3), w[0]))
    return " ".join(w[4] for w in ws)


def _render(page, rect) -> bytes:
    return page.get_pixmap(clip=rect, dpi=150).tobytes("png")


def _is_subscript(span, ref, horizontal: bool) -> bool:
    """아래첨자인지: 줄의 기준 글자(ref)보다 작고, 글자 바닥선이 눈에 띄게 아래에 있다.

    PyMuPDF는 위첨자만 표시해 준다(flags 1번 비트, TEXT_FONT_SUPERSCRIPT). 아래첨자 표시는 따로 없다.
    위첨자 판단(바닥선이 글자 크기의 10%보다 더 위)을 거꾸로 써서, 아래로 10%보다 더 내려간 작은 글자를 아래첨자로 본다.
    크기가 같은데 높이만 다른 글자는 줄 묶음이 어긋난 것일 수 있어 건드리지 않는다.
    """
    return (horizontal
            and span["size"] < 0.9 * ref["size"]
            and span["origin"][1] > ref["origin"][1] + 0.1 * span["size"])


def _lines_with_scripts(page) -> list[tuple[str, pymupdf.Rect]]:
    """페이지의 글을 줄 단위로 읽는다. 위첨자는 ^{ }, 아래첨자는 _{ } 로 감싼다. (x2 → x^{2}, xi → x_{i})"""
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = line["spans"]
            if not spans:
                continue
            ref = max(spans, key=lambda sp: sp["size"])   # 줄에서 가장 큰 글자가 기준
            horizontal = abs(line["dir"][0] - 1) < 1e-3 and abs(line["dir"][1]) < 1e-3
            parts = []
            for i, span in enumerate(spans):
                t = span["text"]
                if t.strip() and span["flags"] & pymupdf.TEXT_FONT_SUPERSCRIPT:
                    t = "^{" + t.strip() + "}"
                elif t.strip() and i > 0 and _is_subscript(span, ref, horizontal):
                    t = "_{" + t.strip() + "}"
                parts.append(t)
            text = "".join(parts).strip()
            if text:
                out.append((text, pymupdf.Rect(line["bbox"])))
    return out


def _formulas(page, skip_rects) -> list[Formula]:
    """표·그림 영역 밖의 줄에서 수식을 찾는다."""
    found, seen = [], set()
    for text, rect in _lines_with_scripts(page):
        if any(_overlaps(rect, r, 0.3) for r in skip_rects):
            continue
        for latex in find_formulas(text):
            if latex not in seen:
                seen.add(latex)
                found.append(Formula(latex=latex, source=text, bbox=tuple(rect)))
    return found


def _overlaps(a, b, ratio=0.5) -> bool:
    inter = a & b
    if inter.is_empty:
        return False
    return inter.get_area() > ratio * min(a.get_area(), b.get_area())


def _repeated_images(infos_per_page: list[list[dict]]) -> set:
    """문서의 많은 쪽에 똑같이 나오는 이미지(배경·로고·머리 띠)의 지문(digest) 모음."""
    pages_of = defaultdict(set)
    for pno, infos in enumerate(infos_per_page):
        for info in infos:
            pages_of[info["digest"]].add(pno)
    need = max(REPEAT_MIN_PAGES, REPEAT_RATIO * len(infos_per_page))
    return {d for d, pages in pages_of.items() if len(pages) >= need}


def _inside(drawings, rect, pad=3.0) -> list[dict]:
    box = rect + (-pad, -pad, pad, pad)
    return [d for d in drawings if box.contains(pymupdf.Rect(d["rect"]))]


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


def _is_chart(table, rect, caption: str, drawings) -> bool:
    """find_tables()가 잡은 표 후보가 사실은 차트인지."""
    if caption:   # 캡션이 있으면 캡션을 믿는다
        return bool(FIGURE_CAPTION_RE.match(caption))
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
    cells = [c for row in table.extract() for c in row]
    filled = sum(1 for c in cells if c and c.strip())
    return len(cells) >= 6 and filled < CHART_EMPTY_CELLS * len(cells)


def extract(pdf_path: str) -> list[Page]:
    doc = pymupdf.open(pdf_path)
    # 인라인 이미지(xref 0)는 예전처럼 보지 않는다. (실제 자료에서는 큰 그림을 덮는 반투명 조각들이었다)
    image_infos = [[i for i in page.get_image_info(hashes=True, xrefs=True) if i["xref"]] for page in doc]
    repeated = _repeated_images(image_infos)
    pages = []
    for page in doc:
        text = page.get_text("text").strip()
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        p = Page(number=page.number + 1, title=lines[0][:60] if lines else f"{page.number + 1}쪽", text=text)
        drawings = page.get_drawings()

        # ---- 표 (차트로 판단한 것은 빼서 그림으로 넘긴다) ----
        table_rects = []
        try:
            for t in page.find_tables().tables:
                rows = [[_cell_text(page, c) for c in r.cells] for r in t.rows]
                rows = [r for r in rows if any(r)]
                if len(rows) >= 2:
                    rect = pymupdf.Rect(t.bbox)
                    caption = _caption_near(page, rect)
                    if _is_chart(t, rect, caption, drawings):
                        continue
                    table_rects.append(rect)
                    p.tables.append(Table(rows=rows, caption=caption))
        except Exception:
            pass

        # ---- 그림 (이미지) ----
        fig_rects = []
        for info in image_infos[page.number]:
            rect = pymupdf.Rect(info["bbox"])
            if rect.width < MIN_SIZE or rect.height < MIN_SIZE:
                continue
            if min(info["width"], info["height"]) < MIN_PIXELS:   # 늘려 붙인 무늬
                continue
            if info["digest"] in repeated:                        # 배경·로고
                continue
            fig_rects.append((rect, "image"))

        # ---- 그림 (벡터로 그린 차트) ----
        try:
            for rect in page.cluster_drawings(drawings=drawings):
                if rect.width < MIN_SIZE or rect.height < MIN_SIZE:
                    continue
                if any(_overlaps(rect, t) for t in table_rects):   # 표 테두리는 제외
                    continue
                if rect.get_area() > 0.9 * page.rect.get_area():  # 페이지 전체 배경 제외
                    continue
                if _is_text_box(page, rect, drawings):           # 글상자 제외
                    continue
                fig_rects.append((rect, "vector"))
        except Exception:
            pass

        # 많이 겹치는 것은 하나만 남긴다. 이미지를 벡터보다 먼저 보고(사진 위에 그린 말풍선이 사진을 밀어내지 않게),
        # 같은 종류끼리는 큰 것부터 본다(그림자 + 사진처럼 큰 것이 작은 것을 감싸므로 잘라 낸 그림에 둘 다 들어간다).
        kept = []
        for rect, kind in sorted(fig_rects, key=lambda k: (k[1] != "image", -k[0].get_area())):
            if any(_overlaps(rect, k[0]) for k in kept):
                continue
            kept.append((rect, kind))
        for rect, kind in sorted(kept, key=lambda k: (k[0].y0, k[0].x0)):
            pad = rect + (-6, -6, 6, 6)
            p.figures.append(Figure(png=_render(page, pad), bbox=tuple(rect), kind=kind,
                                    inner_text=_inner_text(page, pad),
                                    caption=_caption_near(page, rect)))

        # ---- 수식 (표·그림 안의 글자는 제외) ----
        p.formulas = _formulas(page, table_rects + [k[0] for k in kept])
        pages.append(p)
    return pages
