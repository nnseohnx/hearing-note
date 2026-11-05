"""PDF에서 페이지별 글, 표, 그림(그래프)을 뽑아낸다.  [담당: 임유정]

그래프는 두 종류가 있다.
  1) 이미지로 붙여 넣은 그래프  → page.get_images()
  2) 선과 도형으로 그린 그래프(엑셀·파워포인트 차트 등) → page.cluster_drawings()
두 경우 모두 그 영역을 PNG로 잘라서 AI에게 보내고, 영역 안의 글자(축 이름·숫자)도 함께 뽑는다.
"""
from dataclasses import dataclass, field
import re
import pymupdf

MIN_SIZE = 80          # 이보다 작은 그림(아이콘·로고)은 장식으로 보고 건너뜀 (pt 단위)
CAPTION_RE = re.compile(r"^\s*(그림|표|Figure|Fig\.|Table|차트|그래프)\s*\d+", re.I)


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
class Page:
    number: int
    title: str
    text: str
    tables: list[Table] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)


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


def _overlaps(a, b, ratio=0.5) -> bool:
    inter = a & b
    if inter.is_empty:
        return False
    return inter.get_area() > ratio * min(a.get_area(), b.get_area())


def extract(pdf_path: str) -> list[Page]:
    doc = pymupdf.open(pdf_path)
    pages = []
    for page in doc:
        text = page.get_text("text").strip()
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        p = Page(number=page.number + 1, title=lines[0][:60] if lines else f"{page.number + 1}쪽", text=text)

        # ---- 표 ----
        table_rects = []
        try:
            for t in page.find_tables().tables:
                rows = [[_cell_text(page, c) for c in r.cells] for r in t.rows]
                rows = [r for r in rows if any(r)]
                if len(rows) >= 2:
                    rect = pymupdf.Rect(t.bbox)
                    table_rects.append(rect)
                    p.tables.append(Table(rows=rows, caption=_caption_near(page, rect)))
        except Exception:
            pass

        # ---- 그림 (이미지) ----
        fig_rects = []
        for img in page.get_images(full=True):
            for rect in page.get_image_rects(img[0]):
                if rect.width < MIN_SIZE or rect.height < MIN_SIZE:
                    continue
                fig_rects.append((rect, "image"))

        # ---- 그림 (벡터로 그린 차트) ----
        try:
            for rect in page.cluster_drawings():
                if rect.width < MIN_SIZE or rect.height < MIN_SIZE:
                    continue
                if any(_overlaps(rect, t) for t in table_rects):   # 표 테두리는 제외
                    continue
                if rect.get_area() > 0.9 * page.rect.get_area():  # 페이지 전체 배경 제외
                    continue
                fig_rects.append((rect, "vector"))
        except Exception:
            pass

        kept = []
        for rect, kind in fig_rects:
            if any(_overlaps(rect, k[0]) for k in kept):
                continue
            kept.append((rect, kind))
        for rect, kind in sorted(kept, key=lambda k: (k[0].y0, k[0].x0)):
            pad = rect + (-6, -6, 6, 6)
            p.figures.append(Figure(png=_render(page, pad), bbox=tuple(rect), kind=kind,
                                    inner_text=_inner_text(page, pad),
                                    caption=_caption_near(page, rect)))
        pages.append(p)
    return pages
