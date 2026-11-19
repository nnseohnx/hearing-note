"""표 표본 채점 도구(app/tools/eval_tables.py) 시험. 실행(core 폴더에서): poetry run pytest tests/test_eval_tables.py

data/tables 표본은 이 시험에 쓰지 않는다. (표본이 없는 브랜치에서도 돌도록 작은 표본을 그때그때 만든다)
AI는 가짜 응답으로 대신한다(요금 없음).
"""
import csv
import json

import pytest

from app.tools import eval_tables as et
from tests.test_pdf_extract import _image

BORDER = "<style>td {border: 1px solid #444;}</style>"
SIMPLE = BORDER + ("<table><tr><td>구분</td><td>2006년</td><td>2007년</td></tr>"
                   "<tr><td>위장조영</td><td>152,183</td><td>125,574</td></tr>"
                   "<tr><td>소장조영</td><td>11,239</td><td>10,020</td></tr></table>")
MERGED = BORDER + ("<table><tr><td rowspan='2'>3.1</td><td colspan='2'>건강검진</td></tr>"
                   "<tr><td>검진율</td><td>개선</td></tr></table>")
# 정답 .html 실수: 내용이 없는 줄(<tr></tr>)이 끼어 있다 (실제 표본 T04_C05_57002_1852_060 과 같은 모양)
EMPTY_ROW = BORDER + ("<table><tr><td>항목</td><td>내용</td></tr><tr></tr>"
                      "<tr><td>목적</td><td>장기 변화 측정</td></tr></table>")
# 정답 .html 실수: 빈 칸 + 두 칸 합친 칸 때문에 생긴 가짜 열 (실제 표본 T01_C05_58002_1203_054 와 같은 모양. 사진·라벨은 2x3)
PHANTOM_COL = BORDER + ("<table><tr><td colspan='2'>검사 종류</td><td>2006년</td><td>2007년</td></tr>"
                        "<tr><td colspan='2'>위장조영</td><td>152,183</td><td>125,574</td></tr>"
                        "<tr><td></td><td>대장조영</td><td>123,584</td><td>96,139</td></tr></table>")


def test_parse_answer_expands_merged_cells():
    a = et.parse_answer(MERGED)
    assert a.shape == (2, 3) and a.trimmed_shape == (2, 3)
    assert a.grid == [["3.1", "건강검진", None], [None, "검진율", "개선"]]
    assert a.anchors == [(0, 0, "3.1"), (0, 1, "건강검진"), (1, 1, "검진율"), (1, 2, "개선")]
    assert a.problems == []   # 합친 칸이 있는 정상 표를 실수로 보지 않는다


def test_parse_answer_rows_covered_by_spans_are_kept_when_distinguishable():
    """합친 칸이 여러 줄에 걸쳐도, 다른 열에서 줄이 갈리면 진짜 줄이다. (T04_C05_57002_1852_060 의 짜임)"""
    html = BORDER + ("<table><tr><td rowspan='3'>3.2</td><td>흡연율</td></tr>"
                     "<tr><td>음주율</td></tr><tr><td>신체활동</td></tr></table>")
    a = et.parse_answer(html)
    assert a.shape == a.trimmed_shape == (3, 2) and a.problems == []


@pytest.mark.parametrize("html, problem, trimmed", [
    (EMPTY_ROW, "글자로 구분되지 않는 줄 1개", (2, 2)),
    (BORDER + "<table><tr><td></td><td>가</td></tr><tr><td></td><td>나</td></tr></table>", "글자로 구분되지 않는 열 1개", (2, 1)),
    (PHANTOM_COL, "글자로 구분되지 않는 열 1개", (3, 3)),
    (BORDER + "<table><tr><td rowspan='2'>가</td><td rowspan='2'>나</td></tr><tr></tr></table>", "글자로 구분되지 않는 줄 1개", (1, 2)),
    (BORDER + "<table><tr><td>가</td><td>나</td></tr><tr><td>다</td></tr></table>", "줄마다 칸 수가 다름", (2, 2)),
    # 둘째 줄의 '다'(두 칸 합침)가 위 줄 '나'(두 줄 합침)의 자리와 겹친다
    (BORDER + "<table><tr><td>가</td><td rowspan='2'>나</td></tr><tr><td colspan='2'>다</td></tr></table>", "칸이 겹침", (2, 2)),
])
def test_parse_answer_flags_answer_mistakes(html, problem, trimmed):
    """정답 .html 자체의 실수를 찾아 이유를 적는다. 글자로 구분되지 않는 줄·열을 뺀 크기도 낸다."""
    a = et.parse_answer(html)
    assert any(p.startswith(problem) for p in a.problems), a.problems
    assert a.trimmed_shape == trimmed


def test_parse_answer_without_tr():
    a = et.parse_answer("<table><td>가</td><td>나</td></table>")
    assert a.shape == (1, 2) and a.cells == ["가", "나"]


def test_score_counts_cells_shape_and_positions():
    a = et.parse_answer(SIMPLE)
    exact = [["구분", "2006년", "2007년"], ["위장조영", "152,183", "125,574"], ["소장 조영", "11,239", "10,020"]]
    s = et.score(a, exact)   # 띄어쓰기 차이('소장 조영')는 같은 글자로 본다
    assert s["shape"] == "O" and s["cells_hit"] == s["cells_total"] == 9 and s["pos_ok"] == s["pos_total"] == 9

    one_row_lost = exact[:2]
    s = et.score(a, one_row_lost)
    assert s["shape"] == "X" and s["cells_hit"] == 6 and s["pos_total"] == 0   # 크기가 다르면 자리는 보지 않는다

    s = et.score(a, None)
    assert s["shape"] == "X" and s["cells_hit"] == 0 and s["found_shape"] == (0, 0)


def test_score_marks_trimmed_shape_separately():
    """정답에 실수가 있어도 Core가 맞게 읽었으면 크기가 맞은 것으로 세되, 'O(보정)'으로 따로 표시한다."""
    s = et.score(et.parse_answer(EMPTY_ROW), [["항목", "내용"], ["목적", "장기 변화 측정"]])
    assert s["shape"] == "O(보정)" and s["shape_ok"] and s["cells_hit"] == 4
    s = et.score(et.parse_answer(PHANTOM_COL), [["검사 종류", "2006년", "2007년"], ["위장조영", "152,183", "125,574"],
                                                ["대장조영", "123,584", "96,139"]])
    assert s["shape"] == "O(보정)" and s["cells_hit"] == 9


def test_render_pdf_refuses_to_truncate(tmp_path):
    """가장 긴 쪽에도 다 들어가지 않는 표는 잘린 채로 채점하지 않고 오류를 낸다."""
    long_table = "<table>" + "".join(f"<tr><td>{i}</td><td>값</td></tr>" for i in range(900)) + "</table>"
    with pytest.raises(ValueError, match="너무 길어"):
        et.render_pdf(long_table, tmp_path / "long.pdf")


def _samples(tmp_path, tables: dict[str, dict[str, str]], label_shapes: dict | None = None, jpg: bool = True):
    """tmp_path/tables/<종류>/<이름>.html (+ .jpg, .json) 표본. label_shapes = {이름: (행, 열)}"""
    root = tmp_path / "tables"
    for kind, items in tables.items():
        (root / kind).mkdir(parents=True)
        for name, html in items.items():
            (root / kind / f"{name}.html").write_text(html, encoding="utf-8")
            if jpg:
                (root / kind / f"{name}.jpg").write_bytes(_image(300, 200, seed=len(name)))
            meta = {"table_meta.table_title": f"{name} 제목"}
            if label_shapes and name in label_shapes:
                meta["table_meta.table_row_number"], meta["table_meta.table_column_number"] = label_shapes[name]
            (root / kind / f"{name}.json").write_text(json.dumps({"table_meta": meta}, ensure_ascii=False),
                                                      encoding="utf-8")
    return root


def _read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], [dict(zip(rows[0], r)) for r in rows[1:]]


def test_eval_text_end_to_end(tmp_path):
    """정답 HTML을 PDF로 그려 Core 표 인식에 넣고 채점한다. 합친 칸 표, 정답 실수 표, 라벨과 크기가 다른 표."""
    src = _samples(tmp_path, {"기본표": {"a": SIMPLE, "p": PHANTOM_COL}, "병합표": {"b": MERGED},
                              "조합표": {"c": EMPTY_ROW}},
                   label_shapes={"a": (3, 3), "p": (3, 3), "b": (5, 5)})
    out = tmp_path / "out"
    total = et.eval_text(et.load_items(src), out)
    assert total["n"] == 4 and total["one"] == 4 and total["error"] == 0
    assert total["exact"] == 2 and total["adjusted"] == 2 and total["shape"] == 4
    assert total["hit"] == total["cells"] == 9 + 9 + 4 + 4
    header, rows = _read_csv(out / "표인식_평가.csv")
    assert header == et.TEXT_HEADER
    by = {r["이름"]: r for r in rows}
    assert by["a"]["표제목"] == "a 제목" and by["a"]["크기_맞음"] == "O" and by["a"]["칸_글자_맞음"] == "9/9"
    assert by["a"]["정답_이상"] == "" and by["a"]["라벨_크기"] == "3x3"
    assert by["c"]["크기_맞음"] == "O(보정)" and by["c"]["정답_이상"].startswith("글자로 구분되지 않는 줄 1개")
    assert by["p"]["크기_맞음"] == "O(보정)" and "라벨 행·열 수 3x3와 정답 크기 3x4가 다름" in by["p"]["정답_이상"]
    assert "라벨 행·열 수 5x5와 정답 크기 2x3가 다름" in by["b"]["정답_이상"]
    assert by["b"]["크기_맞음"] == "O"   # 라벨은 표시만 하고 맞음 판정에는 쓰지 않는다


def test_eval_text_records_error_and_continues(tmp_path):
    """한 표본이 실패해도(여기서는 표가 너무 김) 비고에 남기고 나머지를 채점한다."""
    long_table = "<table>" + "".join(f"<tr><td>{i}</td><td>값</td></tr>" for i in range(900)) + "</table>"
    src = _samples(tmp_path, {"기본표": {"a": SIMPLE, "z": long_table}})
    total = et.eval_text(et.load_items(src), tmp_path / "out")
    assert total["n"] == 2 and total["error"] == 1 and total["exact"] == 1
    _, rows = _read_csv(tmp_path / "out" / "표인식_평가.csv")
    assert "너무 길어" in {r["이름"]: r for r in rows}["z"]["비고"]


def _fake_claude(monkeypatch, fail_for: str | None = None, decorative: bool = False):
    """가짜 Claude. fail_for='2'이면 두 번째 호출에서 실패한다. decorative=True 이면 장식 그림이라고 답한다."""
    import app.services.figure_describe as fd
    calls = []

    def answer(png, prompt, *a, **k):
        calls.append(prompt)
        if fail_for and str(len(calls)) == fail_for:
            raise ValueError("Claude의 답이 중간에 잘렸습니다.")
        return json.dumps({"seen": ["구분", "152,183"], "decorative": decorative, "kind": "표", "summary": "검사건수 표",
                           "detail": "위장조영은 152,183건입니다.",
                           "data": [["구분", "2006년", "2007년"], ["위장조영", "152,183", "125,574"]],
                           "data_source": "label", "evidence": []}, ensure_ascii=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    monkeypatch.setattr(fd, "_ask_claude", answer)
    return calls


def test_eval_image_with_fake_claude(tmp_path, monkeypatch):
    """표 이미지를 Core 전체 과정에 넣고, 값 표·설명에 정답 칸이 얼마나 들었는지 센다. 종류마다 돌아가며 고른다."""
    calls = _fake_claude(monkeypatch)
    src = _samples(tmp_path, {"기본표": {"a": SIMPLE, "a2": SIMPLE}, "조합표": {"c": SIMPLE}})
    out = tmp_path / "out"
    total = et.eval_image(et.load_items(src), 2, out)
    assert len(calls) == 2 and total["n"] == total["ok"] == 2
    assert total["in_table"] == 2 * 6 and total["cells"] == 2 * 9   # 소장조영 줄(3칸)은 값 표에 없다
    header, rows = _read_csv(out / "표이미지_평가.csv")
    assert header == et.IMAGE_HEADER
    assert [r["이름"] for r in rows] == ["a", "c"]                    # 기본표 하나, 조합표 하나
    assert rows[0]["상태"] == "정상" and rows[0]["AI_종류"] == "표" and rows[0]["값표에_칸_그대로"] == "6/9"


def test_eval_image_failures_are_marked_and_not_averaged(tmp_path, monkeypatch):
    """AI 실패·장식 판단·이미지 없음은 상태로 알리고 평균에 넣지 않는다. 앞 표본의 결과는 csv 에 남는다."""
    _fake_claude(monkeypatch, fail_for="2")
    src = _samples(tmp_path, {"기본표": {"a": SIMPLE}, "조합표": {"c": SIMPLE}})
    total = et.eval_image(et.load_items(src), 2, tmp_path / "out")
    _, rows = _read_csv(tmp_path / "out" / "표이미지_평가.csv")
    assert [r["상태"] for r in rows] == ["정상", "AI 실패"]
    assert total["n"] == 2 and total["ok"] == 1 and total["cells"] == 9

    _fake_claude(monkeypatch, decorative=True)
    total = et.eval_image(et.load_items(src), 1, tmp_path / "out2")
    _, rows = _read_csv(tmp_path / "out2" / "표이미지_평가.csv")
    assert rows[0]["상태"] == "장식으로 판단" and total["ok"] == 0


def test_eval_image_records_crash_and_skips_missing_jpg(tmp_path, monkeypatch, capsys):
    """Core가 예외를 내도 그 표본만 '오류'로 남기고 계속한다. 이미지가 없는 표본은 건너뛴다고 알린다."""
    import app.services.pipeline as pipeline
    _fake_claude(monkeypatch)
    real_run = pipeline.run

    def flaky(pdf, lecture):
        if "a.pdf" in pdf:
            raise RuntimeError("깨진 PDF")
        return real_run(pdf, lecture)
    monkeypatch.setattr(pipeline, "run", flaky)
    src = _samples(tmp_path, {"기본표": {"a": SIMPLE}, "조합표": {"c": SIMPLE}})
    (src / "조합표" / "x.html").write_text(SIMPLE, encoding="utf-8")   # 이미지 없는 표본
    total = et.eval_image(et.load_items(src), 5, tmp_path / "out")
    assert "이미지(.jpg)가 없는 표본 1개는 건너뜁니다" in capsys.readouterr().out
    _, rows = _read_csv(tmp_path / "out" / "표이미지_평가.csv")
    by = {r["이름"]: r for r in rows}
    assert set(by) == {"a", "c"}
    assert by["a"]["상태"] == "오류" and "깨진 PDF" in by["a"]["비고"]
    assert by["c"]["상태"] == "정상" and total["ok"] == 1


def test_eval_image_without_key_stops_with_korean_reason(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    src = _samples(tmp_path, {"기본표": {"a": SIMPLE}})
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        et.eval_image(et.load_items(src), 1, tmp_path / "out")


def test_main_checks_arguments(tmp_path):
    with pytest.raises(SystemExit, match="표본이 없습니다"):
        et.main(["--src", str(tmp_path / "없는폴더")])
    with pytest.raises(SystemExit):   # 음수는 argparse 가 막는다
        et.main(["--image", "-3"])
