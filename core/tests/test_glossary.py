"""용어 읽기 도우미(glossary.py) 시험. 실행(core 폴더에서): poetry run pytest tests/test_glossary.py

지키는 것
  1) 사전에 있는 약어·그리스 문자는 AI 없이 읽는 법과 뜻을 붙인다. (RNN → 알엔엔, σ → 시그마)
  2) 사전에 없는 대문자 약어는 글자를 하나씩 읽는 법을 붙인다. 흔한 낱말(NOTE)과 로마 숫자(II)는 뺀다.
  3) AI는 사전에 없는 것만, 강의 하나에 한 번 부른다. 한글이 아닌 읽기는 쓰지 않고, 약어가 아니라고 한 것은 뺀다.
  4) AI가 실패하면 글자 읽기를 그대로 두고 이유를 notice 로 남긴다. 키가 없으면 부르지 않는다.
  5) 결과 화면 데이터(스키마)와 내려받기 HTML에 용어 표와 "이 쪽의 용어"가 들어간다.
실제 Claude는 부르지 않는다. _ask_claude 를 가짜 함수로 바꿔서 확인한다(요금 없음).
"""
import json

import pymupdf

import app.services.glossary as gl
from app.schemas.convert import ConvertResult
from app.services import export_html
from app.services.pipeline import run
from tests.test_pdf_extract import KOREAN, _bar_chart, _save

TEXT = "RNN과 LSTM을 비교한다. σ는 활성화 함수, ReLU를 쓴다. NOTE: XYZ 모델은 II장에서. relu는 소문자"


def _terms(found):
    return {t["term"]: t for t in found}


def test_dictionary_and_spelling():
    found = _terms(gl.find_terms([(1, TEXT), (3, "RNN 다시")]))
    assert found["RNN"]["reading"] == "알엔엔" and found["RNN"]["meaning"] == "순환 신경망"
    assert found["RNN"]["pages"] == [1, 3] and found["RNN"]["source"] == "dict"
    assert found["σ"]["reading"] == "시그마"
    assert found["ReLU"]["reading"] == "렐루"
    assert found["XYZ"]["reading"] == "엑스와이지" and found["XYZ"]["source"] == "spell"
    assert "NOTE" not in found and "II" not in found and "relu" not in found


def test_spell():
    assert gl.spell("MP3") == "엠피삼"
    assert gl.spell("RNN") == "알엔엔"


def test_no_key_no_call(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(gl, "_ask_claude", lambda prompt: (_ for _ in ()).throw(AssertionError("불렀음")))
    g = gl.build_glossary([(1, TEXT)], "딥러닝")
    assert g["notice"] is None and _terms(g["terms"])["XYZ"]["source"] == "spell"
    assert "RNN" in g["by_page"][1] and "σ" in g["by_page"][1]


def test_ai_fills_only_unknown(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")
    asked = []

    def fake(prompt):
        asked.append(prompt)
        return json.dumps({"terms": [
            {"term": "XYZ", "reading": "엑스와이지", "meaning": "예시 모델", "is_term": True},
            {"term": "ABC", "reading": "ABC", "meaning": "영어 읽기", "is_term": True},   # 한글이 아님 → 버림
            {"term": "HELLO", "reading": "헬로", "meaning": "", "is_term": False},          # 묻지 않은 것 → 무시
            {"term": "QWE", "reading": "큐더블유이", "meaning": "", "is_term": False},     # 약어 아님 → 뺌
        ]})
    monkeypatch.setattr(gl, "_ask_claude", fake)
    g = gl.build_glossary([(1, "XYZ와 ABC, QWE를 본다. RNN도")], "강의")
    found = _terms(g["terms"])
    assert len(asked) == 1 and "- RNN:" not in asked[0]   # 사전에 있는 것은 묻지 않는다
    assert found["XYZ"]["source"] == "ai" and found["XYZ"]["meaning"] == "예시 모델"
    assert found["ABC"]["source"] == "spell" and found["ABC"]["reading"] == "에이비씨"
    assert "QWE" not in found and "QWE" not in g["by_page"][1]


def test_long_unconfirmed_words_are_dropped(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    found = _terms(gl.build_glossary([(1, "NIKE SCAN 전략과 CEO, LSTM")], "")["terms"])
    assert "NIKE" not in found and "SCAN" not in found       # 4글자 이상 + AI 확인 없음 → 뺀다
    assert "CEO" in found and "LSTM" in found               # 3글자 약어와 사전 용어는 남는다


def test_ai_failure_is_reported(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake")

    def boom(prompt):
        raise RuntimeError("연결 안 됨")
    monkeypatch.setattr(gl, "_ask_claude", boom)
    g = gl.build_glossary([(1, "XYZ 모델")], "강의")
    assert gl.AI_FAILED in g["notice"] and _terms(g["terms"])["XYZ"]["reading"] == "엑스와이지"


def test_result_and_download_html(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((60, 60), "RNN 실험 결과 σ 값", fontname=KOREAN, fontsize=20)
    _bar_chart(page)
    r = run(_save(doc, tmp_path), "딥러닝")
    assert {"RNN", "σ"} <= {t["term"] for t in r["glossary"]}
    assert r["pages"] and "RNN" in r["pages"][0]["terms"]
    ConvertResult(**r)   # 스키마에 맞는가
    html = export_html.render(r, "AI 없음(기본 안내)")
    assert "용어 읽기 도우미" in html and "알엔엔" in html and "이 쪽의 용어:" in html
