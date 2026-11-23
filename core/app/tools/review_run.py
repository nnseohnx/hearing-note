"""원본 ↔ 변환 결과 비교 화면 만들기: PDF를 실제로 변환하고, 원본 그림·수식·쪽 이미지 옆에 바뀐 문장을 나란히 보여 준다.

실행 (core 폴더에서):
  poetry run python -m app.tools.review_run <PDF 또는 PDF가 든 폴더> [...] --out <결과 폴더> [--effort high]

  --effort  Claude 호출의 effort 를 이 값으로 바꿔서 부른다 (low|medium|high|xhigh|max). 주지 않으면 코드에 적힌 값 그대로.

결과 폴더에 생기는 것
  <PDF 이름>_결과.json 변환 결과 글 (그림 이미지는 뺌)
  <PDF 이름>_비교.html  쪽마다: 원본 쪽 이미지(접힘), 그림(AI가 받은 그림 ↔ 요약·자세히·값 표·확인 필요),
                       표(뽑은 칸 ↔ 요약 문장), 수식(원본에서 잘라 낸 자리 ↔ 읽기 문장·뜻 고르기), 그 항목의 Claude 호출 시간·비용
  호출기록.csv          Claude 호출마다 PDF, 쪽, 종류, 모델, effort, 시간, 토큰, 비용, stop_reason, 오류
  요약.json             PDF마다 걸린 시간, 호출 수, 토큰, 비용

사람이 결과를 원본과 대조해 맞는지 틀린지 확인하려고 쓰는 도구다. 서비스 화면(frontend)과 내려받기 HTML은 바꾸지 않는다.
요금은 PRICES 의 단가(달러 / 100만 토큰)로 계산한 어림값이다. 단가는 바뀔 수 있으니 청구서와 다르면 PRICES 를 고친다.
결과에는 강의자료 내용이 들어 있으니 저장소에 커밋하지 않는다.
"""
import argparse
import base64
import csv
import hashlib
import html
import json
import os
import pathlib
import time

import anthropic
import pymupdf
from anthropic.resources.messages import Messages

from app import config  # noqa: F401  (.env 를 읽는다)
from app.schemas.convert import ConvertResult
from app.services import pipeline
from app.services.figure_describe import DEFAULT_MODEL
from app.services.pdf_extract import extract

# 달러 / 100만 토큰 (입력, 출력). 2026-11 기준. Haiku 5.5 는 프롬프트 10만 토큰 이하 단가다 (그림 하나는 4천 토큰 안팎)
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0)}
PAGE_DPI = 80      # 원본 쪽 이미지 해상도 (작게: HTML 크기를 줄이려고)
CROP_DPI = 200     # 수식 자리를 잘라 낸 이미지 해상도
CROP_PAD = 6       # 수식 자리 둘레 여백 (pt)

DATA_SOURCE_TEXT = {"label": "그림에 적힌 숫자를 옮긴 값, 원본 글자로 확인함",
                    "estimate": "AI가 어림했거나 원본으로 확인하지 못한 값",
                    "none": "숫자 없음"}
CHOSEN_BY_TEXT = {"rule": "규칙으로 읽음 (뜻이 갈리는 기호 없음)",
                  "context": "AI가 쪽 글을 보고 뜻을 고름",
                  "neutral": "뜻을 고르지 못해 기본(중립) 읽기로 둠"}


class _Recorder:
    """Claude 호출을 감싸서 시간·토큰을 적는다. 지금 무엇(어느 그림, 어느 쪽의 수식)을 하는 중인지도 함께 적는다."""

    def __init__(self, effort: str | None):
        self.effort = effort
        self.calls: list[dict] = []
        self.pdf = ""
        self.what: tuple = ("", None)   # ("그림", 그림 지문) 또는 ("수식", 쪽 번호)
        self._orig = Messages.create

    def install(self):
        rec = self

        def create(this, *args, **kwargs):
            oc = dict(kwargs.get("output_config") or {})
            effort_in_code = oc.get("effort", "")
            if rec.effort:
                oc["effort"] = rec.effort
                kwargs["output_config"] = oc
            row = {"pdf": rec.pdf, "kind": rec.what[0], "key": rec.what[1], "model": kwargs.get("model", ""),
                   "effort_in_code": effort_in_code, "effort_used": oc.get("effort", ""),
                   "sec": 0.0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "stop_reason": "", "error": ""}
            t0 = time.perf_counter()
            try:
                resp = rec._orig(this, *args, **kwargs)
            except Exception as e:
                row.update(sec=round(time.perf_counter() - t0, 1), error=type(e).__name__)   # 오류 글에는 내용이 섞일 수 있어 이름만
                rec.calls.append(row)
                print(f"  [호출 {len(rec.calls):>3}] {row['kind']} 실패 {row['sec']}초 ({row['error']})", flush=True)
                raise
            price = PRICES.get(resp.model) or PRICES.get(row["model"])
            cost = (resp.usage.input_tokens * price[0] + resp.usage.output_tokens * price[1]) / 1e6 if price else 0.0
            row.update(sec=round(time.perf_counter() - t0, 1), input_tokens=resp.usage.input_tokens,
                       output_tokens=resp.usage.output_tokens, cost_usd=round(cost, 6), stop_reason=resp.stop_reason,
                       model=resp.model)
            rec.calls.append(row)
            print(f"  [호출 {len(rec.calls):>3}] {row['kind']} {row['sec']:>5}초  입력 {row['input_tokens']:>5} / "
                  f"출력 {row['output_tokens']:>5} 토큰  ${cost:.5f}  {resp.stop_reason}", flush=True)
            return resp
        Messages.create = create

        orig_figure, orig_math = pipeline.describe, pipeline.describe_formulas
        page_counter = {"n": 0}

        def figure(png, *a, **k):
            rec.what = ("그림", hashlib.sha256(png).hexdigest())
            return orig_figure(png, *a, **k)

        def formulas(*a, **k):   # pipeline 은 쪽마다 한 번씩 차례로 부른다
            page_counter["n"] += 1
            rec.what = ("수식", page_counter["n"])
            return orig_math(*a, **k)

        def reset():
            page_counter["n"] = 0
        self.reset = reset
        pipeline.describe, pipeline.describe_formulas = figure, formulas
        self._restore = (orig_figure, orig_math)

    def uninstall(self):
        Messages.create = self._orig
        pipeline.describe, pipeline.describe_formulas = self._restore

    def of(self, pdf: str, kind: str, key) -> list[dict]:
        return [c for c in self.calls if c["pdf"] == pdf and c["kind"] == kind and c["key"] == key]


def _e(s) -> str:
    return html.escape(str(s), quote=True)


def _png(pix_bytes: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(pix_bytes).decode()


def _calls_text(calls: list[dict]) -> str:
    if not calls:
        return "Claude 호출 없음"
    sec = sum(c["sec"] for c in calls)
    cost = sum(c["cost_usd"] for c in calls)
    tok_in = sum(c["input_tokens"] for c in calls)
    tok_out = sum(c["output_tokens"] for c in calls)
    fails = sum(1 for c in calls if c["error"])
    out = f"Claude 호출 {len(calls)}번, {sec:.1f}초, 입력 {tok_in:,} / 출력 {tok_out:,} 토큰, ${cost:.5f}"
    return out + (f", 실패 {fails}번" if fails else "")


def _table_html(rows: list[list[str]], caption: str, row_header: bool = True) -> str:
    if not rows:
        return ""
    head = "".join(f'<th scope="col">{_e(c)}</th>' for c in rows[0])
    body = ""
    for r in rows[1:]:
        cells = "".join((f'<th scope="row">{_e(c)}</th>' if j == 0 and row_header else f"<td>{_e(c)}</td>")
                        for j, c in enumerate(r))
        body += f"<tr>{cells}</tr>"
    return f"<table><caption>{_e(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _dl(items: list[tuple[str, str]]) -> str:
    """(이름, 이미 escape 한 HTML) 목록 → <dl>. 값이 빈 것은 뺀다."""
    return "<dl>" + "".join(f"<dt>{_e(k)}</dt><dd>{v}</dd>" for k, v in items if v) + "</dl>"


def _figure_html(page_no: int, f: dict, calls: list[dict]) -> tuple[str, list[str]]:
    anchor = f"p{page_no}-f{f['no']}"
    todo = []
    warn = ""
    if f.get("warn"):
        warn = f"원본에 없는 숫자: {_e(', '.join(f['warn']))}"
        todo.append(f'<a href="#{anchor}">{page_no}쪽 그림 {f["no"]}</a>: 확인 필요 숫자 {_e(", ".join(f["warn"]))}')
    checks = "".join(f"<li>{_e(c)}</li>" for c in f.get("checks", []))
    if checks:
        todo.append(f'<a href="#{anchor}">{page_no}쪽 그림 {f["no"]}</a>: 설명과 값 표가 맞지 않는 곳')
    data = _table_html(f.get("data") or [], f"그림 {f['no']}에서 읽은 값 ({DATA_SOURCE_TEXT.get(f.get('data_source'), '')})")
    same = f"{f['same_as']['page']}쪽 그림 {f['same_as']['no']}과 같은 그림 (설명을 다시 씀)" if f.get("same_as") else ""
    based = f"{f['based_on']['page']}쪽 그림 {f['based_on']['no']}과 같은 원본에서 잘라 낸 그림" if f.get("based_on") else ""
    right = _dl([
        ("요약", _e(f.get("summary", ""))),
        ("자세히", _e(f.get("detail", ""))),
        ("달라진 점", _e(f.get("changes", ""))),
        ("값 표", data),
        ("확인 필요", f'<strong class="warn">{warn}</strong>' if warn else ""),
        ("설명과 값 표가 맞지 않는 곳", f"<ul>{checks}</ul>" if checks else ""),
        ("근거 문장 (원본에서 확인함)", "<ul>" + "".join(f"<li>{_e(x)}</li>" for x in f.get("evidence", [])) + "</ul>"
         if f.get("evidence") else ""),
        ("근거 문장을 원본에서 찾지 못해 뺀 개수", _e(f.get("evidence_dropped") or "")),
        ("그림 속 글자 (PDF에서 뽑음)", _e(" / ".join(f.get("inner_text", [])))),
        ("같은 그림", _e(same or based)),
        ("안내", _e(f.get("note") or "")),
        ("AI 호출", _e(_calls_text(calls))),
    ])
    left = (f'<figure><img src="{f.get("img", "")}" alt="{page_no}쪽 그림 {f["no"]}의 원본 (AI가 받은 그림)">'
            f"<figcaption>AI가 받은 그림 (원본에서 잘라 냄)</figcaption></figure>")
    title = f"그림 {f['no']} ({f.get('kind', '')})" + (f": {f['caption']}" if f.get("caption") else "")
    return (f'<section class="item"><h3 id="{anchor}">{_e(title)}</h3>'
            f'<div class="pair"><div class="orig">{left}</div><div class="said">{right}</div></div></section>'), todo


def _formula_html(page_no: int, m: dict, crop: str, calls: list[dict]) -> tuple[str, list[str]]:
    anchor = f"p{page_no}-m{m['no']}"
    todo = []
    choices = ""
    for c in m.get("choices", []):
        cands = "".join(f"<li>{'<strong>[고름]</strong> ' if c.get('chosen') == i else ''}{_e(x['meaning'])}: "
                        f"{_e(x['reading'])}</li>" for i, x in enumerate(c.get("candidates", [])))
        why = (f"근거: {_e(c['evidence'])}" if c.get("evidence") else "") + (f" 이유: {_e(c['reason'])}" if c.get("reason") else "")
        choices += (f"<li>기호 {_e(c.get('symbol', ''))} (기본 읽기: {_e(c.get('neutral', ''))})<ul>{cands}</ul>"
                    f"{('<p>' + why + '</p>') if why else ''}</li>")
    if m.get("chosen_by") == "neutral":
        todo.append(f'<a href="#{anchor}">{page_no}쪽 수식 {m["no"]}</a>: 뜻을 고르지 못함')
    if m.get("unknown"):
        todo.append(f'<a href="#{anchor}">{page_no}쪽 수식 {m["no"]}</a>: 규칙에 없는 기호 {_e(", ".join(m["unknown"]))}')
    right = _dl([
        ("읽기 문장", f"<strong>{_e(m.get('reading', ''))}</strong>"),
        ("찾은 식 (규칙이 읽은 원문)", f"<code>{_e(m.get('latex', ''))}</code>"),
        ("이 식이 들어 있던 줄", _e(m.get("source", ""))),
        ("뜻 고르기", _e(CHOSEN_BY_TEXT.get(m.get("chosen_by"), m.get("chosen_by", "")))),
        ("뜻이 갈리는 기호와 후보", f"<ol>{choices}</ol>" if choices else ""),
        ("규칙에 없는 기호", _e(", ".join(m.get("unknown", [])))),
        ("AI 호출 (이 쪽 수식 전체)", _e(_calls_text(calls)) if m.get("choices") else ""),
    ])
    left = (f'<figure><img src="{crop}" alt="{page_no}쪽 수식 {m["no"]}의 원본 자리"><figcaption>원본에서 잘라 낸 자리</figcaption></figure>'
            if crop else "<p>원본 자리를 찾지 못했습니다.</p>")
    return (f'<section class="item"><h3 id="{anchor}">수식 {m["no"]}</h3>'
            f'<div class="pair"><div class="orig">{left}</div><div class="said">{right}</div></div></section>'), todo


def _table_item_html(page_no: int, t: dict) -> str:
    sentences = "".join(f"<li>{_e(s)}</li>" for s in t.get("sentences", []))
    title = f"표 {t['no']}" + (f": {t['title']}" if t.get("title") else "")
    return (f'<section class="item"><h3 id="p{page_no}-t{t["no"]}">{_e(title)}</h3>'
            f"<p><strong>요약:</strong> {_e(t.get('summary', ''))}</p>"
            + _table_html(t.get("rows", []), f"표 {t['no']}: PDF에서 뽑은 칸 (원본 쪽 이미지와 대조)", t.get("row_header", True))
            + (f"<details><summary>한 줄씩 읽는 문장</summary><ul>{sentences}</ul></details>" if sentences else "")
            + "</section>")


STYLE = """
:root { color-scheme: light dark; --fg:#111; --bg:#fff; --muted:#555; --line:#bbb; --warn:#a40000; --box:#f4f4f4; }
@media (prefers-color-scheme: dark) { :root { --fg:#eee; --bg:#121212; --muted:#bbb; --line:#555; --warn:#ff8a80; --box:#1e1e1e; } }
body { font-family: system-ui, sans-serif; color: var(--fg); background: var(--bg); line-height: 1.6; margin: 0 auto;
       max-width: 1200px; padding: 16px; }
h2 { border-top: 2px solid var(--line); padding-top: 12px; margin-top: 40px; }
.pair { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.3fr); gap: 16px; align-items: start; }
@media (max-width: 760px) { .pair { grid-template-columns: 1fr; } }
.orig img, .page img { max-width: 100%; height: auto; border: 1px solid var(--line); background: #fff; }
.item { background: var(--box); padding: 8px 12px; border-radius: 6px; margin: 12px 0; }
dt { font-weight: 700; margin-top: 6px; } dd { margin: 0 0 4px 0; }
table { border-collapse: collapse; margin: 6px 0; } th, td { border: 1px solid var(--line); padding: 2px 8px; text-align: left; }
caption { text-align: left; color: var(--muted); }
.warn { color: var(--warn); } .muted { color: var(--muted); }
a:focus, summary:focus { outline: 3px solid #1a73e8; outline-offset: 2px; }
"""


def render(name: str, result: dict, pages, doc, rec: _Recorder, stats: dict) -> str:
    """비교 화면 HTML 한 장. pages: extract() 결과(수식 자리를 잘라 내려고), doc: 열어 둔 PDF(쪽 이미지를 그리려고)."""
    body, todo = [], []
    by_number = {pg.number: pg for pg in pages}   # 결과에는 찾은 것이 없는 쪽이 빠져 있어서, 순서가 아니라 쪽 번호로 짝짓는다
    for p in result["pages"]:
        src = by_number[p["number"]]
        page = doc[p["number"] - 1]
        thumb = _png(page.get_pixmap(dpi=PAGE_DPI).tobytes("png"))
        part = [f'<h2 id="p{p["number"]}">{p["number"]}쪽: {_e(p.get("title") or "(제목 없음)")}</h2>',
                f'<details class="page"><summary>원본 {p["number"]}쪽 전체 보기</summary>'
                f'<img src="{thumb}" alt="원본 {p["number"]}쪽 전체"></details>']
        notices = "".join(f"<li>[{_e(n.get('level', ''))}] {_e(n.get('message', ''))}"
                          + (f" ({_e(', '.join(n['items']))})" if n.get("items") else "") + "</li>"
                          for n in p.get("notices", []))
        if notices:
            part.append(f"<p><strong>이 쪽의 알림</strong></p><ul>{notices}</ul>")
            if any(n.get("level") == "error" for n in p.get("notices", [])):
                todo.append(f'<a href="#p{p["number"]}">{p["number"]}쪽</a>: 오류 알림')
        if not (p.get("figures") or p.get("tables") or p.get("formulas")):
            part.append('<p class="muted">찾은 그림·표·수식이 없습니다.</p>')
        for f in p.get("figures", []):
            key = hashlib.sha256(base64.b64decode(f["img"].split(",", 1)[1])).hexdigest() if f.get("img") else None
            html_, t = _figure_html(p["number"], f, rec.of(name, "그림", key) if key else [])
            part.append(html_)
            todo += t
        for t in p.get("tables", []):
            part.append(_table_item_html(p["number"], t))
        math_calls = rec.of(name, "수식", p["number"])
        for m, fm in zip(p.get("formulas", []), src.formulas):
            crop = ""
            if fm.bbox:
                r = (pymupdf.Rect(fm.bbox) + (-CROP_PAD, -CROP_PAD, CROP_PAD, CROP_PAD)) & page.rect
                if not r.is_empty:
                    crop = _png(page.get_pixmap(clip=r, dpi=CROP_DPI).tobytes("png"))
            html_, t = _formula_html(p["number"], m, crop, math_calls)
            part.append(html_)
            todo += t
        for d in p.get("decorations", []):
            part.append(f'<p class="muted">장식으로 본 그림 {d["no"]}: {_e(d.get("summary", ""))}</p>')
        body.append("\n".join(part))
    head = (f"<p>모델 {_e(stats['model'])}, effort {_e(stats['effort'])} · 변환 {stats['sec']:.1f}초 · "
            f"{_e(_calls_text(stats['calls']))} · 그림 {result['n_figures']}개, 표 {result['n_tables']}개, "
            f"수식 {result['n_formulas']}개, {result['n_pages']}쪽</p>"
            "<p class=\"muted\">왼쪽은 원본에서 잘라 낸 것, 오른쪽은 변환 결과입니다. 표는 원본 쪽 이미지(각 쪽 맨 위, 접힘)와 대조하세요. "
            "요금은 단가로 계산한 어림값입니다.</p>")
    todo_html = ("<ul>" + "".join(f"<li>{t}</li>" for t in todo) + "</ul>") if todo else "<p>표시된 것이 없습니다.</p>"
    return (f'<!doctype html><html lang="ko"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{_e(name)} 비교</title><style>{STYLE}</style></head><body><main>"
            f"<h1>{_e(name)}: 원본과 변환 결과 비교</h1>{head}"
            f"<h2>먼저 확인할 것</h2>{todo_html}" + "\n".join(body) + "</main></body></html>")


def _pdfs(args: list[str]) -> list[pathlib.Path]:
    out = []
    for a in args:
        p = pathlib.Path(a)
        out += sorted(p.glob("*.pdf")) if p.is_dir() else [p]
    return out


def main(argv: list[str] | None = None, run_fn=None) -> list[dict]:
    """PDF마다 변환하고 비교 화면을 쓴다. PDF별 요약 목록을 돌려준다(시험용). run_fn: 시험에서 바꿔 넣는 변환 함수."""
    ap = argparse.ArgumentParser(description="원본 ↔ 변환 결과 비교 화면 만들기")
    ap.add_argument("pdfs", nargs="+", help="PDF 파일 또는 PDF가 든 폴더")
    ap.add_argument("--out", type=pathlib.Path, required=True, help="결과를 둘 폴더")
    ap.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"], help="Claude 호출의 effort 를 이 값으로")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    rec = _Recorder(args.effort)
    rec.install()
    summary = []
    try:
        for pdf in _pdfs(args.pdfs):
            rec.pdf, rec.what = pdf.name, ("", None)
            rec.reset()
            print(f"\n=== 변환 시작: {pdf.name} ===", flush=True)
            t0 = time.perf_counter()
            raw = (run_fn or pipeline.run)(str(pdf), pdf.stem)
            sec = time.perf_counter() - t0
            result = ConvertResult.model_validate(raw).model_dump()   # 실제 서비스와 같은 모양 검사
            calls = [c for c in rec.calls if c["pdf"] == pdf.name]
            stats = {"model": os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL, "effort": args.effort or "코드에 적힌 값",
                     "sec": sec, "calls": calls}
            with pymupdf.open(pdf) as doc:
                page_html = render(pdf.name, result, extract(str(pdf)), doc, rec, stats)
            path = args.out / f"{pdf.stem}_비교.html"
            path.write_text(page_html, encoding="utf-8")
            plain = json.loads(json.dumps(result))   # 그림 이미지는 빼고 결과 글만 남긴다 (나중에 다시 살펴보려고)
            for p in plain["pages"]:
                for f in p.get("figures", []) + p.get("decorations", []):
                    f.pop("img", None)
            (args.out / f"{pdf.stem}_결과.json").write_text(json.dumps(plain, ensure_ascii=False, indent=1), encoding="utf-8")
            s = {"pdf": pdf.name, "sec": round(sec, 1), "calls": len(calls),
                 "input_tokens": sum(c["input_tokens"] for c in calls), "output_tokens": sum(c["output_tokens"] for c in calls),
                 "cost_usd": round(sum(c["cost_usd"] for c in calls), 6), "errors": sum(1 for c in calls if c["error"]),
                 "figures": result["n_figures"], "tables": result["n_tables"], "formulas": result["n_formulas"],
                 "pages": result["n_pages"]}
            summary.append(s)
            print(f"=== 끝: {pdf.name}  {sec:.1f}초, {_calls_text(calls)} → {path}", flush=True)
    finally:
        rec.uninstall()
    keys = ["pdf", "kind", "key", "model", "effort_in_code", "effort_used", "sec", "input_tokens", "output_tokens",
            "cost_usd", "stop_reason", "error"]
    with open(args.out / "호출기록.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for c in rec.calls:   # 그림 지문은 길어서 앞 12자만
            w.writerow({**c, "key": str(c["key"])[:12] if c["kind"] == "그림" else c["key"]})
    (args.out / "요약.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(s["cost_usd"] for s in summary)
    print(f"\n합계: {len(summary)}개 PDF, 호출 {len(rec.calls)}번, ${total:.5f} (모델 단가 기준 어림값)")
    print(f"결과 폴더: {args.out}")
    return summary


if __name__ == "__main__":
    print(f"anthropic SDK {anthropic.__version__}")
    main()
