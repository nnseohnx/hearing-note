"""맥락 포함 vs 미포함 비교 도구(context_compare.py)와 맥락 끄기 옵션 시험.
실제 Claude를 부르지 않고, SDK 호출 자리에 가짜 응답을 넣는다."""
import csv
import json
from types import SimpleNamespace

import anthropic
import httpx
import pymupdf
import pytest
from anthropic.resources.messages import Messages

from app.services import figure_describe
from app.tools import context_compare as cc

KOREAN = "korea"
CTX = {"lecture": "통계학", "cur": "이 쪽 글 학과별 수강생", "prev": "앞 쪽 글", "next": "뒤 쪽 글"}


def _pdf(tmp_path, bars=((48, 35, 22),)):
    """쪽마다 막대그래프 하나씩 있는 PDF."""
    doc = pymupdf.open()
    for n, values in enumerate(bars, 1):
        page = doc.new_page(width=960, height=540)
        page.insert_text((40, 60), f"학과별 수강생 {n}", fontsize=24, fontname=KOREAN)
        page.draw_line((140, 400), (140, 120), color=(0, 0, 0))
        page.draw_line((140, 400), (800, 400), color=(0, 0, 0))
        for i, v in enumerate(values):
            top = 400 - v * 4
            page.draw_rect(pymupdf.Rect(170 + i * 200, top, 290 + i * 200, 400), color=None, fill=(0.2, 0.4, 0.75))
            page.insert_text((220 + i * 200, top - 4), str(v), fontsize=11)
        page.insert_text((300, 440), f"그림 {n}. 학과별 수강생 수", fontsize=12, fontname=KOREAN)
    path = tmp_path / "sample.pdf"
    doc.save(path)
    return path


def _fake_create(calls, fail_without=False, decorative_without=False, numbered=False):
    """맥락이 있는 요청이면 '맥락' 설명을, 없으면 '그림만' 설명을 돌려준다.
    numbered: 맥락 포함 요약을 캡션 번호로 시작한다 ("그림 1. 맥락 요약")"""
    def create(self, **kwargs):
        prompt = kwargs["messages"][0]["content"][1]["text"]
        calls.append(prompt)
        context = "[이 쪽의 글]" in prompt
        if fail_without and not context:
            raise anthropic.BadRequestError("bad", response=httpx.Response(400, request=httpx.Request("POST", "http://x")),
                                            body=None)
        text = json.dumps({"seen": ["48"], "decorative": decorative_without and not context, "kind": "막대그래프",
                           "summary": ("그림 1. 맥락 요약" if numbered else "맥락 요약") if context else "그림만 요약",
                           "detail": "강의 흐름에 맞춘 설명" if context else "막대 99개가 보입니다",
                           "data": [], "data_source": "none", "evidence": []}, ensure_ascii=False)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn")
    return create


def _read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


# --- 맥락 끄기 옵션 ---

def test_prompt_without_context_keeps_only_text_inside_figure():
    """맥락을 끄면 강의 제목·캡션·쪽 글은 빠지고, 그림 속 글자는 남는다."""
    off = figure_describe.build_prompt(CTX, ["48", "35"], "그림 1. 수강생", use_context=False)
    on = figure_describe.build_prompt(CTX, ["48", "35"], "그림 1. 수강생")
    assert "48 / 35" in off and "48 / 35" in on
    for word in ("통계학", "이 쪽 글", "앞 쪽 글", "뒤 쪽 글", "그림 1. 수강생"):
        assert word not in off and word in on
    assert "<material>" in off and "</material>" in off   # 자료 속 지시를 따르지 않게 하는 규칙(10)은 그대로


def test_service_still_sends_context_by_default(monkeypatch):
    """서비스가 부르는 기본값은 맥락 포함이다."""
    calls = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create(calls))
    d = figure_describe.describe(b"png", CTX, ["48"], "그림 1")
    assert d["summary"] == "맥락 요약" and "이 쪽 글" in calls[0]


# --- 비교 실험 도구 ---

def test_run_needs_api_key(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        cc.main(["run", str(_pdf(tmp_path)), "--out", str(tmp_path / "out")])


def test_run_makes_blind_sheet_and_key(tmp_path, monkeypatch):
    """두 설명을 A·B로 섞고, 평가지에는 어느 쪽이 맥락 포함인지 넣지 않으며, 짝_정답이 실제 짝과 맞는다."""
    calls = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create(calls))
    out = tmp_path / "out"
    summary = cc.main(["run", str(_pdf(tmp_path, bars=((48, 35, 22), (10, 20, 30)))), "--out", str(out), "--seed", "3"])

    assert summary["items"] == 2 and len(calls) == 4   # 그림마다 2번
    sheet, key = _read(out / "평가지.csv"), {r["문항"]: r for r in _read(out / "짝_정답.csv")}
    for row in sheet:
        assert row["선호"] == "" and (out / row["그림 파일"]).exists()
        for side in ("A", "B"):
            expected = "맥락 요약" if key[row["문항"]][side] == cc.WITH else "그림만 요약"
            assert row[f"{side} 요약"] == expected
    page = (out / "평가지.html").read_text(encoding="utf-8")
    assert cc.WITH not in page and cc.WITHOUT not in page
    assert '<html lang="ko">' in page and page.count("<h2>") == 2 and page.count("<h3>") == 4
    # 맥락 미포함 설명의 '99'는 원본에 없는 숫자라 확인 필요로 센다
    assert summary["warn_without_context"] == 2 and summary["warn_with_context"] == 0
    # 같은 씨앗이면 같은 순서
    again = tmp_path / "again"
    cc.main(["run", str(_pdf(tmp_path, bars=((48, 35, 22), (10, 20, 30)))), "--out", str(again), "--seed", "3"])
    assert _read(again / "짝_정답.csv") == list(key.values())


def test_run_reports_skipped_figures(tmp_path, monkeypatch):
    """한쪽 설명이 실패한 그림은 문항에서 빼고, 뺀 이유를 요약에 남긴다."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create([], fail_without=True))
    out = tmp_path / "out"
    summary = cc.main(["run", str(_pdf(tmp_path)), "--out", str(out)])
    assert summary["items"] == 0
    assert summary["skipped"] and summary["skipped"][0]["reason"].startswith("AI 설명 실패")
    assert json.loads((out / "요약.json").read_text(encoding="utf-8"))["skipped"] == summary["skipped"]


def test_run_respects_item_limit(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create(calls))
    summary = cc.main(["run", str(_pdf(tmp_path, bars=((48, 35, 22), (10, 20, 30)))), "--out", str(tmp_path / "o"),
                       "--max", "1"])
    assert summary["items"] == 1 and len(calls) == 2
    assert "한도" in summary["skipped"][0]["reason"]


def test_score_counts_preference_and_agreement(tmp_path):
    key = tmp_path / "짝_정답.csv"
    _write(key, [{"문항": "1", "A": cc.WITH, "B": cc.WITHOUT}, {"문항": "2", "A": cc.WITHOUT, "B": cc.WITH},
                 {"문항": "3", "A": cc.WITH, "B": cc.WITHOUT}])
    one, two = tmp_path / "평가자1.csv", tmp_path / "평가자2.csv"
    _write(one, [{"문항": "1", "선호": "A"}, {"문항": "2", "선호": "b"}, {"문항": "3", "선호": "같음"}])
    _write(two, [{"문항": "1", "선호": "A"}, {"문항": "2", "선호": "A"}, {"문항": "3", "선호": ""}])
    report = cc.main(["score", "--key", str(key), str(one), str(two)])

    first, second = report["evaluators"]
    assert first[cc.WITH] == 2 and first["같음"] == 1 and first["preference"] == "2/3 (67%)"
    assert second[cc.WITH] == 1 and second[cc.WITHOUT] == 1 and second["unanswered"] == ["3"]
    assert report["total"]["preference"] == "3/5 (60%)"
    assert report["total"]["preference_without_ties"] == "3/4 (75%)"
    assert report["agreement"] == "1/2 (50%)"   # 둘 다 답한 문항 1·2 중 1번만 같음


def test_figure_number_prefix_is_removed_from_both_arms(tmp_path, monkeypatch):
    """캡션을 본 맥락 포함 쪽만 '그림 1.'로 시작하면 평가자가 알아챈다. 서비스처럼 번호를 뗀다."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create([], numbered=True))
    out = tmp_path / "out"
    cc.main(["run", str(_pdf(tmp_path)), "--out", str(out)])
    row = _read(out / "평가지.csv")[0]
    assert {row["A 요약"], row["B 요약"]} == {"맥락 요약", "그림만 요약"}
    assert "<strong>요약:</strong> 그림 1." not in (out / "평가지.html").read_text(encoding="utf-8")   # 쪽 글의 캡션은 그대로


def test_unreadable_pdf_is_skipped_and_others_continue(tmp_path, monkeypatch):
    """깨진 PDF가 있어도 다른 PDF는 계속 설명하고, 읽지 못한 PDF는 이유와 함께 알린다."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create([]))
    folder = tmp_path / "pdfs"
    folder.mkdir()
    (folder / "a_broken.pdf").write_bytes(b"not a pdf")
    _pdf(tmp_path).rename(folder / "b_good.pdf")
    summary = cc.main(["run", str(folder), "--out", str(tmp_path / "out")])
    assert summary["items"] == 1
    assert summary["skipped"][0]["pdf"] == "a_broken.pdf" and "PDF를 읽지 못함" in summary["skipped"][0]["reason"]


def test_figure_is_skipped_when_either_arm_says_decorative(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create([], decorative_without=True))
    summary = cc.main(["run", str(_pdf(tmp_path)), "--out", str(tmp_path / "out")])
    assert summary["items"] == 0 and cc.WITHOUT in summary["skipped"][0]["reason"]


def test_context_arm_is_in_position_a_for_half_the_items(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setattr(Messages, "create", _fake_create([]))
    bars = tuple((10 + i, 20 + i, 30 + i) for i in range(6))
    out = tmp_path / "out"
    cc.main(["run", str(_pdf(tmp_path, bars=bars)), "--out", str(out)])
    key = _read(out / "짝_정답.csv")
    assert len(key) == 6 and sum(r["A"] == cc.WITH for r in key) == 3


def test_csv_cells_that_look_like_formulas_are_quoted():
    assert cc._cell("=HYPERLINK(1)") == "'=HYPERLINK(1)" and cc._cell("@x") == "'@x"
    assert cc._cell("막대그래프입니다") == "막대그래프입니다" and cc._cell(None) == ""


def test_score_reads_cp949_and_reports_missing_and_duplicated(tmp_path):
    key = tmp_path / "짝_정답.csv"
    _write(key, [{"문항": "1", "A": cc.WITH, "B": cc.WITHOUT}, {"문항": "2", "A": cc.WITHOUT, "B": cc.WITH},
                 {"문항": "3", "A": cc.WITH, "B": cc.WITHOUT}])
    sheet = tmp_path / "엑셀저장.csv"   # 한국어 윈도 엑셀의 'CSV (쉼표로 분리)'는 cp949
    with open(sheet, "w", encoding="cp949", newline="") as f:
        f.write("문항,선호\n1,A\n1,B\n2,같음\n")
    report = cc.main(["score", "--key", str(key), str(sheet)])
    ev = report["evaluators"][0]
    assert ev[cc.WITH] == 1 and ev["같음"] == 1 and ev["answered"] == 2
    assert ev["missing"] == ["3"] and ev["duplicated"] == ["1"]
