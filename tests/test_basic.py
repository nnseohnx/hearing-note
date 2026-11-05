"""기본 테스트. 실행: pytest"""
import pathlib
from hearing_note.table_describe import summarize, to_number
from hearing_note.verify import unsupported_numbers

SAMPLE = pathlib.Path(__file__).parent.parent / "samples" / "예시_정렬알고리즘.pdf"


def test_number():
    assert to_number("1,234") == 1234
    assert to_number("12.5%") == 12.5
    assert to_number("O(n)") is None


def test_table_summary():
    rows = [["지역", "2023", "2024"], ["서울", "10", "12"], ["부산", "7", "5"]]
    s = summarize(rows, "표 1. 지역별 판매량")
    assert s["row_header"] is True
    assert "2행 3열" in s["summary"] and s["title"] == "지역별 판매량"
    assert "서울" in s["summary"] and "부산" in s["summary"]
    assert s["sentences"][0] == "서울: 2023 10, 2024 12"


def test_verify():
    assert unsupported_numbers("병합 정렬은 12ms, 버블은 500ms", "버블 412, 병합 12") == ["500"]
    assert unsupported_numbers("1,000개", "1000") == []


def test_pipeline_runs_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from hearing_note.pipeline import run
    r = run(str(SAMPLE), "테스트")
    assert r["n_tables"] == 1
    assert r["n_figures"] == 2


def test_web(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    import app as webapp
    c = webapp.app.test_client()
    assert c.get("/").status_code == 200
    with open(SAMPLE, "rb") as f:
        res = c.post("/convert", data={"lecture": "정렬", "pdf": (f, "a.pdf")},
                     content_type="multipart/form-data")
    html = res.get_data(as_text=True)
    assert res.status_code == 200
    assert "<h1>정렬: 표·그래프 설명</h1>" in html
    assert 'scope="col"' in html


def test_ai_path_with_fake_response(monkeypatch):
    """API 키가 있을 때의 흐름을 가짜 응답으로 확인 (실제 요금 없음)."""
    import hearing_note.figure_describe as fd
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    fake = '```json\n{"decorative": false, "kind": "막대그래프", "summary": "퀵 정렬이 가장 빠름", ' \
           '"detail": "버블 412ms, 퀵 9ms.", "data": [["알고리즘","ms"],["버블","412"]], "evidence": []}\n```'
    monkeypatch.setattr(fd, "_ask_gemini", lambda png, prompt: fake)
    d = fd.describe(b"", {"lecture": "", "cur": "", "prev": "", "next": ""}, ["412"], "")
    assert d["kind"] == "막대그래프" and d["data"][1] == ["버블", "412"]
