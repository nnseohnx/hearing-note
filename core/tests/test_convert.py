"""Core 단위 테스트. 실행: poetry run pytest -q (또는 pip install -e .[dev] 후 pytest)

tests/test_basic.py(Flask 쪽)와 같은 샘플 PDF를 써서, 같은 로직(hearing_note/)을
Core API로 호출해도 같은 결과가 나오는지 확인한다.
"""
import pathlib

from fastapi.testclient import TestClient

from app.main import app

SAMPLE = pathlib.Path(__file__).resolve().parents[2] / "samples" / "예시_정렬알고리즘.pdf"

client = TestClient(app)


def test_convert_without_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with open(SAMPLE, "rb") as f:
        res = client.post(
            "/tools/hearing-note/convert",
            files={"pdf": ("a.pdf", f, "application/pdf")},
            data={"lecture": "정렬"},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["lecture"] == "정렬"
    assert body["n_tables"] == 1
    assert body["n_figures"] == 2


def test_convert_rejects_non_pdf():
    res = client.post(
        "/tools/hearing-note/convert",
        files={"pdf": ("a.txt", b"hello", "text/plain")},
        data={"lecture": "정렬"},
    )
    assert res.status_code == 400
