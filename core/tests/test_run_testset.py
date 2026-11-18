"""테스트셋 일괄 실행(run_testset.py)이 수식도 정답과 비교하는지 본다.

실제 PDF와 AI 없이 돌아가게, 변환 함수(run) 대신 가짜 결과를 돌려주는 함수를 넣는다.
"""
import csv

from app.services import math_describe
from app.tools import run_testset as rt

ANNO_HEADER = ["파일명", "쪽", "종류", "번호", "정답_한줄요약", "정답_핵심값", "그래프종류", "담당", "메모"]


def _formula(no, latex="x^2", **extra):
    """규칙이 실제로 만든 수식 결과 하나 (가짜가 아니라 math_describe 가 만든 모양 그대로)."""
    return {"no": no, "source": latex, **math_describe.describe(latex), **extra}


def _write_answers(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(ANNO_HEADER)
        w.writerows(rows)


def _read_table(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


# --- MathML 성공 기준 ---

def test_rule_output_counts_as_success():
    assert rt.mathml_problem(_formula(1, r"\frac{1}{n} \sum x_i")) == ""


def test_failed_unknown_and_broken_xml_are_not_success():
    assert rt.mathml_problem({"ok": False, "mathml": "", "unknown": []}) == "규칙으로 읽지 못함"
    unknown = _formula(1, r"\foo x")
    assert unknown["unknown"] and rt.mathml_problem(unknown) == "규칙에 없는 기호"
    assert rt.mathml_problem({"ok": True, "unknown": [], "mathml": "<math><mi>x</mi>"}) == "올바른 XML이 아님"
    assert rt.mathml_problem({"ok": True, "unknown": [], "mathml": "<math><mi>x</mi></math>"}) == \
        "맨 바깥이 MathML 이름공간의 <math>가 아님"


# --- 정답과 짝짓기 ---

def test_extra_formula_on_one_page_does_not_shift_later_pages():
    """1쪽에서 하나를 더 찾아 번호가 밀려도, 2쪽 수식은 2쪽 정답과 짝지어진다."""
    found = [(1, _formula(1)), (1, _formula(2)), (2, _formula(3))]
    answers = [{"쪽": "1", "번호": "1"}, {"쪽": "2", "번호": "2"}]
    pairs = rt.pair_formulas(found, answers)
    assert [(page, m and m["no"], a and a["번호"]) for page, m, a, _ in pairs] == [
        (1, 1, "1"), (1, 2, None), (2, 3, "2")]


def test_within_a_page_the_most_similar_formula_is_paired():
    """한 쪽에 수식이 셋인데 정답은 셋째 것 하나만 적었으면, 첫째가 아니라 셋째와 짝짓는다."""
    found = [(2, {"no": 4, "source": "f′(x) = lim_{h→0} {f(x + h) − f(x)} / h"}),
             (2, {"no": 5, "source": "d/dx x^{n} = n x^{n−1}"}),
             (2, {"no": 6, "source": "∫_{0}^{1} x^{2} dx = 1/3"})]
    pairs = rt.pair_formulas(found, [{"쪽": "2", "번호": "2", "정답_핵심값": "∫₀¹ x² dx = 1/3"}])
    assert [(m["no"], a and a["번호"], note) for _, m, a, note in pairs] == [(4, None, ""), (5, None, ""), (6, "2", "")]


def test_unrelated_formula_on_the_page_is_not_paired_as_success(tmp_path):
    """정답 수식은 놓치고 같은 쪽의 엉뚱한 식만 찾았으면 짝짓지 않는다. (성공으로 세지 않게)"""
    found = [(4, _formula(1, "x"))]
    pairs = rt.pair_formulas(found, [{"쪽": "4", "번호": "1", "정답_핵심값": "x̄ = (1/n) Σ xi"}])
    assert [(m and m["no"], a and a["번호"]) for _, m, a, _ in pairs] == [(1, None), (None, "1")]
    assert rt.formula_summary(pairs) == {"정답": 1, "찾음": 1, "짝지음": 0, "성공_짝지음": 0, "성공_찾음": 1}


def test_somewhat_different_pair_is_marked_for_checking():
    """정답 한 줄에 식을 둘 적은 경우처럼 덜 닮은 짝은 '확인필요'에 닮은 정도를 적는다."""
    found = [(5, {"no": 1, "source": "T(n) = n(n − 1) / 2 = O(n^{2})"})]
    pairs = rt.pair_formulas(found, [{"쪽": "5", "번호": "1", "정답_핵심값": "n(n − 1)/2, log₂ n"}])
    (_, m, a, note), = pairs
    assert m["no"] == 1 and a["번호"] == "1" and note.startswith("정답과 식 모양이 조금 다름")


def test_answer_without_key_value_falls_back_to_order():
    found = [(1, {"no": 1, "source": "a = b"}), (1, {"no": 2, "source": "y = 1"})]
    answers = [{"쪽": "1", "번호": "1", "정답_핵심값": ""}, {"쪽": "1", "번호": "2", "정답_핵심값": "y = 1"}]
    pairs = rt.pair_formulas(found, answers)
    assert [(m["no"], a["번호"], note) for _, m, a, note in pairs] == [
        (1, "1", "정답_핵심값이 없어 번호 순서로 짝지음"), (2, "2", "")]


def test_missing_formula_and_blank_page_answer_are_kept():
    pairs = rt.pair_formulas([(1, _formula(1))], [{"쪽": "1", "번호": "1"}, {"쪽": "3쪽", "번호": "2"},
                                                  {"쪽": "", "번호": "3"}])
    assert [(page, m and m["no"], a["번호"]) for page, m, a, _ in pairs] == [(1, 1, "1"), (3, None, "2"), (None, None, "3")]
    assert pairs[-1][3] == "정답표에 쪽 번호가 없어 짝짓지 못함"


# --- 전체 실행: 비교표와 요약 ---

def test_main_writes_formula_rows_and_summary(tmp_path, capsys):
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    (pdfs / "가.pdf").write_bytes(b"")   # 가짜 run 이 읽지 않으므로 빈 파일이면 된다
    anno = tmp_path / "annotations.csv"
    _write_answers(anno, [
        ["가.pdf", "1", "표", "1", "표 정답", "1 / 2", "", "", ""],
        ["가.pdf", "2", "수식", "1", "평균", "x̄ = (1/n) Σ xi", "", "", "시그마"],
        ["가.pdf", "3", "수식", "2", "못 찾는 수식", "y = 1", "", "", ""],
        ["나.pdf", "1", "수식", "1", "돌리지 않은 PDF", "z", "", "", ""],   # 이번에 돌리지 않았으니 세지 않는다
    ])
    result = {"pages": [
        {"number": 1, "tables": [{"no": 1, "summary": "표 요약"}], "figures": [], "formulas": [_formula(1, r"\foo x")]},
        # source 는 PDF에서 뽑은 글자 그대로다 (짝짓기는 이것과 정답_핵심값을 비교한다)
        {"number": 2, "tables": [], "figures": [],
         "formulas": [_formula(2, r"\bar{x} = \frac{1}{n} \sum x_i", source="x̄ = (1/n) Σ x_{i}")]},
    ]}
    summary = rt.main(["--pdfs", str(pdfs), "--out", str(tmp_path / "out"), "--answers", str(anno)],
                      run_fn=lambda path, lecture: result)

    rows = _read_table(tmp_path / "out" / "비교표.csv")
    assert list(rows[0]) == rt.HEADER
    assert rows[0]["종류"] == "표" and rows[0]["정답_한줄요약"] == "표 정답"
    math = [r for r in rows if r["종류"] == "수식"]
    assert [(r["쪽"], r["번호"], r["정답_번호"]) for r in math] == [("1", "1", ""), ("2", "2", "1"), ("3", "", "2")]
    assert "MathML: 실패(규칙에 없는 기호)" in math[0]["프로그램_설명"] and "\\foo" in math[0]["확인필요"]
    assert "읽기: " in math[1]["프로그램_설명"] and "LaTeX: " in math[1]["프로그램_설명"]
    assert "MathML: 성공" in math[1]["프로그램_설명"] and math[1]["정답_핵심값"] == "x̄ = (1/n) Σ xi"
    assert math[2]["프로그램_설명"] == rt.NOT_FOUND
    assert all(r["판정(O/X, 사람이 기입)"] == "" for r in rows)

    assert summary == {"정답": 2, "찾음": 2, "짝지음": 1, "성공_짝지음": 1, "성공_찾음": 1}
    out = capsys.readouterr().out
    assert "[수식 요약]" in out and "1/2 = 50.0%" in out
    assert (tmp_path / "out" / "가.json").exists()


def test_main_without_pdfs_says_where_to_put_them(tmp_path, capsys):
    summary = rt.main(["--pdfs", str(tmp_path), "--out", str(tmp_path / "out"), "--answers", str(tmp_path / "x.csv")],
                      run_fn=lambda path, lecture: {"pages": []})
    assert summary["정답"] == 0
    out = capsys.readouterr().out
    assert "PDF를 넣어 주세요" in out and "0/0 = -" in out
