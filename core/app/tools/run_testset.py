"""테스트셋 일괄 실행: data/testset/pdfs 의 PDF를 모두 변환하고 정답표와 비교할 표를 만든다.

실행: poetry run python -m app.tools.run_testset
      (다른 폴더의 PDF로 돌려 보기: ... run_testset --pdfs ../samples/강의예시 --out 결과를_둘_폴더)

비교표(비교표.csv)에는 표·그림·수식이 한 줄에 하나씩 들어간다. '판정' 칸은 사람이 O/X를 적는 칸이라 비워 둔다.
실행이 끝나면 수식 요약(정답 수, 찾은 수, 짝지은 수, MathML 성공 수와 비율)을 화면에 찍는다.

수식을 정답과 짝짓는 법 (팀 확인 필요):
  수식 번호는 PDF 전체에서 이어지는 번호다. 그래서 앞쪽에서 프로그램이 수식을 하나 더 찾거나 놓치면
  그 뒤 모든 수식의 번호가 하나씩 밀린다. 번호만으로 맞추면 한 번의 실수가 뒤쪽 전체를 틀리게 만든다.
  그래서 '같은 파일, 같은 쪽' 안에서만 짝짓는다. 어긋남이 그 쪽 안에만 머문다.
  - 쪽 안에서는 정답_핵심값(사람이 적은 원래 식)과 프로그램이 PDF에서 뽑은 식(source)이 가장 닮은 것끼리 먼저 짝짓는다.
    한 쪽에 수식이 셋인데 정답은 하나만 적었을 때, 순서로 맞추면 엉뚱한 첫 수식과 짝지어지기 때문이다.
  - 너무 안 닮았으면(SIM_MIN 미만) 짝짓지 않는다. 정답 수식을 놓치고 엉뚱한 식만 찾았을 때 성공으로 세지 않으려고.
  - 정답_핵심값이 비어 있는 정답은 남은 프로그램 수식과 번호 순서대로 짝짓고, '확인필요' 칸에 그렇다고 적는다.
  - 짝이 없는 프로그램 수식은 정답 칸을 비운 줄로, 짝이 없는 정답은 '프로그램이 찾지 못함' 줄로 남긴다.
  - 정답표에 쪽이 비어 있으면 짝지을 수 없다 (찾지 못함 줄로 남는다).
"""
import argparse
import csv
import difflib
import json
import pathlib
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict

from app.config import REPO_ROOT as ROOT   # .env 도 여기서 읽는다

PDFS = ROOT / "data" / "testset" / "pdfs"
RES = ROOT / "data" / "results"
ANNO = ROOT / "data" / "testset" / "annotations.csv"
MATHML_NS = "http://www.w3.org/1998/Math/MathML"

HEADER = ["파일명", "쪽", "종류", "번호", "프로그램_설명", "정답_번호", "정답_한줄요약", "정답_핵심값",
          "확인필요", "판정(O/X, 사람이 기입)"]
NOT_FOUND = "(프로그램이 이 쪽에서 찾지 못함)"


def load_answers(path: pathlib.Path) -> list[dict]:
    """정답표(annotations.csv)를 줄 목록으로 읽는다. 파일이 없으면 빈 목록."""
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def mathml_problem(m: dict) -> str:
    """수식 하나의 MathML 변환이 실패했으면 그 이유를, 성공이면 빈 글자를 돌려준다.

    성공으로 세는 기준 (계획서에 정의가 없어 우리가 정함. 팀 확인 필요):
      1. ok 가 True: 규칙이 수식을 끝까지 읽었다 (False면 MathML이 비어 있다)
      2. unknown 이 비어 있다: 규칙에 없는 기호가 있으면 MathML에 '\\foo' 같은 글자가 그대로 들어가 뜻이 전해지지 않는다
      3. mathml 이 올바른 XML이고 맨 바깥 태그가 MathML 이름공간의 <math> 다
    읽기 문장이 사람 정답과 같은 뜻인지는 여기서 보지 않는다. 그것은 비교표의 '판정' 칸에 사람이 적는다.
    """
    if not m.get("ok", False):
        return "규칙으로 읽지 못함"
    if m.get("unknown"):
        return "규칙에 없는 기호"
    try:
        root = ET.fromstring(m.get("mathml") or "")
    except ET.ParseError:
        return "올바른 XML이 아님"
    if root.tag != f"{{{MATHML_NS}}}math":
        return "맨 바깥이 MathML 이름공간의 <math>가 아님"
    return ""


def _page_no(text: str) -> int | None:
    """정답표의 쪽 칸 → 쪽 번호. '4', '4쪽', 'p.4'처럼 적어도 첫 숫자를 쓴다. 숫자가 없으면 None."""
    found = re.search(r"\d+", text or "")
    return int(found.group()) if found else None


def _number(a: dict) -> int:
    n = (a.get("번호") or "").strip()
    return int(n) if n.isdigit() else 10**9   # 번호가 없으면 그 쪽의 맨 뒤로


# 정답_핵심값과 식 모양이 이만큼(0~1)은 닮아야 짝짓는다. 이보다 덜 닮으면 '찾지 못함'과 '정답 없는 수식'으로 따로 남긴다.
# 프로그램이 정답 수식은 놓치고 같은 쪽의 엉뚱한 식만 찾았을 때, 그 식과 짝지어 성공으로 세지 않게 하려는 것.
# 연습용 PDF 5개에서 맞는 짝은 0.47 이상, 같은 쪽의 다른 식은 대부분 0.40 이하였다. (팀 확인 필요)
SIM_MIN = 0.45
SIM_CHECK = 0.8   # 짝지었지만 이보다 덜 닮았으면 '확인필요' 칸에 닮은 정도를 적는다


def _shape(text: str) -> str:
    """식 모양만 남긴다: 위·아래첨자 글자(₀ ¹ ²)는 보통 글자로, 첨자 표시(_ ^ { })와 띄어쓰기는 지운다.
    예) '∫₀¹ x² dx = 1/3' 과 '∫_{0}^{1} x^{2} dx = 1/3' → 둘 다 '∫01x2dx=1/3'"""
    return re.sub(r"[\s_^{}]", "", unicodedata.normalize("NFKC", text or "")).replace("−", "-")


def _similarity(m: dict, a: dict) -> float:
    want = _shape(a.get("정답_핵심값", ""))
    return difflib.SequenceMatcher(None, _shape(m.get("source") or m.get("latex", "")), want).ratio() if want else 0.0


def _pair_page(progs: list[dict], ans: list[dict]) -> list[tuple[dict | None, dict | None, str]]:
    """한 쪽 안의 짝짓기 → [(프로그램 수식, 정답 줄, 사람이 확인할 점)].

    정답_핵심값이 있는 정답은 식 모양이 가장 닮은 짝부터 고른다(SIM_MIN 미만은 짝짓지 않음).
    정답_핵심값이 없는 정답만 남은 수식과 번호 순서대로 짝짓는다.
    """
    keyed = [j for j, a in enumerate(ans) if a.get("정답_핵심값", "").strip()]
    scored = sorted(((_similarity(progs[i], ans[j]), -i, -j, i, j) for i in range(len(progs)) for j in keyed),
                    reverse=True)   # 점수가 같으면 번호가 작은 것 먼저
    used_p, used_a, pairs = set(), set(), []
    for score, _, _, i, j in scored:
        if score < SIM_MIN:
            break
        if i not in used_p and j not in used_a:
            used_p.add(i)
            used_a.add(j)
            note = f"정답과 식 모양이 조금 다름(닮은 정도 {score:.0%})" if score < SIM_CHECK else ""
            pairs.append((i, j, note))
    rest_p = [i for i in range(len(progs)) if i not in used_p]
    no_key = [j for j in range(len(ans)) if j not in used_a and j not in keyed]
    pairs += [(i, j, "정답_핵심값이 없어 번호 순서로 짝지음") for i, j in zip(rest_p, no_key)]
    used_p |= {i for i, _ in zip(rest_p, no_key)}
    used_a |= {j for _, j in zip(rest_p, no_key)}
    pairs += [(i, None, "") for i in range(len(progs)) if i not in used_p]
    pairs += [(None, j, "") for j in range(len(ans)) if j not in used_a]
    # 프로그램 번호 순서로 늘어놓는다 (찾지 못한 정답은 맨 뒤)
    pairs.sort(key=lambda p: (p[0] is None, p[0] if p[0] is not None else p[1]))
    return [(progs[i] if i is not None else None, ans[j] if j is not None else None, note) for i, j, note in pairs]


def pair_formulas(found: list[tuple[int, dict]], answers: list[dict]) -> list[tuple[int | None, dict | None, dict | None, str]]:
    """한 PDF의 수식을 정답과 짝짓는다. 같은 쪽 안에서, 식 모양이 닮은 것끼리. (짝짓는 이유는 맨 위 설명)

    found: [(쪽, 프로그램 수식)], answers: 그 PDF의 '수식' 정답 줄
    돌려주는 값: [(쪽, 프로그램 수식 또는 None, 정답 줄 또는 None, 사람이 확인할 점)] 쪽 순서대로
    """
    by_page: dict[int | None, tuple[list, list]] = defaultdict(lambda: ([], []))
    for page, m in found:
        by_page[page][0].append(m)
    for a in answers:
        by_page[_page_no(a.get("쪽", ""))][1].append(a)

    pairs = []
    for page in sorted(by_page, key=lambda p: (p is None, p or 0)):   # 쪽이 빈 정답은 맨 뒤
        progs = sorted(by_page[page][0], key=lambda m: m["no"])
        ans = sorted(by_page[page][1], key=_number)
        if page is None:   # 쪽을 모르는 정답은 짝지을 수 없다
            pairs += [(None, None, a, "정답표에 쪽 번호가 없어 짝짓지 못함") for a in ans]
            continue
        pairs += [(page, m, a, note) for m, a, note in _pair_page(progs, ans)]
    return pairs


def formula_row(pdf_name: str, page: int | None, m: dict | None, a: dict | None, note: str = "") -> list:
    """수식 짝 하나 → 비교표 한 줄. note 는 짝짓기에서 사람이 확인할 점."""
    a = a or {}
    check = [note] if note else []
    if m is None:
        desc, no = NOT_FOUND, ""
    else:
        problem = mathml_problem(m)
        desc = (f"읽기: {m.get('reading', '')} / LaTeX: {m.get('latex', '')} / "
                f"MathML: {'성공' if not problem else '실패(' + problem + ')'}")
        if m.get("unknown"):
            check.append("규칙에 없는 기호 " + " ".join(m["unknown"]))
        if m.get("chosen_by") == "neutral":
            check.append("뜻을 고르지 못해 기본 읽기")
        no = m["no"]
    return [pdf_name, page if page is not None else "", "수식", no, desc, a.get("번호", ""),
            a.get("정답_한줄요약", ""), a.get("정답_핵심값", ""), ", ".join(check), ""]


def compare_rows(pdf_name: str, result: dict, answers: list[dict]) -> tuple[list[list], list]:
    """변환 결과 하나와 정답 줄 → (비교표 줄들, 수식 짝 목록)."""
    mine = [a for a in answers if a.get("파일명") == pdf_name]
    by_key = {(a.get("종류"), str(a.get("번호", "")).strip()): a for a in mine}
    rows = []
    for p in result["pages"]:
        for t in p.get("tables", []):
            a = by_key.get(("표", str(t["no"])), {})
            rows.append([pdf_name, p["number"], "표", t["no"], t.get("summary", ""), a.get("번호", ""),
                         a.get("정답_한줄요약", ""), a.get("정답_핵심값", ""), "", ""])
        for f in p.get("figures", []):
            a = by_key.get(("그림", str(f["no"])), {})
            rows.append([pdf_name, p["number"], "그림", f["no"], f"{f.get('summary', '')} / {f.get('detail', '')}",
                         a.get("번호", ""), a.get("정답_한줄요약", ""), a.get("정답_핵심값", ""),
                         ", ".join(f.get("warn", [])), ""])
    found = [(p["number"], m) for p in result["pages"] for m in p.get("formulas", [])]
    pairs = pair_formulas(found, [a for a in mine if a.get("종류") == "수식"])
    rows += [formula_row(pdf_name, page, m, a, note) for page, m, a, note in pairs]
    return rows, pairs


def formula_summary(pairs: list) -> dict:
    """수식 짝 목록 [(쪽, 프로그램 수식, 정답 줄, 확인할 점)] → 요약 숫자."""
    s = {"정답": sum(a is not None for _, _, a, _ in pairs),
         "찾음": sum(m is not None for _, m, _, _ in pairs),
         "짝지음": sum(m is not None and a is not None for _, m, a, _ in pairs),
         "성공_짝지음": sum(m is not None and a is not None and not mathml_problem(m) for _, m, a, _ in pairs),
         "성공_찾음": sum(m is not None and not mathml_problem(m) for _, m, _, _ in pairs)}
    return s


def _rate(n: int, total: int) -> str:
    return f"{n / total * 100:.1f}%" if total else "-"


def summary_lines(s: dict) -> list[str]:
    """수식 요약을 화면에 찍을 줄들. 성공률을 무엇으로 나눌지는 팀 확인 필요."""
    return [
        "[수식 요약]",
        f"  정답 수식: {s['정답']}개 (이번에 돌린 PDF의 정답표 줄만)",
        f"  프로그램이 찾은 수식: {s['찾음']}개",
        f"  정답과 짝지은 수식: {s['짝지음']}개",
        f"  MathML 성공률(정답 기준): {s['성공_짝지음']}/{s['정답']} = {_rate(s['성공_짝지음'], s['정답'])}"
        "  ← 정답 수식 중 짝지어졌고 MathML이 성공한 것. 못 찾은 수식은 실패로 셈",
        f"  MathML 성공률(찾은 수식 기준, 참고): {s['성공_찾음']}/{s['찾음']} = {_rate(s['성공_찾음'], s['찾음'])}",
        "  (성공 기준: ok 이고, 규칙에 없는 기호가 없고, MathML이 올바른 XML. 팀 확인 필요)",
    ]


def main(argv: list[str] | None = None, run_fn=None) -> dict:
    """PDF를 모두 변환해 결과 JSON과 비교표를 쓰고, 수식 요약을 찍는다. 수식 요약 숫자를 돌려준다(시험용)."""
    ap = argparse.ArgumentParser(description="테스트셋 일괄 실행")
    ap.add_argument("--pdfs", type=pathlib.Path, default=PDFS, help="PDF가 있는 폴더 (기본: data/testset/pdfs)")
    ap.add_argument("--out", type=pathlib.Path, default=RES, help="결과를 둘 폴더 (기본: data/results)")
    ap.add_argument("--answers", type=pathlib.Path, default=ANNO, help="정답표 (기본: data/testset/annotations.csv)")
    args = ap.parse_args(argv)
    if run_fn is None:
        from app.services.pipeline import run as run_fn   # 무거운 모듈이라 실제로 돌릴 때만 부른다

    args.out.mkdir(parents=True, exist_ok=True)
    answers = load_answers(args.answers)
    rows, all_pairs = [], []
    pdfs = sorted(args.pdfs.glob("*.pdf"))
    if not pdfs:
        print(f"{args.pdfs} 폴더에 PDF를 넣어 주세요.")
    for pdf in pdfs:
        print("변환 중:", pdf.name)
        r = run_fn(str(pdf), pdf.stem)
        for p in r["pages"]:
            for f in p.get("figures", []):
                f.pop("img", None)  # 이미지는 용량이 커서 JSON에서 뺌
        (args.out / f"{pdf.stem}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        got, pairs = compare_rows(pdf.name, r, answers)
        rows += got
        all_pairs += pairs

    with open(args.out / "비교표.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)
    print(f"완료: {len(rows)}개 항목 → {args.out / '비교표.csv'}")
    # 정답표에는 있는데 이번에 돌리지 않은 파일. 파일명 오타면 정답 수가 조용히 줄어드니 알려 준다
    skipped = sorted({a.get("파일명", "") for a in answers} - {p.name for p in pdfs})
    if skipped:
        print(f"정답표에만 있고 이번에 돌리지 않은 파일 {len(skipped)}개(정답 수에서 뺌): {', '.join(skipped)}")
    s = formula_summary(all_pairs)
    print("\n".join(summary_lines(s)))
    return s


if __name__ == "__main__":
    main()
