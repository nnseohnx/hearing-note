"""data/tables 의 AI Hub 표 표본으로 표 인식을 채점한다. (정답: 같은 이름의 .html 표, 참고: .json 라벨의 행·열 수)

실행 (core 폴더에서):
  poetry run python -m app.tools.eval_tables              표 인식 채점 (AI 키 필요 없음, 무료)
  poetry run python -m app.tools.eval_tables --image 5    표 이미지 5개를 Claude로 설명하게 해서 채점 (키 필요, 요금 발생)
  --src (표본 폴더)  --out (결과 폴더) 로 다른 폴더를 쓸 수 있다.
결과: data/results/표인식_평가.csv, data/results/표이미지_평가.csv (엑셀로 열기)

두 가지를 본다.
1) 표 인식 (기본): 정답 .html 표를 글자가 살아 있는 PDF로 그려서 Core(pdf_extract)에 넣고, 찾은 표를 정답 칸과 비교한다.
   강의자료 PDF 속 '글자로 된 표'를 얼마나 잘 읽는지 보는 것이다. 실제 강의 PDF와 표를 그리는 방식이 달라서
   점수가 같다고 장담할 수는 없다. (실제 강의자료는 run_testset 으로 따로 본다)
   PDF를 그리는 pymupdf Story 는 칸이 모두 빈 열을 폭 0으로 그린다. 그래서 그린 PDF가 원본 이미지와 다를 수 있다.
2) 표 이미지 (--image N): 표 .jpg 를 PDF 한 쪽에 붙여 Core 전체 과정(pipeline.run)에 넣고,
   Claude가 만든 값 표·설명에 정답 칸이 얼마나 들어 있는지 본다. Claude는 같은 그림도 매번 조금 다르게 답하므로,
   개수가 적으면 점수가 운에 따라 흔들린다.

정답 .html 자체에 실수가 있는 표가 있다. 이런 표는 '정답_이상' 칸에 이유를 적는다.
  - 글자로 구분되지 않는 줄·열: 빈 줄, 빈 열, 합친 칸만 걸쳐 있는 줄·열(빈 칸과 합친 칸 때문에 생긴 가짜 열 등)
  - 줄마다 칸 수가 다름, 칸이 겹침, 라벨(.json)의 행·열 수와 크기가 다름
  찾은 크기가 '글자로 구분되지 않는 줄·열을 뺀 크기'와 같으면 크기_맞음에 'O(보정)'으로 따로 적는다. (그대로 같으면 'O')
  라벨의 행·열 수는 표시만 하고 맞음 판정에는 쓰지 않는다. 라벨도 틀린 것이 있어 사람이 원본 이미지를 보고 정한다.
"""
import argparse
import csv
import io
import json
import re
import sys
import tempfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

import pymupdf

from app.config import REPO_ROOT   # .env(ANTHROPIC_API_KEY)도 여기서 읽는다
from app.services.pdf_extract import extract

KINDS_HINT = "기본표 / 조합표 / 병합표"
PAGE_WIDTH = 842                       # 그린 PDF 쪽 너비 (A4 가로, pt)
PAGE_HEIGHTS = (842, 1400, 2400, 4000, 8000)   # 표가 한 쪽에 다 들어갈 때까지 늘려 본다 (표가 쪽을 넘으면 둘로 갈라진다)
PREFIX = 15                            # 이미지 시험에서 긴 칸은 앞 15글자만 비교 (AI가 긴 문장 끝을 줄여 써도 봐줌)
MIN_CELL = 2                           # 이미지 시험의 '설명이나 값 표 어딘가에'는 2글자 이상 칸만 센다 ('1', '-'는 어디에나 들어 있다)
AI_FAILED = "AI 설명을 만들지 못해"    # figure_describe 가 실패했을 때 note 에 남기는 말


def norm(text) -> str:
    """띄어쓰기·줄바꿈을 모두 뺀 글자. (PDF에서 읽으면 칸 안에서 줄이 바뀌어 띄어쓰기가 달라진다)"""
    return re.sub(r"\s+", "", text or "")


def multiset_hits(wanted: list[str], found: list[str]) -> int:
    """wanted 의 글자가 found 에 몇 개 있는지. 같은 글자도 found 에 있는 개수만큼만 센다."""
    pool = list(found)
    hit = 0
    for t in wanted:
        if t in pool:
            pool.remove(t)
            hit += 1
    return hit


# ---------------------------------------------------------------- 정답 읽기

@dataclass
class Answer:
    """정답 표. grid 는 합친 칸을 펼친 격자 (합친 칸의 왼쪽 위만 글자, 나머지 자리는 None, 칸이 없는 자리도 None)."""
    grid: list[list[str | None]]
    anchors: list[tuple[int, int, str]]          # 원래 칸 (줄, 열, 글자)
    owner: dict = field(default_factory=dict)    # (줄, 열) → 그 자리를 차지한 원래 칸의 번호 (anchors 의 순서)
    problems: list[str] = field(default_factory=list)   # 정답 .html 자체의 실수

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.grid), (len(self.grid[0]) if self.grid else 0)

    def _real_boundaries(self, rows: bool) -> int:
        """글자로 구분되는 줄(또는 열) 경계의 수. 경계 양쪽에 '글자가 있는 서로 다른 칸'이 한 번이라도 맞닿아 있어야 진짜 경계다.
        빈 줄·빈 열, 합친 칸만 걸쳐 있는 줄·열은 이웃과 구분되지 않는다."""
        n_rows, n_cols = self.shape
        lines, across = (n_rows, n_cols) if rows else (n_cols, n_rows)
        at = (lambda i, j: (i, j)) if rows else (lambda i, j: (j, i))
        # 칸이 하나도 없는 줄(<tr></tr>)은 건너뛰고 그 앞뒤 줄을 맞대어 본다
        kept = [i for i in range(lines) if any(at(i, j) in self.owner for j in range(across))]
        count = 0
        for i, k in zip(kept, kept[1:]):
            for j in range(across):
                a = self.owner.get(at(i, j))
                b = self.owner.get(at(k, j))
                if a is not None and b is not None and a != b and norm(self.anchors[a][2]) and norm(self.anchors[b][2]):
                    count += 1
                    break
        return count

    @property
    def trimmed_shape(self) -> tuple[int, int]:
        """글자로 구분되지 않는 줄·열을 뺀 크기."""
        if not self.cells:
            return 0, 0
        return self._real_boundaries(True) + 1, self._real_boundaries(False) + 1

    @property
    def cells(self) -> list[str]:
        """비어 있지 않은 원래 칸의 글자 (띄어쓰기 뺌)."""
        return [norm(t) for _, _, t in self.anchors if norm(t)]


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[dict]] = []
        self.cell: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            if not self.rows:
                self.rows.append([])
            self.cell = {"text": "", "rs": _span(a.get("rowspan")), "cs": _span(a.get("colspan"))}
            self.rows[-1].append(self.cell)

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"] += data


def _span(v) -> int:
    try:
        return max(1, int(v))
    except (TypeError, ValueError):
        return 1


def parse_answer(html: str) -> Answer:
    p = _TableParser()
    p.feed(html)
    owner: dict[tuple[int, int], int] = {}
    anchors = []
    overlap = False
    for r, row in enumerate(p.rows):
        c = 0
        for cell in row:
            while (r, c) in owner:
                c += 1
            anchors.append((r, c, cell["text"].strip()))
            for dr in range(cell["rs"]):
                for dc in range(cell["cs"]):
                    if (r + dr, c + dc) in owner:
                        overlap = True   # 앞 칸의 합친 자리와 겹친다. 앞 칸을 그대로 둔다
                    else:
                        owner[(r + dr, c + dc)] = len(anchors) - 1
            c += cell["cs"]
    n_rows = max([r + 1 for r, _ in owner] + [len(p.rows)])
    n_cols = max((c + 1 for _, c in owner), default=0)
    grid = [[None] * n_cols for _ in range(n_rows)]
    for i, (r, c, t) in enumerate(anchors):
        if owner.get((r, c)) == i:
            grid[r][c] = t

    a = Answer(grid, anchors, owner)
    if a.cells:
        tr, tc = a.trimmed_shape
        if n_rows > tr:
            a.problems.append(f"글자로 구분되지 않는 줄 {n_rows - tr}개(빈 줄·합친 칸만 걸친 줄)")
        if n_cols > tc:
            a.problems.append(f"글자로 구분되지 않는 열 {n_cols - tc}개(빈 열·합친 칸 때문에 생긴 열)")
    widths = {sum(1 for c in range(n_cols) if (r, c) in owner) for r in range(n_rows)} - {0}
    if len(widths) > 1:
        a.problems.append("줄마다 칸 수가 다름")
    if overlap:
        a.problems.append("칸이 겹침")
    return a


# ---------------------------------------------------------------- 채점

def score(answer: Answer, rows: list[list[str | None]] | None) -> dict:
    """찾은 표(rows)를 정답과 비교한다.
    - shape: "O"(정답 크기와 같음), "O(보정)"(글자로 구분되지 않는 줄·열을 뺀 크기와 같음), "X"
    - cells_hit: 정답의 (비어 있지 않은) 원래 칸 글자가 찾은 표의 어느 칸과 같은 수 (한 칸은 한 번만 짝지음)
    - pos_ok/pos_total: 크기가 정답과 똑같을 때, 원래 칸의 왼쪽 위 자리에 같은 글자가 있는 수"""
    rows = rows or []
    found = (len(rows), max((len(r) for r in rows), default=0))
    hit = multiset_hits(answer.cells, [norm(c) for r in rows for c in r if norm(c)])
    pos_ok = pos_total = 0
    if rows and found == answer.shape:
        for r, c, t in answer.anchors:
            if norm(t):
                pos_total += 1
                pos_ok += c < len(rows[r]) and norm(rows[r][c]) == norm(t)
    shape = "X"
    if rows and found == answer.shape:
        shape = "O"
    elif rows and found == answer.trimmed_shape:
        shape = "O(보정)"
    return {"found_shape": found, "shape": shape, "shape_ok": shape != "X",
            "cells_total": len(answer.cells), "cells_hit": hit, "pos_ok": pos_ok, "pos_total": pos_total}


# ---------------------------------------------------------------- 표본 읽기·PDF 만들기

@dataclass
class Item:
    kind: str     # 폴더 이름 (기본표 / 조합표 / 병합표)
    name: str
    html: Path
    jpg: Path

    def _meta(self) -> dict:
        try:
            label = json.loads(self.html.with_suffix(".json").read_text(encoding="utf-8"))
            return label.get("table_meta") or {}
        except (OSError, ValueError, AttributeError):
            return {}

    @property
    def title(self) -> str:
        return str(self._meta().get("table_meta.table_title") or "")

    @property
    def label_shape(self) -> tuple[int, int] | None:
        """라벨(.json)에 적힌 행·열 수. 없거나 숫자가 아니면 None."""
        m = self._meta()
        try:
            return int(m["table_meta.table_row_number"]), int(m["table_meta.table_column_number"])
        except (KeyError, TypeError, ValueError):
            return None


def load_items(src: Path) -> list[Item]:
    return [Item(h.parent.name, h.stem, h, h.with_suffix(".jpg")) for h in sorted(src.glob("*/*.html"))]


def label_problem(item: Item, answer: Answer) -> str:
    ls = item.label_shape
    if ls and ls != answer.shape:
        return f"라벨 행·열 수 {ls[0]}x{ls[1]}와 정답 크기 {answer.shape[0]}x{answer.shape[1]}가 다름"
    return ""


def render_pdf(html: str, path: Path) -> None:
    """정답 HTML 표를 글자가 살아 있는 PDF 한 쪽으로 그린다. (pymupdf 내장 한글 글꼴, 칸마다 테두리)
    가장 긴 쪽에도 다 들어가지 않으면 잘린 표로 채점하지 않도록 오류를 낸다."""
    body = re.search(r"<table.*</table>", html, re.S | re.I)
    archive = pymupdf.Archive()
    archive.add(pymupdf.Font("korea").buffer, "ko.ttf")
    css = ("@font-face {font-family: k; src: url(ko.ttf);} * {font-family: k; font-size: 9px;} "
           "table {border-collapse: collapse;} td, th {border: 1px solid black; padding: 2px;}")
    story = pymupdf.Story(html=f"<body>{body.group(0) if body else html}</body>", user_css=css, archive=archive)
    for height in PAGE_HEIGHTS:
        buf = io.BytesIO()
        writer = pymupdf.DocumentWriter(buf)
        device = writer.begin_page(pymupdf.Rect(0, 0, PAGE_WIDTH, height))
        more, _ = story.place(pymupdf.Rect(30, 30, PAGE_WIDTH - 30, height - 30))
        story.draw(device)
        writer.end_page()
        writer.close()
        if not more:
            path.write_bytes(buf.getvalue())
            return
        story.reset()
    raise ValueError(f"표가 너무 길어 한 쪽({PAGE_HEIGHTS[-1]}pt)에 다 그리지 못했습니다. 잘린 표로는 채점하지 않습니다.")


def image_pdf(jpg: Path, path: Path) -> None:
    """표 이미지를 PDF 한 쪽에 붙인다. (스캔·캡처한 표가 든 강의자료처럼 글자 정보가 없다)"""
    pix = pymupdf.Pixmap(str(jpg))
    w, h = pix.width * 0.75, pix.height * 0.75   # 96dpi 픽셀 → pt
    doc = pymupdf.open()
    page = doc.new_page(width=w + 60, height=h + 60)
    page.insert_image(pymupdf.Rect(30, 30, 30 + w, 30 + h), filename=str(jpg))
    doc.save(path)
    doc.close()


def spread(items: list[Item], n: int) -> list[Item]:
    """종류마다 돌아가며 n개 고른다. (같은 표본이면 늘 같은 것을 고른다)"""
    by: dict[str, list[Item]] = {}
    for it in items:
        by.setdefault(it.kind, []).append(it)
    picked = []
    while len(picked) < min(n, len(items)):
        for kind in sorted(by):
            if by[kind] and len(picked) < n:
                picked.append(by[kind].pop(0))
    return picked


def _write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _pct(a: int, b: int) -> str:
    return f"{a / b:.0%}" if b else "-"


def _xy(shape) -> str:
    return "x".join(map(str, shape)) if shape else "-"


# ---------------------------------------------------------------- 1) 표 인식

TEXT_HEADER = ["종류", "이름", "표제목", "찾은_표_수", "정답_크기", "라벨_크기", "찾은_크기", "크기_맞음", "칸_글자_맞음",
               "자리까지_맞은_칸", "정답_이상", "비고", "사람_판정(O/X)"]


def eval_text(items: list[Item], out: Path) -> dict:
    rows, by_kind = [], {}
    keys = ("n", "one", "exact", "adjusted", "cells", "hit", "odd", "error")
    with tempfile.TemporaryDirectory() as tmp:
        for i, it in enumerate(items, 1):
            error, tables, answer = "", [], Answer([], [])
            try:   # 표 하나가 실패해도 나머지는 채점하고, 실패는 결과(비고)에 남긴다
                html = it.html.read_text(encoding="utf-8")
                answer = parse_answer(html)
                pdf = Path(tmp) / f"{it.name}.pdf"
                render_pdf(html, pdf)
                tables = [t for p in extract(str(pdf)) for t in p.tables]
            except Exception as e:
                error = f"오류: {type(e).__name__}: {e}"
            problems = answer.problems + [p for p in [label_problem(it, answer)] if p]
            best = max(tables, key=lambda t: len(t.rows) * max((len(r) for r in t.rows), default=0), default=None)
            s = score(answer, best.rows if best else None)
            k = by_kind.setdefault(it.kind, dict.fromkeys(keys, 0))
            k["n"] += 1
            k["one"] += len(tables) == 1
            k["exact"] += s["shape"] == "O"
            k["adjusted"] += s["shape"] == "O(보정)"
            k["cells"] += s["cells_total"]
            k["hit"] += s["cells_hit"]
            k["odd"] += bool(problems)
            k["error"] += bool(error)
            rows.append([it.kind, it.name, it.title, len(tables), _xy(answer.shape), _xy(it.label_shape),
                         _xy(s["found_shape"]) if best else "-", s["shape"],
                         f"{s['cells_hit']}/{s['cells_total']}",
                         f"{s['pos_ok']}/{s['pos_total']}" if s["pos_total"] else "-",
                         ", ".join(problems), error, ""])
            print(f"[{i}/{len(items)}] {it.kind} {it.name}: 표 {len(tables)}개, 정답 {_xy(answer.shape)} / "
                  f"찾음 {_xy(s['found_shape'])} [{s['shape']}], 칸 {s['cells_hit']}/{s['cells_total']}"
                  + (f" (정답 이상: {', '.join(problems)})" if problems else "") + (f" {error}" if error else ""))
    _write_csv(out / "표인식_평가.csv", TEXT_HEADER, rows)
    print("\n=== 표 인식 (종류별) ===")
    total = dict.fromkeys(keys, 0)
    for kind, k in by_kind.items():
        print(f"{kind}: 표 1개 찾음 {k['one']}/{k['n']}, 크기 맞음 {k['exact'] + k['adjusted']}/{k['n']}"
              f"(그대로 {k['exact']}, 보정 {k['adjusted']}), 칸 글자 맞음 {k['hit']}/{k['cells']} "
              f"({_pct(k['hit'], k['cells'])}), 정답 이상 {k['odd']}개" + (f", 오류 {k['error']}개" if k["error"] else ""))
        for key in keys:
            total[key] += k[key]
    total["shape"] = total["exact"] + total["adjusted"]
    print(f"전체: 표 1개 찾음 {total['one']}/{total['n']}, 크기 맞음 {total['shape']}/{total['n']} "
          f"({_pct(total['shape'], total['n'])}, 그대로 {total['exact']} · 보정 {total['adjusted']}), "
          f"칸 글자 맞음 {total['hit']}/{total['cells']} ({_pct(total['hit'], total['cells'])}), 정답 이상 {total['odd']}개"
          + (f", 오류 {total['error']}개" if total["error"] else ""))
    print("결과:", out / "표인식_평가.csv")
    return total


# ---------------------------------------------------------------- 2) 표 이미지 (Claude)

IMAGE_HEADER = ["종류", "이름", "표제목", "상태", "그림_수", "AI_종류", "AI_요약", "AI_상세", "AI_값표", "값_출처",
                "값표에_칸_그대로", "설명이나_값표에_칸(2글자이상)", "빠진_칸(앞15자)", "확인필요_숫자", "안내", "쪽_알림",
                "비고", "사람_판정(O/X)"]


def _state(result: dict | None, figs: list[dict], error: str) -> str:
    """채점 줄의 상태. '정상'이 아닌 줄은 평균에 넣지 않는다."""
    if error:
        return "오류"
    if not figs:
        return "장식으로 판단" if result and result.get("n_decorations") else "그림 없음"
    if AI_FAILED in (figs[0].get("note") or ""):
        return "AI 실패"
    return "정상" if len(figs) == 1 else f"정상(그림 {len(figs)}개 중 첫째)"


def eval_image(items: list[Item], n: int, out: Path) -> dict:
    from app.services.figure_describe import _provider
    from app.services.pipeline import run
    if _provider() is None:
        sys.exit("AI 키가 없습니다. 저장소 맨 위 .env 에 ANTHROPIC_API_KEY 를 넣어 주세요. (ENV.template.md)")
    with_jpg = [it for it in items if it.jpg.exists()]
    if len(with_jpg) < len(items):
        print(f"이미지(.jpg)가 없는 표본 {len(items) - len(with_jpg)}개는 건너뜁니다.")
    picked = spread(with_jpg, n)
    rows = []
    total = {"n": 0, "ok": 0, "cells": 0, "in_table": 0, "long": 0, "anywhere": 0, "warn": 0}
    with tempfile.TemporaryDirectory() as tmp:
        for i, it in enumerate(picked, 1):
            error, result, figs, notices, cells = "", None, [], [], []
            try:   # 한 표본이 실패해도 나머지는 채점한다. (요금을 낸 결과를 잃지 않게 한 줄마다 csv 를 쓴다)
                cells = parse_answer(it.html.read_text(encoding="utf-8")).cells
                pdf = Path(tmp) / f"{it.name}.pdf"
                image_pdf(it.jpg, pdf)
                result = run(str(pdf), "강의자료")
                figs = [f for p in result["pages"] for f in p["figures"]]
                notices = [m["message"] for p in result["pages"] for m in p.get("notices", [])]
            except Exception as e:
                error = f"오류: {type(e).__name__}: {e}"
            state = _state(result, figs, error)
            f = figs[0] if figs else {}
            data = f.get("data") or []
            in_table = [norm(c) for r in data for c in r]
            said = norm(f"{f.get('summary', '')} {f.get('detail', '')} {' '.join(in_table)}")
            long_cells = [c for c in cells if len(c) >= MIN_CELL]
            n_table = multiset_hits(cells, in_table)                       # 값 표에 칸 글자 그대로
            n_any = sum(1 for c in long_cells if c[:PREFIX] in said)       # 설명이나 값 표 어딘가에 (앞 15글자)
            missed = [c[:PREFIX] for c in long_cells if c[:PREFIX] not in said]
            warn = f.get("warn") or []
            total["n"] += 1
            if state.startswith("정상"):
                total["ok"] += 1
                total["cells"] += len(cells)
                total["in_table"] += n_table
                total["long"] += len(long_cells)
                total["anywhere"] += n_any
                total["warn"] += len(warn)
            rows.append([it.kind, it.name, it.title, state, len(figs), f.get("kind", ""), f.get("summary", ""),
                         f.get("detail", ""), json.dumps(data, ensure_ascii=False), f.get("data_source", ""),
                         f"{n_table}/{len(cells)}", f"{n_any}/{len(long_cells)}", " | ".join(missed),
                         ", ".join(warn), f.get("note") or "", " / ".join(notices), error, ""])
            _write_csv(out / "표이미지_평가.csv", IMAGE_HEADER, rows)
            print(f"[{i}/{len(picked)}] {it.kind} {it.name} [{state}]: 종류 '{f.get('kind', '-')}', 값 표 {len(data)}줄, "
                  f"칸 그대로 {n_table}/{len(cells)}, 어딘가에 {n_any}/{len(long_cells)}, 확인 필요 숫자 {len(warn)}개"
                  + (f" {error}" if error else ""))
    if not picked:
        _write_csv(out / "표이미지_평가.csv", IMAGE_HEADER, rows)
    print(f"\n=== 표 이미지 ({total['n']}개 중 정상 {total['ok']}개만 셈) ===")
    print(f"값 표에 칸 그대로 {total['in_table']}/{total['cells']} ({_pct(total['in_table'], total['cells'])}), "
          f"설명이나 값 표 어딘가에(2글자 이상 칸) {total['anywhere']}/{total['long']} ({_pct(total['anywhere'], total['long'])}), "
          f"확인 필요 숫자 {total['warn']}개")
    if total["ok"] < total["n"]:
        print(f"정상이 아닌 {total['n'] - total['ok']}개는 csv 의 '상태'와 '비고' 칸을 보세요.")
    print("결과:", out / "표이미지_평가.csv")
    return total


def _positive(v: str) -> int:
    n = int(v)
    if n < 0:
        raise argparse.ArgumentTypeError("0 이상의 수를 넣어 주세요.")
    return n


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="data/tables 표본으로 표 인식을 채점합니다.")
    ap.add_argument("--src", type=Path, default=REPO_ROOT / "data" / "tables",
                    help=f"표본 폴더 (그 아래 {KINDS_HINT} 폴더에 같은 이름의 .jpg/.html/.json)")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "data" / "results", help="결과 csv 폴더")
    ap.add_argument("--image", type=_positive, default=0, metavar="N",
                    help="표 이미지 N개를 Claude로 채점 (키 필요, 요금 발생). 0이면 표 인식만")
    args = ap.parse_args(argv)
    items = load_items(args.src)
    if not items:
        sys.exit(f"표본이 없습니다: {args.src} (그 아래 종류별 폴더에 .html 정답이 있어야 합니다)")
    if args.image:
        eval_image(items, args.image, args.out)
    else:
        eval_text(items, args.out)


if __name__ == "__main__":
    main()
