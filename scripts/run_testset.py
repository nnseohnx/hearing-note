"""테스트셋 일괄 실행: data/testset/pdfs 의 PDF를 모두 변환하고 정답표와 비교할 표를 만든다.
실행: python scripts/run_testset.py
"""
import csv, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from hearing_note.pipeline import run  # noqa: E402

PDFS = ROOT / "data" / "testset" / "pdfs"
RES = ROOT / "data" / "results"
ANNO = ROOT / "data" / "testset" / "annotations.csv"
RES.mkdir(parents=True, exist_ok=True)

answers = {}
if ANNO.exists():
    with open(ANNO, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            answers[(r["파일명"], r["종류"], r["번호"])] = r

rows = []
pdfs = sorted(PDFS.glob("*.pdf"))
if not pdfs:
    print("data/testset/pdfs 폴더에 PDF를 넣어 주세요.")
for pdf in pdfs:
    print("변환 중:", pdf.name)
    r = run(str(pdf), pdf.stem)
    for p in r["pages"]:
        for f in p["figures"]:
            f.pop("img", None)  # 이미지는 용량이 커서 JSON에서 뺌
    (RES / f"{pdf.stem}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    for p in r["pages"]:
        for t in p["tables"]:
            a = answers.get((pdf.name, "표", str(t["no"])), {})
            rows.append([pdf.name, p["number"], "표", t["no"], t["summary"], a.get("정답_한줄요약", ""),
                         a.get("정답_핵심값", ""), "", ""])
        for f in p["figures"]:
            a = answers.get((pdf.name, "그림", str(f["no"])), {})
            rows.append([pdf.name, p["number"], "그림", f["no"], f"{f['summary']} / {f.get('detail', '')}",
                         a.get("정답_한줄요약", ""), a.get("정답_핵심값", ""), ", ".join(f.get("warn", [])), ""])

with open(RES / "비교표.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["파일명", "쪽", "종류", "번호", "프로그램_설명", "정답_한줄요약", "정답_핵심값", "확인필요_숫자", "판정(O/X, 사람이 기입)"])
    w.writerows(rows)
print(f"완료: {len(rows)}개 항목 → data/results/비교표.csv")
