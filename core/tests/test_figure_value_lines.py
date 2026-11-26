"""그래프 값은 글로 먼저: 내려받기 HTML의 상세 설명 안에 '값을 하나씩 읽으면' 줄이 있고, 값 표는 접혀 있다."""
import re

from app.schemas.convert import ConvertResult
from app.services import export_html


def _result(kind):
    fig = {"no": 1, "kind": kind, "summary": "OTT 이용 기기", "detail": "가로 막대그래프입니다.",
           "data": [["기기", "2020년(%)", "2021년(%)"], ["PC", "15.3", "14.2"], ["스마트폰", "45.9", ""]],
           "data_source": "label"}
    r = {"lecture": "시험", "n_pages": 1, "n_tables": 0, "n_figures": 1, "n_formulas": 0,
         "pages": [{"number": 1, "title": "1쪽", "figures": [fig]}]}
    return ConvertResult(**r).model_dump()


def test_graph_values_are_read_as_sentences_and_table_is_folded():
    html = export_html.render(_result("막대그래프"), "AI 없음")
    assert "값을 하나씩 읽으면:" in html
    assert "<li>PC: 2020년(%) 15.3, 2021년(%) 14.2</li>" in html
    assert "<li>스마트폰: 2020년(%) 45.9</li>" in html            # 빈 칸은 읽지 않는다
    assert "그림 1의 값을 표로 보기" in html                       # 값 표는 펼치기 안에
    assert 'class="graph-sound"' in html


def test_photographed_table_keeps_table_open():
    html = export_html.render(_result("표"), "AI 없음")
    assert "값을 하나씩 읽으면:" not in html
    assert "그림 1의 값을 표로 보기" not in html
    assert 'class="graph-sound"' not in html
