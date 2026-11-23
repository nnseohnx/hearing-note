"""비교 화면 도구(review_run.py) 시험. 실제 Claude를 부르지 않고, SDK 호출 자리에 가짜 응답을 넣는다."""
import json
from types import SimpleNamespace

import pymupdf
from anthropic.resources.messages import Messages

from app.tools import review_run as rr

KOREAN = "korea"


def _pdf(tmp_path):
    """그래프 한 개(1쪽), 찾을 것이 없는 쪽(2쪽), 수식 한 줄(3쪽)짜리 PDF.
    변환 결과에는 2쪽이 빠지므로, 비교 화면이 쪽을 순서가 아니라 번호로 짝짓는지 본다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((40, 60), "학과별 수강생", fontsize=24, fontname=KOREAN)
    page.draw_line((140, 400), (140, 120), color=(0, 0, 0))
    page.draw_line((140, 400), (800, 400), color=(0, 0, 0))
    for i, v in enumerate((48, 35, 22)):
        top = 400 - v * 4
        page.draw_rect(pymupdf.Rect(170 + i * 200, top, 290 + i * 200, 400), color=None, fill=(0.2, 0.4, 0.75))
        page.insert_text((220 + i * 200, top - 4), str(v), fontsize=11)
    page.insert_text((300, 440), "그림 1. 학과별 수강생 수", fontsize=12, fontname=KOREAN)
    doc.new_page(width=960, height=540).insert_text((40, 60), "목차", fontsize=24, fontname=KOREAN)   # 찾을 것이 없는 쪽
    page = doc.new_page(width=960, height=540)
    page.insert_text((40, 60), "분산", fontsize=24, fontname=KOREAN)
    page.insert_text((100, 200), "s = (x - m) / n", fontsize=20)
    path = tmp_path / "sample.pdf"
    doc.save(path)
    return path


def _fake_create(calls):
    def create(self, **kwargs):
        calls.append(kwargs)
        content = kwargs["messages"][0]["content"]
        image = isinstance(content, list) and any(b.get("type") == "image" for b in content)
        text = json.dumps({"seen": ["48", "35", "22"], "decorative": False, "kind": "막대그래프",
                           "summary": "첫 학과가 48명으로 가장 많음", "detail": "막대그래프입니다.",
                           "data": [["학과", "명"], ["가", "48"], ["나", "35"], ["다", "22"]], "data_source": "label",
                           "evidence": []}, ensure_ascii=False) if image else '{"answers": []}'
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn",
                               model="claude-haiku-5-5", usage=SimpleNamespace(input_tokens=1000, output_tokens=2000))
    return create


def test_review_page_puts_original_next_to_result(tmp_path, monkeypatch):
    """비교 화면에 원본(AI가 받은 그림, 원본 쪽 이미지, 수식 자리)과 변환 결과, 호출 시간·비용이 함께 들어간다."""
    calls = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")
    monkeypatch.setenv("CLAUDE_MODEL", "claude-haiku-5-5")
    monkeypatch.setattr(Messages, "create", _fake_create(calls))
    out = tmp_path / "out"
    summary = rr.main([str(_pdf(tmp_path)), "--out", str(out), "--effort", "high"])

    assert calls and all(c["output_config"]["effort"] == "high" for c in calls)   # --effort 로 바꿔서 부른다
    assert summary[0]["calls"] == len(calls) and summary[0]["figures"] == 1
    # 단가: 입력 1000 × 0.10 + 출력 2000 × 0.50 (달러 / 100만 토큰)
    assert abs(summary[0]["cost_usd"] - len(calls) * 0.0011) < 1e-9
    page = (out / "sample_비교.html").read_text(encoding="utf-8")
    assert "<h1>" in page and '<h2 id="p1">' in page and '<h3 id="p1-f1">' in page and '<h3 id="p3-m1">' in page and 's = (x - m) / n' in page
    assert "AI가 받은 그림" in page and "원본 1쪽 전체" in page and "원본에서 잘라 낸 자리" in page
    assert "첫 학과가 48명으로 가장 많음" in page
    assert "Claude 호출 1번" in page and "None" not in page   # 그 그림의 호출이 그림 옆에 붙는다
    assert page.count('<th scope="col">') >= 2               # 값 표는 머리글 칸을 가진 표
    assert (out / "호출기록.csv").exists() and (out / "요약.json").exists()


def test_review_restores_sdk_and_pipeline(tmp_path, monkeypatch):
    """끝나면 SDK 호출과 pipeline 의 함수를 원래대로 되돌린다. (다른 시험·코드에 감싼 함수가 남지 않게)"""
    from app.services import pipeline
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    before = (Messages.create, pipeline.describe, pipeline.describe_formulas)
    rr.main([str(_pdf(tmp_path)), "--out", str(tmp_path / "out")])
    assert (Messages.create, pipeline.describe, pipeline.describe_formulas) == before
