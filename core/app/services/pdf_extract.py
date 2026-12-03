r"""PDF에서 페이지별 글, 표, 그림(그래프), 수식을 뽑아낸다.

그래프는 두 종류가 있다.
  1) 이미지로 붙여 넣은 그래프  → page.get_image_info()
  2) 선과 도형으로 그린 그래프(엑셀·파워포인트 차트 등) → page.cluster_drawings()
두 경우 모두 그 영역을 PNG로 잘라서 AI에게 보내고, 영역 안의 글자(축 이름·숫자)도 함께 뽑는다.

그림으로 보지 않고 거르는 것 (그림 하나마다 AI를 한 번 부르고, 스크린리더의 제목 이동도 그만큼 늘어나기 때문)
  - 쪽 크기에 비해 작은 것(아이콘·작은 로고)                         → MIN_SIZE
  - 몇 픽셀짜리 이미지를 크게 늘려 붙인 것(글자 효과·채우기 무늬)     → MIN_PIXELS
  - 문서의 절반 이상 쪽에 똑같이 되풀이되면서 쪽 가장자리에 있거나
    쪽 대부분을 덮는 이미지(배경·로고·띠)                           → _repeated_images(), _decoration_spot()
  - 글자를 두른 테두리·바탕 상자(글상자, 인용 상자)                   → _is_text_box()
  - 그림자처럼 다른 그림과 많이 겹치는 조각은 한 그림으로 합친다.     → _overlaps()
도형 그래프 옆의 범례(작은 색 칸 + 글자)는 그래프 영역에 합친다. (색 칸이 작아서 따로 버려지면 항목 이름이 빠진다) → _with_legends()
  꺾은선그래프의 짧은 선 범례, 글자가 색 칸 왼쪽에 있는 범례('전공 ■')도 본다.
  범례 색이 그 그래프에 쓰였고, 그 그래프가 확실히 가장 가까울 때만. 붙어 있는 다른 그래프끼리는 합치지 않는다.
이미지 그림은 잘라 낸 원본 이미지의 지문(source_digest)을 함께 넘긴다. 같은 사진 위에 화살표·강조 상자를 더해
  잘라 낸 그림이 달라져도 같은 원본임을 알 수 있게. (pipeline.py 가 앞 설명을 함께 주고 달라진 점을 묻는다)

find_tables()는 눈금선이 있는 차트도 표로 잡는다. 그래서 표 후보마다 _is_chart()로 한 번 더 본다.
  '표·Table' 캡션이면 표. 아니면 사선·곡선이 많거나 칸이 거의 비었을 때 차트로 보고,
  '그림·Figure·차트' 캡션이 가까이 있으면 칸이 절반 넘게 빈 것도 차트로 본다.
  (옆 그림의 캡션이 가까이 있어도 칸이 꽉 찬 진짜 표는 표로 남기기 위해서)
  상자와 연결선으로 된 도식(순서도·조직도)도 표로 잡으므로 _is_diagram()으로 본다. 글자가 든 상자들이 서로 떨어져 있고
  (진짜 표의 칸은 맞붙어 있다), 상자 밖 선·화살표가 상자에 닿아 있고, 글자 대부분이 상자 안에 있을 때만 도식이다.
  차트·도식으로 판단한 영역은 표에서 빼고 그림(벡터)으로 넘긴다.
테두리 선 없이 칸마다 바탕색 네모만 칠한 표는 _filled_tables()가 따로 찾는다. (색칠한 네모가 빈틈없이 바둑판을 이루는 것)
  find_tables()는 표에 겹친 설명 상자의 테두리까지 표 선으로 써서 칸을 잘못 나누거나 표를 놓치기 때문이다.
  find_tables()가 거의 같은 자리(겹친 넓이 / 합친 넓이 0.8 이상)나 바둑판 안에서 찾은 것은 버리고 바둑판 쪽을 쓴다.
  반대로 바둑판을 품거나 걸치는 더 큰 표(머리 줄만 색칠한 테두리 표)는 find_tables() 쪽을 쓰고 바둑판을 버린다.
  쪽에 색 네모가 FILLED_MAX_RECTS개보다 많으면(열지도·픽셀 그림) 바둑판 표를 찾지 않는다. (오래 걸리지 않게)

작은 도형이 수천 개인 쪽에서 PyMuPDF의 도형 묶기(cluster_drawings)와 표 찾기(find_tables)는 도형마다 남은 도형 전체를
  다시 훑어서 수십 초 걸린다. 도형 묶기는 같은 규칙을 격자로 빠르게 다시 쓴 _cluster_drawings()를 쓴다(결과가 같다).
  표 찾기는 PyMuPDF 안이라, 떨어진 아주 작은 점이 많은 쪽에서만 그 점들을 빼고 넘긴다. (_table_paths. 표가 될 수 없는 점이지만,
  PyMuPDF가 선 위치를 맞출 때 멀리 있는 점까지 이어 묶어 표 선을 옮기던 것이 없어져 결과가 좋은 쪽으로 바뀔 수 있다)
  수식 찾기는 쪽의 글자 정보(rawdict)를 한 번만 읽어 줄 읽기·분수 묶기·글자 줄 모으기가 나눠 쓴다.

줄 앞의 '-'·'√'는 글머리표일 수도, 마이너스·루트일 수도 있다. _bullet_kind()가 같은 쪽의 배치를 보고 가른다.
  글머리표(같은 자리에 같은 기호로 시작하는 줄이 여럿 + 기호가 따로 떨어진 조각)면 떼고 수식을 찾고,
  판단이 안 서면 기호를 그대로 두고(마이너스·루트로 읽힘) 그 줄을 unsure_bullet 에 남긴다.

수식편집기로 만든 분수는 분자·분모·나머지가 서로 다른 줄로 조각나 뽑힌다. _editor_fractions()가 분수선(얇은 가로 도형)
  위아래 글자를 글자 단위 위치로 다시 묶어 \frac{분자}{분모}로 만든다. 단, 틀리게 묶을 수 있는 식은 묶지 않고 지금처럼 알린다.
  (괄호 같은 글자가 도형으로 그려져 글자로 뽑히지 않는 식, 첨자가 섞인 식, 묶지 못한 글자가 근처에 남는 식)
  묶지 않은 식(관계 기호가 있는 것)은 '분자/분모' 원문 전체를 fragments 에 남기고, 그 식을 이루던 줄은 따로 읽지 않는다.
  (V_최대 = a/b 가 소리 없이 빠지던 것, 분자만 f(x_i) 로 읽히던 것)
글자마다 줄이 갈려 뽑히는 수식(수치해석 6장)은 _glyph_rows()가 짧은 줄의 글자를 위치로 다시 한 줄로 모은다.
  도형이 걸치거나, 위아래에 분수선이 있거나, 앞뒤가 잘렸거나, 첨자가 겹친 줄은 수식으로 읽지 않고 fragments 에 남긴다.
MathType처럼 아래첨자를 밑글자보다 먼저 써 넣은 줄은 조각 순서가 위치와 어긋난다. 그런 줄은 위치 순서로 다시 세우고,
  첨자는 PyMuPDF의 위첨자 표시 대신 글자 크기와 높이로 다시 판단한다. (x_i 가 i^{x} 로 뽑히던 것)

거른 것과 실패한 것은 조용히 넘기지 않고 Page 에 남긴다. (pipeline.py 가 결과에 알린다)
  - filtered:  규칙으로 거른 그림 (이유 → 서로 다른 그림의 열쇠 모음. 이미지는 지문, 도형은 쪽·순번)
  - errors:    표·그림·수식을 찾다가 오류가 나서 그 쪽에서 못 찾은 것
  - fragments: 수식처럼 보이지만 잘린 조각이라 읽지 않은 줄 (원문)
  - unsure_bullet: 줄 앞 '-'·'√'가 글머리표인지 판단이 안 서서 마이너스·루트로 읽은 줄 (원문)
  - broken_glyphs: PDF 글꼴의 글자표가 잘못되어 다른 모양의 글자들이 같은 글자로 뽑힌 곳 (예: 'Var' → '𝑉𝑉𝑉')

수식은 '글자로 뽑히는 수식'만 찾는다. ($\frac{a}{b}$ 같은 LaTeX, x² + y² = z² 같은 줄)
작게 위로 올라간 글자(위첨자)는 ^{ } 로, 작게 아래로 내려간 글자(아래첨자)는 _{ } 로 감싸서
x2 가 아니라 x^{2}, xi 가 아니라 x_{i} 로 읽히게 한다.
"""
from collections import defaultdict
import pymupdf

# 부품은 역할별로 pdf/ 폴더에 있다 (models: 결과 모양, page_text: 글 줄·쪽 제목, tables: 표, figures: 그림,
# formula_lines·formulas: 수식, geometry: 영역 계산, common: 함께 쓰는 기준값). 여기서는 쪽마다 차례로 부르기만 한다.
from .pdf.models import (
    Figure,
    Formula,
    Page,
    Table,
)
from .pdf.common import (
    CELL_GAP,
)
from .pdf.geometry import (
    _iou,
    _overlaps,
)
from .pdf.page_text import (
    MAX_TITLE_CHARS,
    RUNNING_EDGE,
    _dict_lines,
    _page_title,
    _running_lines,
    _spaced,
)
from .pdf.tables import (
    _cell_text,
    _filled_tables,
    _is_chart,
    _is_diagram,
    _stacked_rows,
    _table_paths,
    _trim_table,
)
from .pdf.figures import (
    _caption_near,
    _cluster_drawings,
    _decoration_spot,
    _inner_text,
    _is_text_box,
    _render,
    _repeated_images,
    _text_lines,
    _with_edge_labels,
    _with_legends,
)
from .pdf.formulas import (
    _broken_glyphs,
    _formula_labels,
    _formulas,
)


MIN_SIZE = 80          # 이보다 작은 그림(아이콘·로고)은 장식으로 보고 건너뜀 (pt 단위)
MIN_PIXELS = 10        # 가로나 세로가 이보다 적은 픽셀인 이미지는 늘려 붙인 무늬로 보고 건너뜀

# 규칙으로 거른 그림의 이유 (결과 화면에 그대로 보인다)
SMALL = "작은 이미지(아이콘·로고, 작은 수식 그림일 수도 있음)"
PATTERN = "몇 픽셀짜리 무늬를 늘려 붙인 것"
REPEATED = "여러 쪽에 반복되는 배경·로고"
TEXT_BOX = "글을 두른 글상자"
PAGE_BACKGROUND = "쪽 전체를 덮는 배경 도형"
CHECK_ORIGINAL = "원본 PDF의 이 쪽을 직접 확인해 주세요."   # 오류 안내마다 붙이는 '할 수 있는 일'


def extract(pdf_path: str) -> list[Page]:
    # 다 읽으면 PDF 파일을 바로 닫는다. (열어 둔 채로 두면 윈도우가 파일을 잠가 임시 폴더의 원본 PDF를 지우지 못할 수 있다)
    with pymupdf.open(pdf_path) as doc:
        return _extract_doc(doc)


def _extract_doc(doc) -> list[Page]:
    # 인라인 이미지(xref 0)는 예전처럼 보지 않는다. (실제 자료에서는 큰 그림을 덮는 반투명 조각들이었다)
    image_infos, image_failed = [], set()
    for page in doc:
        try:
            image_infos.append([i for i in page.get_image_info(hashes=True, xrefs=True) if i["xref"]])
        except Exception:
            image_infos.append([])
            image_failed.add(page.number)
    repeated = _repeated_images(image_infos)
    # 빈칸 글자 없이 낱말을 자리로만 띄운 쪽은 띄어쓰기를 되살린 쪽으로 읽는다 (_spaced)
    spaced = [_spaced(page) for page in doc]
    # 쪽 제목과 표 다듬기에 쓰는 글자 줄. 머리말·꼬리말은 모든 쪽을 봐야 알 수 있어 먼저 한 번 읽는다
    doc_lines = []
    for page in spaced:
        try:
            doc_lines.append(_dict_lines(page))
        except Exception:   # 못 읽은 쪽은 제목을 예전처럼 글자 흐름의 첫 줄로 정한다
            doc_lines.append(None)
    running = _running_lines([pl or [] for pl in doc_lines], [page.rect for page in doc])
    pages = []
    for page in spaced:
        text = page.get_text("text").strip()
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if doc_lines[page.number] is not None:
            title = _page_title(doc_lines[page.number], page.rect, running, page.number + 1)
        else:
            title = lines[0][:MAX_TITLE_CHARS] if lines else f"{page.number + 1}쪽"
        p = Page(number=page.number + 1, title=title, text=text)
        filtered = defaultdict(set)
        if page.number in image_failed:
            p.errors.append("이미지를 읽는 중에 오류가 나서 이 쪽의 이미지 그림을 찾지 못했습니다. " + CHECK_ORIGINAL)
        try:
            drawings, drawings_read = page.get_drawings(), True
        except Exception:
            drawings, drawings_read = [], False
            p.errors.append("도형을 읽는 중에 오류가 나서 이 쪽의 도형 그림과 표 테두리를 찾지 못했습니다. " + CHECK_ORIGINAL)

        # ---- 표 (차트·도식으로 판단한 것은 빼서 그림으로 넘긴다) ----
        chart_rects, found, grids = [], [], []   # found: (영역, 표)  grids: 색칠한 칸 표 (영역, 행)
        try:
            grids = _filled_tables(page, drawings)
            # 도형을 못 읽었거나 돌린 쪽이면 예전처럼 find_tables()가 직접 읽게 둔다
            # (돌린 쪽은 find_tables()가 돌리기 전 좌표로 도형을 다시 읽는다. 우리 도형을 넘기면 좌표가 어긋난다)
            if drawings_read and page.rotation == 0:
                tables = page.find_tables(paths=_table_paths(page, drawings))
            else:
                tables = page.find_tables()
            for t in tables.tables:
                rows = []
                for r in t.rows:
                    try:
                        stacked = _stacked_rows(page, r.cells)
                    except Exception:   # 나누다 실패하면 예전처럼 한 행으로 둔다
                        stacked = None
                    rows += stacked or [[_cell_text(page, c, drawings) for c in r.cells]]
                box, height = pymupdf.Rect(t.bbox), page.rect.height
                rows = _trim_table([r for r in rows if any(r)], running,
                                   top=box.y0 <= page.rect.y0 + height * RUNNING_EDGE,
                                   bottom=box.y1 >= page.rect.y1 - height * RUNNING_EDGE)
                if len(rows) >= 2:
                    rect = pymupdf.Rect(t.bbox)
                    # 색칠한 칸 표와 거의 같은 자리이거나 그 안에 든 것: 겹친 상자 때문에 칸이 틀어진 것이므로 바둑판 쪽을 쓴다
                    if any(_iou(rect, g) >= 0.8 or (g + (-CELL_GAP, -CELL_GAP, CELL_GAP, CELL_GAP)).contains(rect)
                           for g, _ in grids):
                        continue
                    caption = _caption_near(page, rect)
                    try:
                        chart = _is_chart(t, rect, caption, drawings) or _is_diagram(page, rect, drawings)
                    except Exception:   # 판단하다 실패하면 예전처럼 표로 남긴다
                        chart = False
                    if chart:
                        chart_rects.append(rect)
                        continue
                    # 색칠한 칸을 품거나 걸치는 더 큰 표(머리 줄만 색칠한 테두리 표): find_tables() 쪽을 쓰고 바둑판은 버린다
                    grids = [(g, r) for g, r in grids if not _overlaps(rect, g)]
                    found.append((rect, Table(rows=rows, caption=caption)))
        except Exception:
            what = "표 일부를" if found or grids else "표를"   # 먼저 찾은 색칠한 칸 표는 남아 있다
            p.errors.append(f"표를 찾는 중에 오류가 나서 이 쪽의 {what} 찾지 못했습니다. " + CHECK_ORIGINAL)
        found += [(g, Table(rows=r, caption=_caption_near(page, g))) for g, r in grids]
        found.sort(key=lambda f: (f[0].y0, f[0].x0))   # 두 방법으로 찾은 표를 쪽 위에서부터 차례로 (표 번호 순서)
        table_rects = [f[0] for f in found]
        p.tables = [f[1] for f in found]

        # ---- 그림 (이미지) ----
        fig_rects = []
        for info in image_infos[page.number]:
            rect = pymupdf.Rect(info["bbox"])
            key = info["digest"].hex()   # 같은 이미지는 몇 번 나와도 한 개로 센다
            if min(info["width"], info["height"]) < MIN_PIXELS:   # 늘려 붙인 무늬 (글자 효과 등. 크기보다 먼저 본다)
                filtered[PATTERN].add(key)
                continue
            if rect.width < MIN_SIZE or rect.height < MIN_SIZE:
                filtered[SMALL].add(key)
                continue
            if info["digest"] in repeated and _decoration_spot(rect, page.rect):   # 배경·로고
                filtered[REPEATED].add(key)
                continue
            fig_rects.append((rect, "image", key))

        # ---- 그림 (벡터로 그린 차트) ----
        try:
            for n, rect in enumerate(_cluster_drawings(page, drawings) if drawings else []):
                key = f"도형:{page.number}:{n}"
                if rect.width < MIN_SIZE or rect.height < MIN_SIZE:   # 밑줄·글머리표 같은 작은 도형 (세지 않음)
                    continue
                if any(_overlaps(rect, t) for t in table_rects):   # 표 테두리는 제외
                    continue
                if rect.get_area() > 0.9 * page.rect.get_area():  # 페이지 전체 배경 제외
                    filtered[PAGE_BACKGROUND].add(key)
                    continue
                try:
                    if _is_text_box(page, rect, drawings):       # 글상자 제외 (안의 글은 본문으로 읽힘)
                        filtered[TEXT_BOX].add(key)
                        continue
                except Exception:   # 판단하다 실패하면 예전처럼 그림으로 남긴다
                    pass
                fig_rects.append((rect, "vector", ""))
        except Exception:
            p.errors.append("도형으로 그린 그림을 찾는 중에 오류가 나서 이 쪽의 도형 그림을 찾지 못했습니다. " + CHECK_ORIGINAL)
        # 차트로 판단해 표에서 뺀 영역은 그림 후보로 넣는다. (도형 묶음이 따로 잡히지 않아도 빠지지 않게)
        fig_rects += [(rect, "vector", "") for rect in chart_rects]

        # 많이 겹치는 것은 하나만 남긴다. 이미지를 벡터보다 먼저 보고(사진 위에 그린 말풍선이 사진을 밀어내지 않게),
        # 같은 종류끼리는 큰 것부터 본다(그림자 + 사진처럼 큰 것이 작은 것을 감싸므로 잘라 낸 그림에 둘 다 들어간다).
        kept = []
        for rect, kind, digest in sorted(fig_rects, key=lambda k: (k[1] != "image", -k[0].get_area())):
            if any(_overlaps(rect, k[0]) for k in kept):
                continue
            kept.append((rect, kind, digest))

        # 도형 그래프 옆의 범례(작은 색 칸 + 글자)를 그래프 영역에 합친다. (겹치는 것을 하나로 줄인 뒤에: 같은 그래프가
        # 표 후보와 도형 묶음으로 두 번 잡혀 있으면 어느 쪽 범례인지 가를 수 없으므로)
        charts = [k for k in kept if k[1] == "vector"]
        if charts and drawings:
            try:
                widened = _with_legends(page, [k[0] for k in charts],
                                        [k[0] for k in kept if k[1] != "vector"] + table_rects, drawings)
                kept = [k for k in kept if k[1] != "vector"] + [(r, "vector", "") for r in widened]
            except Exception:   # 범례를 못 찾아도 그래프는 그대로 남긴다
                p.errors.append("그래프 옆 범례를 찾는 중에 오류가 나서, 그래프 설명에 범례의 항목 이름이 빠졌을 수 있습니다. "
                                + CHECK_ORIGINAL)
        # 도형 그래프의 테두리에 걸쳐 잘리는 축 눈금 글자를 영역에 넣는다. (넓힌 영역은 아래 수식 찾기에서도 빼고 본다)
        widened_kept, label_failed = [], False
        page_lines = None   # 쪽의 글자 줄은 도형 그래프가 있을 때 한 번만 읽는다
        for rect, kind, digest in kept:
            if kind == "vector":
                try:
                    if page_lines is None:
                        page_lines = _text_lines(page)
                    others = [k[0] for k in kept if k[0] is not rect] + table_rects
                    rect = _with_edge_labels(rect, others, page_lines)
                except Exception:   # 못 넓혀도 그림은 그대로 남긴다
                    label_failed = True
            widened_kept.append((rect, kind, digest))
        if label_failed:
            p.errors.append("그래프 테두리의 축 눈금 글자를 찾는 중에 오류가 나서, 그래프의 눈금이 잘렸을 수 있습니다. "
                            + CHECK_ORIGINAL)
        kept = widened_kept

        render_failed = 0
        shapes = [pymupdf.Rect(d["rect"]) for d in drawings]   # 흐름도 상자 안의 2~3줄을 한 덩이로 읽는 데 쓴다
        for rect, kind, digest in sorted(kept, key=lambda k: (k[0].y0, k[0].x0)):
            pad = rect + (-6, -6, 6, 6)
            try:
                png = _render(page, pad)
            except Exception:
                render_failed += 1
                continue
            p.figures.append(Figure(png=png, bbox=tuple(rect), kind=kind, source_digest=digest,
                                    inner_text=_inner_text(page, pad, shapes),
                                    caption=_caption_near(page, rect)))

        if render_failed:
            p.errors.append(f"그림 {render_failed}개를 이미지로 잘라 내지 못해 설명하지 못했습니다. " + CHECK_ORIGINAL)

        # ---- 수식 (표·그림 안의 글자는 제외) ----
        raw = None
        try:
            raw = page.get_text("rawdict")   # 쪽 글자는 한 번만 읽어 수식 찾기와 깨진 글자 찾기가 나눠 쓴다
            p.formulas, p.fragments, p.unsure_bullet = _formulas(page, table_rects + [k[0] for k in kept], drawings, raw)
        except Exception:
            p.errors.append("수식을 찾는 중에 오류가 나서 이 쪽의 수식을 찾지 못했습니다. " + CHECK_ORIGINAL)
        try:
            _formula_labels(p.formulas, doc_lines[page.number], title, table_rects + [k[0] for k in kept])
        except Exception:   # 이름을 못 붙여도 수식 읽기는 그대로 둔다. 이름이 빠졌을 수 있다는 것은 알린다
            p.errors.append("수식 위에 적힌 이름(설명 글)을 찾는 중에 오류가 나서, 수식 제목에 이름이 빠졌을 수 있습니다. "
                            + CHECK_ORIGINAL)
        try:
            p.broken_glyphs = _broken_glyphs(page, raw)
        except Exception:   # 못 찾아도 나머지 결과는 그대로 둔다. 알림이 빠졌을 수 있다는 것은 알린다
            p.errors.append("글꼴 문제로 깨진 글자를 찾는 중에 오류가 나서, 깨진 글자 알림이 빠졌을 수 있습니다. " + CHECK_ORIGINAL)
        p.filtered = dict(filtered)
        pages.append(p)
    return pages
