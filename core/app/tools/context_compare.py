"""맥락 포함 vs 미포함 그림 설명 블라인드 비교 실험 도구.

계획서 정량 목표 "맥락 포함 설명 선호율 70% 이상"을 재려고 쓴다. 서비스 화면과 API는 바꾸지 않는다.
같은 그림을 두 번 설명시킨다.
  - 맥락 포함: 서비스와 똑같이 강의 제목, 캡션, 이 쪽·앞뒤 쪽 글, 그림 속 글자를 함께 준다.
  - 맥락 미포함: 그림과 그림 속 글자만 준다. (figure_describe.PROMPT_NO_CONTEXT)
두 설명을 문항마다 무작위로 A·B에 섞어서, 평가자가 어느 쪽이 맥락 포함인지 모르게 고르게 한다.

실행 (core 폴더에서)
  1) 설명 만들기 (Claude를 그림마다 2번 부른다. 키가 있어야 한다)
     poetry run python -m app.tools.context_compare run <PDF 또는 PDF가 든 폴더> [...] --out <결과 폴더> [--max 40] [--seed 1]
  2) 평가자마다 평가지.csv 를 복사해(예: 평가지_평가자1.csv) '선호' 칸에 A, B, 같음 중 하나를 적는다.
     평가지.html 을 브라우저로 열면 그림과 두 설명을 나란히 볼 수 있다.
  3) 채점
     poetry run python -m app.tools.context_compare score --key <결과 폴더>/짝_정답.csv <평가지_평가자1.csv> [...]

결과 폴더에 생기는 것
  평가지.html   문항마다 그림, 그 쪽의 글(접힘), 설명 A, 설명 B. 평가자에게 준다
  평가지.csv    문항, PDF, 쪽, 그림 파일, A·B 요약과 자세히, 빈 '선호'·'메모' 칸. 평가자에게 준다
  그림/         문항마다 Claude에게 준 그림 이미지
  짝_정답.csv   문항마다 A·B 중 어느 쪽이 맥락 포함인지와, 쪽마다 원본에 없는 숫자('확인 필요') 수. **평가자에게 주지 않는다**
  요약.json     문항 수, 뺀 그림과 이유, 확인 필요 숫자 합계

결과에는 강의자료 내용이 들어 있으니 저장소에 커밋하지 않는다. (data/results/ 아래 폴더는 .gitignore 에 들어 있다)
"""
import argparse
import csv
import hashlib
import html
import json
import pathlib
import random

from app import config  # noqa: F401  (.env 를 읽는다)
from app.services import figure_describe, pipeline
from app.services.pdf_extract import extract

WITH, WITHOUT = "맥락 포함", "맥락 미포함"
CHOICES = {"a": "A", "b": "B", "같음": "같음", "=": "같음", "same": "같음", "비슷함": "같음"}
SHEET_HEADER = ["문항", "PDF", "쪽", "그림 파일", "A 요약", "A 자세히", "B 요약", "B 자세히", "선호", "메모"]
KEY_HEADER = ["문항", "A", "B", "맥락 포함 확인 필요 수", "맥락 미포함 확인 필요 수",
              "맥락 포함 확인 필요 숫자", "맥락 미포함 확인 필요 숫자"]


def _pdfs(args: list[str]) -> list[pathlib.Path]:
    out = []
    for a in args:
        p = pathlib.Path(a)
        out += sorted(p.glob("*.pdf")) if p.is_dir() else [p]
    return out


def _describe(f, page, ctx: dict, use_context: bool, gave_up: list[str]) -> dict:
    """서비스와 같은 순서로 설명하고 원본과 대조한다. 실패하면 failed_reason 이 남는다."""
    raw = figure_describe.describe(f.png, ctx, f.inner_text, f.caption, None, gave_up, use_context=use_context)
    failed = raw.get("failed_reason", "")
    d = pipeline._check_figure({k: v for k, v in raw.items() if k != "failed_reason"}, f, page, ctx)
    d["failed_reason"] = failed
    return d


def collect(pdfs: list[pathlib.Path], limit: int) -> tuple[list[dict], list[dict]]:
    """PDF에서 그림을 꺼내 두 가지로 설명한다. (문항 목록, 뺀 그림 목록)을 돌려준다.
    같은 그림이 여러 번 나오면 처음 한 번만 쓴다. 한쪽이라도 AI 설명이 실패했거나, 맥락 포함 설명이 장식 그림이라고 하면 뺀다.
    뺀 그림은 이유와 함께 돌려준다. (조용히 빼지 않는다)"""
    items, skipped, seen = [], [], set()
    gave_up: list[str] = []   # 틀린 키·연결 안 됨이면 남은 그림은 부르지 않고 '뺀 그림'으로 남긴다
    for pdf in pdfs:
        pages = extract(str(pdf))
        for i, page in enumerate(pages):
            ctx = pipeline._ctx(pages, i, pdf.stem)
            for n, f in enumerate(page.figures, 1):
                where = {"pdf": pdf.name, "page": page.number, "figure": n}
                key = hashlib.sha256(f.png).hexdigest()
                if key in seen:
                    continue
                seen.add(key)
                if len(items) >= limit:
                    skipped.append({**where, "reason": f"문항 수 한도({limit}개)를 넘음"})
                    continue
                with_ctx = _describe(f, page, ctx, True, gave_up)
                without = _describe(f, page, ctx, False, gave_up)
                failed = with_ctx["failed_reason"] or without["failed_reason"]
                if failed:
                    skipped.append({**where, "reason": f"AI 설명 실패: {failed}"})
                elif with_ctx.get("decorative"):
                    skipped.append({**where, "reason": "맥락 포함 설명이 장식 그림으로 판단함"})
                else:
                    items.append({**where, "png": f.png, "page_text": page.text, "with": with_ctx, "without": without})
                    print(f"  문항 {len(items)}: {pdf.name} {page.number}쪽 그림 {n}", flush=True)
    return items, skipped


def _e(s) -> str:
    return html.escape(str(s or ""))


def _desc_html(label: str, d: dict) -> str:
    return (f"<section><h3>설명 {label}</h3><p><strong>요약:</strong> {_e(d.get('summary'))}</p>"
            f"<p><strong>자세히:</strong> {_e(d.get('detail'))}</p></section>")


def sheet_html(rows: list[dict]) -> str:
    """평가자용 화면. 어느 쪽이 맥락 포함인지는 넣지 않는다."""
    parts = ["<!doctype html><html lang=\"ko\"><head><meta charset=\"utf-8\">",
             "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
             "<title>그림 설명 비교 평가지</title>",
             "<style>body{font-family:sans-serif;max-width:60rem;margin:0 auto;padding:1rem;line-height:1.6}"
             "img{max-width:100%;border:1px solid #555}article{border-top:2px solid #333;margin-top:2rem}"
             ".pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(18rem,1fr));gap:1rem}"
             "summary{min-height:44px;cursor:pointer}</style></head><body>",
             "<h1>그림 설명 비교 평가지</h1>",
             "<p>문항마다 그림을 보고, 강의를 듣는 시각장애 학생에게 더 도움이 될 설명을 고르세요. "
             "평가지.csv 의 '선호' 칸에 A, B, 같음 중 하나를 적습니다. 두 설명의 순서는 문항마다 무작위입니다.</p>"]
    for r in rows:
        parts.append(f"<article><h2>문항 {r['no']} ({_e(r['pdf'])} {r['page']}쪽)</h2>"
                     f"<img src=\"그림/{r['no']}.png\" alt=\"문항 {r['no']}의 평가할 그림\">"
                     f"<details><summary>이 그림이 있는 쪽의 글</summary><p>{_e(r['page_text'])}</p></details>"
                     f"<div class=\"pair\">{_desc_html('A', r['a'])}{_desc_html('B', r['b'])}</div></article>")
    parts.append("</body></html>")
    return "".join(parts)


def run(argv: list[str]) -> dict:
    ap = argparse.ArgumentParser(prog="context_compare run", description="맥락 포함·미포함 설명 만들기")
    ap.add_argument("pdfs", nargs="+", help="PDF 파일 또는 PDF가 든 폴더")
    ap.add_argument("--out", type=pathlib.Path, required=True, help="결과를 둘 폴더 (예: ../data/results/context-1126)")
    ap.add_argument("--max", type=int, default=40, help="문항 수 한도 (기본 40개, 그림마다 Claude를 2번 부른다)")
    ap.add_argument("--seed", type=int, default=1, help="A·B 섞기의 씨앗 (같은 값이면 같은 순서)")
    args = ap.parse_args(argv)
    if figure_describe._provider() is None:
        raise SystemExit("ANTHROPIC_API_KEY 가 없어 비교할 수 없습니다. .env 에 키를 넣고 다시 실행해 주세요.")
    items, skipped = collect(_pdfs(args.pdfs), args.max)
    rng = random.Random(args.seed)
    (args.out / "그림").mkdir(parents=True, exist_ok=True)
    rows, keys = [], []
    for no, it in enumerate(items, 1):
        context_first = rng.random() < 0.5
        a, b = (it["with"], it["without"]) if context_first else (it["without"], it["with"])
        (args.out / "그림" / f"{no}.png").write_bytes(it["png"])
        rows.append({"no": no, "pdf": it["pdf"], "page": it["page"], "page_text": it["page_text"], "a": a, "b": b})
        keys.append([no, WITH if context_first else WITHOUT, WITHOUT if context_first else WITH,
                     len(it["with"]["warn"]), len(it["without"]["warn"]),
                     " ".join(it["with"]["warn"]), " ".join(it["without"]["warn"])])
    (args.out / "평가지.html").write_text(sheet_html(rows), encoding="utf-8")
    with open(args.out / "평가지.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(SHEET_HEADER)
        for r in rows:
            w.writerow([r["no"], r["pdf"], r["page"], f"그림/{r['no']}.png", r["a"].get("summary", ""),
                        r["a"].get("detail", ""), r["b"].get("summary", ""), r["b"].get("detail", ""), "", ""])
    with open(args.out / "짝_정답.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(KEY_HEADER)
        w.writerows(keys)
    summary = {"items": len(items), "skipped": skipped, "seed": args.seed,
               "warn_with_context": sum(k[3] for k in keys), "warn_without_context": sum(k[4] for k in keys)}
    (args.out / "요약.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n문항 {len(items)}개, 뺀 그림 {len(skipped)}개 (이유는 요약.json)")
    print(f"원본에 없는 숫자(확인 필요): 맥락 포함 {summary['warn_with_context']}개, 맥락 미포함 {summary['warn_without_context']}개")
    print(f"평가자에게 줄 것: {args.out / '평가지.html'}, {args.out / '평가지.csv'} (짝_정답.csv 는 주지 않기)")
    return summary


def _read(path: pathlib.Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _rate(n: int, total: int) -> str:
    return f"{n}/{total} ({n / total:.0%})" if total else "0/0"


def score(argv: list[str]) -> dict:
    """평가지마다 맥락 포함 선호율을 세고, 평가자가 둘 이상이면 같은 답을 고른 비율(일치율)도 센다.
    선호율 = 맥락 포함을 고른 문항 / 답한 문항('같음' 포함). '선호' 칸이 비었거나 A·B·같음이 아닌 문항은 따로 알린다."""
    ap = argparse.ArgumentParser(prog="context_compare score", description="블라인드 비교 채점")
    ap.add_argument("--key", type=pathlib.Path, required=True, help="run 이 만든 짝_정답.csv")
    ap.add_argument("sheets", nargs="+", type=pathlib.Path, help="평가자가 채운 평가지 csv (여럿 가능)")
    args = ap.parse_args(argv)
    key = {r["문항"]: r for r in _read(args.key)}
    report, answers = {"evaluators": []}, {}
    total = {WITH: 0, WITHOUT: 0, "같음": 0}
    for sheet in args.sheets:
        counts, bad = {WITH: 0, WITHOUT: 0, "같음": 0}, []
        picks = {}
        for r in _read(sheet):
            no = r.get("문항", "")
            choice = CHOICES.get((r.get("선호") or "").strip().lower())
            if no not in key or choice is None:
                bad.append(no)
                continue
            picked = "같음" if choice == "같음" else key[no][choice]
            counts[picked] += 1
            picks[no] = picked
        answered = sum(counts.values())
        report["evaluators"].append({"sheet": sheet.name, **counts, "answered": answered, "unanswered": bad,
                                     "preference": _rate(counts[WITH], answered)})
        answers[sheet.name] = picks
        for k in total:
            total[k] += counts[k]
        print(f"{sheet.name}: 맥락 포함 선호 {_rate(counts[WITH], answered)}, 미포함 {counts[WITHOUT]}, 같음 {counts['같음']}"
              + (f", 답이 없거나 알아볼 수 없는 문항 {len(bad)}개: {', '.join(bad)}" if bad else ""))
    answered = sum(total.values())
    report["total"] = {**total, "answered": answered, "preference": _rate(total[WITH], answered),
                       "preference_without_ties": _rate(total[WITH], total[WITH] + total[WITHOUT])}
    print(f"\n합계: 맥락 포함 선호 {report['total']['preference']} "
          f"('같음' 뺀 비율 {report['total']['preference_without_ties']}), 목표 70% 이상")
    if len(answers) >= 2:
        sheets = list(answers.values())
        common = set.intersection(*(set(p) for p in sheets))
        same = sum(1 for no in common if len({p[no] for p in sheets}) == 1)
        report["agreement"] = _rate(same, len(common))
        print(f"평가자 일치율(모두 같은 답을 고른 문항): {report['agreement']}")
    return report


def main(argv: list[str] | None = None):
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("run", "score"):
        raise SystemExit("사용법: python -m app.tools.context_compare run|score ... (자세한 것은 파일 맨 위 설명)")
    return run(argv[1:]) if argv[0] == "run" else score(argv[1:])


if __name__ == "__main__":
    main()
