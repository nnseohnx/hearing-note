"""쪽의 글 줄 읽기: 빈칸 글자가 없는 PDF의 띄어쓰기 되살리기, 머리말·꼬리말 찾기, 쪽 제목 고르기.

전체 흐름과 판단 규칙은 pdf_extract.py 맨 위 설명에 있다.
"""
from collections import defaultdict
import re
import pymupdf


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
