"""AI Hub 차트 데이터로 AI 그래프 설명을 일괄 평가한다.
실행: python scripts/eval_aihub.py          (전체)
      python scripts/eval_aihub.py 10       (처음 10개만 - 요금 아끼기)
결과: data/results/aihub_평가.csv  (엑셀로 열기)
"""
import csv, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from hearing_note import aihub                               # noqa: E402
from hearing_note.figure_describe import describe, _provider  # noqa: E402

if _provider() is None:
    sys.exit("AI 키가 없습니다. .env 에 GEMINI_API_KEY 또는 ANTHROPIC_API_KEY 를 넣어 주세요.")
items = aihub.load()
limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(items)
# 유형별로 골고루 뽑기
by = {}
for it in items:
    by.setdefault(it["kind"], []).append(it)
picked = []
while len(picked) < min(limit, len(items)):
    for k in by:
        if by[k] and len(picked) < limit:
            picked.append(by[k].pop(0))

out = ROOT / "data" / "results"
out.mkdir(parents=True, exist_ok=True)
rows, stats = [], {}
ctx = {"lecture": "(그래프만 보고 설명)", "cur": "(없음)", "prev": "(없음)", "next": "(없음)"}
for i, it in enumerate(picked, 1):
    print(f"[{i}/{len(picked)}] {it['kind']} - {it['title']}")
    ai = describe(aihub.png_bytes(it["img"]), ctx, [], "")
    sc = aihub.score(f"{ai.get('summary', '')} {ai.get('detail', '')} {ai.get('data', '')}", it)
    rows.append([it["id"], it["kind"], it["title"], ai.get("summary", ""), ai.get("detail", ""),
                 " / ".join(it["summary"]), sc["value_recall"], "예" if sc["kind_ok"] else "아니요",
                 ", ".join(sc["missed"]), ", ".join(sc["extra_numbers"]), ai.get("note", ""), ""])
    if sc["value_recall"] is not None:
        stats.setdefault(it["kind"], []).append(sc["value_recall"])

with open(out / "aihub_평가.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["번호", "유형", "제목", "AI_요약", "AI_상세", "정답_요약", "값_적중률", "종류_맞음",
                "놓친_값", "정답에_없는_숫자", "비고", "사람_판정(O/X)"])
    w.writerows(rows)
print("\n유형별 평균 값 적중률")
for k, v in stats.items():
    print(f"  {k}: {sum(v) / len(v):.0%} ({len(v)}개)")
allv = [x for v in stats.values() for x in v]
if allv:
    print(f"  전체: {sum(allv) / len(allv):.0%}")
print("결과: data/results/aihub_평가.csv")
