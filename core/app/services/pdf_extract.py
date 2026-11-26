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
from dataclasses import dataclass, field
import bisect
import itertools
import math
import re
import struct
from typing import NamedTuple
import pymupdf
from .verify import ARROWS
from .math_describe import FUNC_NAMES, find_formulas, formula_fragment, has_math_signs

MIN_SIZE = 80          # 이보다 작은 그림(아이콘·로고)은 장식으로 보고 건너뜀 (pt 단위)
MIN_PIXELS = 10        # 가로나 세로가 이보다 적은 픽셀인 이미지는 늘려 붙인 무늬로 보고 건너뜀
REPEAT_MIN_PAGES = 3   # 같은 이미지가 이만큼 이상, 그리고
REPEAT_RATIO = 0.5     #   전체 쪽의 이 비율 이상에 나오고, 쪽 가장자리에 있거나 쪽 대부분을 덮으면 배경·로고로 봄
EDGE_BAND = 0.2        # 쪽 가장자리 띠의 너비 (쪽 크기의 비율). 머리 띠·꼬리 띠·구석 로고 자리
BACKGROUND_AREA = 0.6  # 쪽 넓이의 이 비율 이상을 덮으면 배경
TEXT_BOX_TEXT = 0.2    # 영역에서 글자가 이 비율 이상을 차지하고
TEXT_BOX_GRAPHIC = 0.02  #   테두리·글자 말고 다른 도형이 이 비율 미만이면 글상자로 봄
CHART_FILLED_CELLS = 0.25  # 표 후보 칸 중 글자가 든 칸이 이 비율 미만이면 차트로 봄
CAPTIONED_CHART_FILLED = 0.5  # '그림' 캡션이 가까이 있으면 이 비율 미만까지 차트로 봄
CELL_GAP = 2.5         # 색칠한 칸 사이에 둘 수 있는 틈 (칸을 가르는 흰 선 두께까지, pt)
FILLED_TABLE_TEXT = 0.5  # 색칠한 바둑판의 칸 중 글자가 든 칸이 이 비율 이상이어야 표로 봄
FILLED_MAX_RECTS = 600  # 쪽에 색칠한 네모가 이보다 많으면 표가 아니라 그림(열지도·픽셀 그림)으로 보고 바둑판 표를 찾지 않음
BULLET_MARKS = "-‐‑–—√✓✔"  # 글머리표로도 쓰이는 줄표·체크 표시. 수식의 마이너스 기호(−, U+2212)는 넣지 않는다
BULLET_ALIGN = 2.0     # 같은 기호로 시작하는 줄들이 같은 목록인지 볼 때 허용하는 시작 위치 차이 (pt)
BAR_MAX_HEIGHT = 2.5   # 분수선으로 볼 가로 도형의 최대 두께 (pt)
REL_CHARS = "=≠≈≤≥<>"  # 다시 묶은 분수 식에 있어야 하는 관계 기호
CUT_START = "+-−×÷·/=≠≈≤≥<>:,;.)]}^_′"   # 이 글자로 시작하면 앞이 잘린 식
GLYPH_ROW_MIN = 3      # 글자가 하나씩 따로 줄로 뽑힌 것을 한 줄로 다시 모을 때, 이만큼 이상 모여야 한 줄로 본다
GLYPH_ROW_WORD = 12    #   모을 짧은 줄: 빈칸 없이 이 글자 수 이하 (낱글자, '57938708' 같은 숫자 덩어리)
GLYPH_ROW_SPACED = 4   #   또는 빈칸이 있어도 빈칸 아닌 글자가 이 수 이하 ('′ x', '2 =', '= ah')
OPEN_END = "+-−×÷·/=≠≈≅≃∝≤≥<>→⇒,(["   # 이 글자로 끝나면 뒤가 잘린 식
LEGEND_SWATCH = 24     # 범례 색 칸으로 볼 작은 도형의 최대 가로·세로 (pt)
LEGEND_LINE = 40       # 꺾은선그래프 범례로 볼 짧은 가로선의 최대 길이 (pt)
LEGEND_GAP = 80        # 그래프와 범례 사이에 둘 수 있는 거리 (pt)
LEGEND_ITEM_GAP = 60   # 한 범례 안에서 칸(색 칸 + 글자) 사이에 둘 수 있는 틈 (pt)
LEGEND_MAX_SWATCHES = 200   # 작은 색 도형(또는 짧은 선)이 이보다 많으면(점 그림·외곽선 글자) 그 종류로는 범례를 찾지 않는다 (오래 걸리지 않게)
DIAGRAM_BOX_MIN = (20, 12)   # 도식 상자로 볼 닫힌 도형의 최소 가로·세로 (pt). 화살촉·점·밑줄은 상자가 아니다
DIAGRAM_GAP = 8        # 도식 상자끼리 서로 이만큼 이상 떨어져 있어야 함 (pt). 칸이 맞붙거나 흰 선(CELL_GAP)만큼 벌어진 표와 가른다
DIAGRAM_TEXT_IN_BOXES = 0.7   # 표 후보 안 낱말 중 이 비율 이상이 도식 상자 안에 있어야 함 (몇 칸만 강조 상자를 두른 진짜 표와 가른다)
DIAGRAM_EDGE = 2       # 상자 테두리 선 두께 여유 (pt): 테두리에서 이만큼 안쪽부터 '상자 안'
DIAGRAM_TOUCH = 8      # 연결선이 상자 테두리를 따라 겹쳐도 되는 길이 (pt, 또는 그 변의 1/4). 화살촉 너비 정도
DIAGRAM_MAX_BOXES = 60   # 상자가 이보다 많으면 도식인지 보지 않는다 (칸마다 네모를 그린 큰 표에서 오래 걸리지 않게)
NEAR = 3               # PyMuPDF가 이웃으로 보는 거리 (pt): cluster_drawings()의 기본 틈, find_tables()의 선 맞추기·잇기·만남 기본 틈
GRID_CELL = 24         # 도형 묶기에서 가까운 도형만 찾으려고 쪽을 나누는 격자 칸 크기 (pt). 결과에는 영향이 없다
TINY_SHAPE = 6         # 가로·세로가 모두 이 이하면 아주 작은 도형(점·작은 무늬) (pt)
ISOLATED_TINY_MAX = 200   # 떨어진 아주 작은 도형이 이보다 많은 쪽은 표 찾기에 그 도형들을 넘기지 않는다 (_table_paths)

CAPTION_RE = re.compile(r"^\s*(그림|표|Figure|Fig\.|Table|차트|그래프)\s*\d+", re.I)
FIGURE_CAPTION_RE = re.compile(r"^\s*(그림|Figure|Fig\.|차트|그래프)\s*\d+", re.I)

# 규칙으로 거른 그림의 이유 (결과 화면에 그대로 보인다)
SMALL = "작은 이미지(아이콘·로고, 작은 수식 그림일 수도 있음)"
PATTERN = "몇 픽셀짜리 무늬를 늘려 붙인 것"
REPEATED = "여러 쪽에 반복되는 배경·로고"
TEXT_BOX = "글을 두른 글상자"
PAGE_BACKGROUND = "쪽 전체를 덮는 배경 도형"
CHECK_ORIGINAL = "원본 PDF의 이 쪽을 직접 확인해 주세요."   # 오류 안내마다 붙이는 '할 수 있는 일'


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
    # 잘라 낸 원본 이미지의 지문(get_image_info 의 digest, 16진수). 같은 사진 위에 화살표·강조 상자를 더해
    # 잘라 낸 그림이 달라져도 이 값은 같다. 도형으로 그린 그림은 빈 글자.
    source_digest: str = ""


@dataclass
class Formula:
    latex: str         # 찾은 수식 원문 (LaTeX 또는 x² 같은 글자)
    source: str        # 수식이 들어 있던 줄 전체
    bbox: tuple = ()
    label: str = ""    # 수식 바로 위에 적힌 짧은 이름 ('버블 정렬의 비교 횟수'). 없으면 빈 글자 (_formula_labels)


@dataclass
class Page:
    number: int
    title: str
    text: str
    tables: list[Table] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    formulas: list[Formula] = field(default_factory=list)
    filtered: dict[str, set[str]] = field(default_factory=dict)   # 규칙으로 거른 그림: 이유 → 그림 열쇠 모음
    errors: list[str] = field(default_factory=list)          # 오류가 나서 이 쪽에서 찾지 못한 것
    fragments: list[str] = field(default_factory=list)       # 읽지 않은 수식 조각 (원문)
    unsure_bullet: list[str] = field(default_factory=list)   # 줄 앞 '-'·'√'를 기호로 읽었지만 글머리표일 수도 있는 줄
    broken_glyphs: list[str] = field(default_factory=list)   # 글꼴 글자표가 잘못되어 깨져 뽑힌 글자 덩이 (예: '𝑉𝑉𝑉')


# ---------------------------------------------------------------- 빈칸 글자가 없는 PDF의 띄어쓰기 되살리기
SPACE_GAP = 0.2            # 한글 줄에서 빈칸 글자 없이 글자 사이가 글자 크기의 이만큼보다 벌어지면 낱말 사이로 본다
SPACELESS_MIN_HANGUL = 4   # 한글이 이만큼 이상인 줄만 본다 (수식·숫자 줄은 건드리지 않는다)
_HANGUL = re.compile(r"[가-힣]")


def _add_spaces(raw: dict) -> int:
    """rawdict 의 한글 줄에서, 빈칸 글자 없이 낱말을 자리로만 띄운 곳에 빈칸 글자를 넣는다. 넣은 수를 돌려준다.

    iPhone(Quartz) 등으로 저장한 PDF는 빈칸 글자 없이 낱말을 자리로만 띄워 놓아, PyMuPDF가
    '운동부터운동화까지데이터로…'처럼 붙여 뽑았다. (DX 3 자료: 같은 낱말 안 틈은 글자 크기의 0~5%, 낱말 사이는 35~39%)
    쉼표 뒤처럼 빈칸 글자가 있는 자리는 그대로 두고, 한글이 적은 줄(수식·숫자)과 가로가 아닌 줄은 건드리지 않는다."""
    added = 0
    for block in raw.get("blocks", []):
        for line in block.get("lines", []):
            if abs(line.get("dir", (1, 0))[0] - 1) > 1e-3:
                continue
            chars = [c for span in line["spans"] for c in span["chars"]]
            if len(_HANGUL.findall("".join(c["c"] for c in chars))) < SPACELESS_MIN_HANGUL:
                continue
            prev = None
            for span in line["spans"]:
                out = []
                for c in span["chars"]:
                    if (prev is not None and prev[0]["c"].strip() and c["c"].strip()
                            and c["bbox"][0] - prev[0]["bbox"][2] > SPACE_GAP * max(prev[1], span["size"])):
                        _, y0, x1, y1 = prev[0]["bbox"]
                        out.append({"c": " ", "origin": (x1, c["origin"][1]), "bbox": (x1, y0, c["bbox"][0], y1)})
                        added += 1
                    out.append(c)
                    prev = (c, span["size"])
                span["chars"] = out
    return added


class _SpacedPage:
    """띄어쓰기를 되살린 쪽. 글자 읽기(get_text)만 바꾸고 나머지(도형, 이미지, 표 찾기 등)는 원래 쪽에 맡긴다.
    읽을 때마다 원래 쪽의 rawdict 를 (clip 도 그대로 넘겨) 받아 빈칸을 넣고, 'dict'·'words'·'blocks'·'text'를 그것에서 만든다.
    그래서 영역 자르기와 글상자·줄 묶음은 PyMuPDF 그대로이고, 다른 것은 빈칸뿐이다."""

    def __init__(self, page):
        self._page = page

    def __getattr__(self, name):
        return getattr(self._page, name)

    def get_text(self, option: str = "text", clip=None, **kwargs):
        if option not in ("rawdict", "dict", "words", "blocks", "text") or kwargs:
            return self._page.get_text(option, clip=clip, **kwargs)
        raw = self._page.get_text("rawdict", clip=clip)
        _add_spaces(raw)
        if option == "rawdict":
            return raw
        if option == "dict":
            for b in raw["blocks"]:
                for line in b.get("lines", []):
                    line["spans"] = [{**{k: v for k, v in sp.items() if k != "chars"},
                                      "text": "".join(c["c"] for c in sp["chars"])} for sp in line["spans"]]
            return raw
        blocks = [b for b in raw["blocks"] if b.get("type", 0) == 0]
        if option == "words":
            words = []
            for bn, b in enumerate(blocks):
                for ln, line in enumerate(b["lines"]):
                    wn, cur = 0, []
                    for c in [c for sp in line["spans"] for c in sp["chars"]] + [None]:
                        if c is not None and c["c"].strip():
                            cur.append(c)
                        elif cur:
                            box = pymupdf.Rect(cur[0]["bbox"])
                            for q in cur[1:]:
                                box |= q["bbox"]
                            words.append((*box, "".join(q["c"] for q in cur), bn, ln, wn))
                            wn, cur = wn + 1, []
            return words
        texts = ["\n".join("".join(c["c"] for sp in line["spans"] for c in sp["chars"]) for line in b["lines"]) + "\n"
                 for b in blocks]
        if option == "blocks":
            return [(*b["bbox"], t, n, 0) for n, (b, t) in enumerate(zip(blocks, texts))]
        return "".join(texts)


def _spaced(page):
    """빈칸 없이 띄운 한글 줄이 있는 쪽이면 띄어쓰기를 되살린 쪽(_SpacedPage)을, 아니면 원래 쪽을 돌려준다."""
    try:
        return _SpacedPage(page) if _add_spaces(page.get_text("rawdict")) else page
    except Exception:   # 되살리지 못해도 예전처럼 읽는다
        return page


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


def _gap(a, b) -> float:
    """두 영역 사이의 거리 (겹치면 0)."""
    dx = max(0.0, a.x0 - b.x1, b.x0 - a.x1)
    dy = max(0.0, a.y0 - b.y1, b.y0 - a.y1)
    return math.hypot(dx, dy)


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


# ---- 쪽마다 되풀이되는 머리말·꼬리말과 쪽 제목 ----
RUNNING_SHARE = 0.5       # 문서의 절반 이상 쪽에서
RUNNING_MIN_PAGES = 3     # (그리고 3쪽 이상에서)
RUNNING_EDGE = 0.15       # 쪽 위·아래 끝 15% 안에 똑같이 되풀이되는 글 줄은 머리말·꼬리말로 본다
TITLE_ZONE = 0.35         # 쪽 제목은 쪽 위쪽 35% 안의 가장 큰 글자 줄에서 고른다
MAX_TITLE_CHARS = 60


def _norm_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


_ATTACH_BEFORE = set("?!.,:;)]}」』%")   # 앞 낱말에 붙여 쓰는 문장 부호 ('하는가' + '?')
_ATTACH_AFTER = set("([{「『")


def _visual_lines(pieces) -> list[tuple[str, pymupdf.Rect, float]]:
    """같은 높이·같은 크기로 나란히 놓인 조각을 눈에 보이는 한 줄로 잇는다.
    낱말마다 줄을 따로 쓴 PDF(곤충생태학)는 '왜' / '집중분포' / '하는가' / '?'가 따로 뽑힌다. 조각마다 따로 거르면
    한 글자 낱말과 '?'가 빠져 '왜 집중분포 하는가?'가 '집중분포 하는가'(질문이 서술로)가 된다. 그래서 먼저 잇고 나서 거른다.
    이어 붙일 때는 띄어 쓰되, 문장 부호는 앞뒤 낱말에 붙인다."""
    out: list = []
    near: list[int] = []   # 지금 조각과 높이가 비슷할 수 있는 줄만 견준다 (글자마다 줄이 갈린 쪽도 오래 걸리지 않게)
    reach = 0.3 * max((p[2] for p in pieces), default=0)
    for text, rect, size in sorted(pieces, key=lambda p: (p[1].y0, p[1].x0)):
        near = [k for k in near if out[k][1].y0 >= rect.y0 - reach]
        for k in near:
            t, r, s = out[k]
            if (abs(s - size) <= 0.5 and abs(r.y0 - rect.y0) <= 0.3 * size
                    and -size <= rect.x0 - r.x1 <= size):
                glue = "" if text[:1] in _ATTACH_BEFORE or t[-1:] in _ATTACH_AFTER else " "
                out[k] = (t + glue + text, r | rect, max(s, size))
                break
        else:
            out.append((text, pymupdf.Rect(rect), size))
            near.append(len(out) - 1)
    return out


def _dict_lines(page) -> list[tuple[str, pymupdf.Rect, float]]:
    """쪽의 글자 줄 (글, 자리, 가장 큰 글자 크기). 한 줄 안의 조각(span)은 붙이고, 같은 높이에 나란히 놓인 줄 조각도
    눈에 보이는 한 줄로 잇는다 (_visual_lines)."""
    pieces = []
    for b in page.get_text("dict")["blocks"]:
        for line in b.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            if spans:
                pieces.append((_norm_line(_join_spans(spans)), pymupdf.Rect(line["bbox"]), max(s["size"] for s in spans)))
    return _visual_lines(pieces)


def _join_spans(spans) -> str:
    """한 줄의 조각(span)을 잇는다. 조각 사이가 눈에 띄게 떨어져 있으면(글자 크기의 0.2배 넘게) 띄어 쓴다.
    (낱말마다 따로 쓴 제목이 한 줄로 묶이면 'Why' + 'clumped' 가 'Whyclumped' 로 붙었다) 문장 부호는 붙인다."""
    text = ""
    for prev, span in zip([None, *spans], spans):
        t = span["text"]
        if prev is not None and text and not text[-1].isspace() and not t[:1].isspace():
            gap = span["bbox"][0] - prev["bbox"][2]
            if gap > 0.2 * span["size"] and t[:1] not in _ATTACH_BEFORE and text[-1] not in _ATTACH_AFTER:
                text += " "
        text += t
    return text


def _at_edge(rect, page_rect) -> bool:
    h = page_rect.height
    return rect.y1 <= page_rect.y0 + h * RUNNING_EDGE or rect.y0 >= page_rect.y1 - h * RUNNING_EDGE


def _running_lines(page_lines, page_rects) -> set[str]:
    """여러 쪽의 위·아래 끝에 똑같이 되풀이되는 글 줄 (머리말·꼬리말: 'Applied Numerical Methods', '6장 방정식의 근').
    쪽 제목과 표에서 뺀다. 그대로 두면 44쪽 중 40쪽의 제목이 꼬리말이 되어 제목 이동으로 쪽을 구별할 수 없고,
    표 아래에 붙은 꼬리말이 표의 행으로 들어간다."""
    counts: dict[str, int] = defaultdict(int)
    for lines, prect in zip(page_lines, page_rects):
        for text in {t for t, r, _ in lines if _at_edge(r, prect)}:
            counts[text] += 1
    need = max(RUNNING_MIN_PAGES, RUNNING_SHARE * len(page_lines))
    return {t for t, c in counts.items() if c >= need}


COVER_TITLE_RATIO = 1.4   # 쪽 전체에서 가장 큰 줄이 위쪽의 가장 큰 줄보다 이만큼 크면 그 줄이 제목이다 (표지)


def _page_title(lines, page_rect, running: set[str], number: int) -> str:
    """쪽 제목: 쪽 위쪽의 가장 큰 글자 줄. (예전에는 글자 흐름의 첫 줄이라, 꼬리말을 먼저 적은 PDF는 모든 쪽 제목이 꼬리말이었다)
    lines 는 눈에 보이는 줄로 이은 것이다(_dict_lines). 글자가 두 자 이상인 줄만 본다.
    쪽 전체의 가장 큰 줄이 위쪽의 가장 큰 줄보다 COVER_TITLE_RATIO 배 이상 크면 그 줄을 쓴다
    (표지: 'DX 전략' 32pt 가 쪽 가운데에, 과목 이름 '글로벌마케팅' 18pt 가 왼쪽 위에 있다).
    위쪽에 줄이 없으면 쪽 전체에서 가장 큰 줄, 글자 줄이 없으면 'N쪽'."""
    body = [(t, r, s) for t, r, s in lines
            if not (t in running and _at_edge(r, page_rect)) and len(re.findall(r"[가-힣A-Za-z0-9]", t)) >= 2]
    if not body:
        return f"{number}쪽"
    top = [(t, r, s) for t, r, s in body if r.y0 <= page_rect.y0 + page_rect.height * TITLE_ZONE]
    biggest = max(s for _, _, s in body)
    pool = top if top and biggest < COVER_TITLE_RATIO * max(s for _, _, s in top) else body
    size = max(s for _, _, s in pool)
    first = min((x for x in pool if x[2] >= size - 0.5), key=lambda x: x[1].y0)
    return first[0][:MAX_TITLE_CHARS]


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


def _render(page, rect) -> bytes:
    return page.get_pixmap(clip=rect, dpi=150).tobytes("png")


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


def _overlaps(a, b, ratio=0.5) -> bool:
    inter = a & b
    if inter.is_empty:
        return False
    return inter.get_area() > ratio * min(a.get_area(), b.get_area())


def _clusters(boxes: list[tuple], window, tol: float = NEAR) -> list[tuple[tuple, list[int]]]:
    """네모들을 PyMuPDF cluster_drawings()와 같은 규칙으로 묶는다. → [(묶음 영역 (x0, y0, x1, y1), 들어간 네모 번호들)]

    규칙: 아래(y1)·왼쪽(x0)이 가장 앞인 남은 네모에서 시작해, 묶음 영역에서 tol 안에 들어오는 네모를 넣고 영역을 넓히기를
    더 넣을 것이 없을 때까지 되풀이한다. 영역이 넓어지면 닿는 네모는 늘기만 하므로, 넣는 순서와 관계없이 묶음은 같다.
    PyMuPDF는 이것을 할 때마다 남은 네모 전체를 훑어서(떨어진 점 4천 개면 수천만 번) 수십 초 걸린다.
    여기서는 쪽을 GRID_CELL 격자로 나눠 묶음 영역 근처 칸의 네모만 본다.
    window(쪽 영역 등) 밖으로 나간 네모는 가장자리 칸에 넣는다. (아주 큰 도형도 칸 수가 한정되게. 결과는 같다)
    """
    gx0, gy0 = int(window.x0 // GRID_CELL) - 1, int(window.y0 // GRID_CELL) - 1
    gx1, gy1 = int(window.x1 // GRID_CELL) + 1, int(window.y1 // GRID_CELL) + 1

    def cells(x0, y0, x1, y1):
        cx0, cx1 = (min(max(int(v // GRID_CELL), gx0), gx1) for v in (x0, x1))
        cy0, cy1 = (min(max(int(v // GRID_CELL), gy0), gy1) for v in (y0, y1))
        return ((cx, cy) for cx in range(cx0, cx1 + 1) for cy in range(cy0, cy1 + 1))

    order = sorted(range(len(boxes)), key=lambda i: (boxes[i][3], boxes[i][0]))
    grid = defaultdict(list)
    for i, b in enumerate(boxes):
        for c in cells(*b):
            grid[c].append(i)
    alive = [True] * len(boxes)
    out = []
    for s in order:
        if not alive[s]:
            continue
        alive[s] = False
        x0, y0, x1, y1 = boxes[s]
        members, grew = [s], True
        while grew:   # 영역 근처 칸을 한 번 다 볼 동안 아무것도 넣지 않았으면 끝
            grew = False
            for c in cells(x0 - tol, y0 - tol, x1 + tol, y1 + tol):
                for j in grid.get(c, ()):
                    if not alive[j]:
                        continue
                    a = boxes[j]
                    if a[2] < x0 - tol or a[0] > x1 + tol or a[3] < y0 - tol or a[1] > y1 + tol:
                        continue   # PyMuPDF are_neighbors 와 같은 비교
                    alive[j] = False
                    members.append(j)
                    x0, y0, x1, y1 = min(x0, a[0]), min(y0, a[1]), max(x1, a[2]), max(y1, a[3])
                    grew = True
        out.append(((x0, y0, x1, y1), members))
    return out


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


def _touching(a, b) -> bool:
    """두 네모(x0, y0, x1, y1)가 옆이나 위아래로 맞붙어 있는지. (틈은 CELL_GAP까지, 맞닿은 변이 짧은 쪽 길이의 절반 이상)"""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    side = ((abs(ax1 - bx0) <= CELL_GAP or abs(bx1 - ax0) <= CELL_GAP)
            and min(ay1, by1) - max(ay0, by0) > 0.5 * min(ay1 - ay0, by1 - by0))
    stacked = ((abs(ay1 - by0) <= CELL_GAP or abs(by1 - ay0) <= CELL_GAP)
               and min(ax1, bx1) - max(ax0, bx0) > 0.5 * min(ax1 - ax0, bx1 - bx0))
    return side or stacked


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


def _nearest(lines: list[float], v: float) -> int:
    """v 에 가장 가까운 칸 경계의 번호."""
    return min(range(len(lines)), key=lambda i: abs(lines[i] - v))


class _LegendItem(NamedTuple):
    swatch: pymupdf.Rect   # 색 칸 (꺾은선 범례는 짧은 선)
    area: pymupdf.Rect     # 색 칸 + 그 옆 글자
    color: tuple


def _color(c) -> tuple | None:
    return tuple(round(v, 2) for v in c) if c else None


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


def _gap(a, b) -> float:
    """두 영역 사이의 거리 (겹치면 0)."""
    dx = max(b.x0 - a.x1, a.x0 - b.x1, 0)
    dy = max(b.y0 - a.y1, a.y0 - b.y1, 0)
    return (dx * dx + dy * dy) ** 0.5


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


def _iou(a, b) -> float:
    """두 영역이 얼마나 같은 자리인지 (겹친 넓이 / 합친 넓이)."""
    inter = (a & b).get_area()
    return inter / ((a | b).get_area() or 1)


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
