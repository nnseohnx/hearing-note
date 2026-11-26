"""NVDA 사용자 테스트(2026-11-26)의 상위 문제 1~4 회귀 시험. 실행(core 폴더에서): poetry run pytest tests/test_nvda_fixes.py

  1) 수식 바로 위의 설명 글('버블 정렬의 비교 횟수')이 결과에서 빠지던 것 → 수식 이름(label)으로 제목에 넣는다
  2) MathML을 펼치면 NVDA가 영어로 읽는데 안내는 'MathCAT 추가 기능을 설치해야'였던 것 → 한국어 읽기를 먼저, 안내를 실제에 맞게
  3) 흐름도 옆의 '← 다시 가운데 값 고르기'가 그림에서 빠지고, 설명에서도 실행마다 빠지던 것
     → 그림 영역에 넣고, 설명에 빠지면 원본 글자 그대로 덧붙인다(missed_text)
  4) '확인 필요'가 근거 문장을 못 찾았다는 이유만으로 실행마다 붙었다 안 붙었다 하던 것, 근거를 보여 주지 않던 것
     → 근거 대조를 너그럽게(문장 부호·화살표·줄임표), 뺀 근거는 '참고'로 그대로 보여 주고, '확인 필요'는 숫자 대조에만,
       숫자가 나온 설명 문장을 함께 보여 준다
문제 5(수식 읽기의 모호함)는 tests/test_math.py 의 test_ambiguous_when_heard_nvda_2026_11_26 에 있다.
"""
import pymupdf

from app.schemas.convert import ConvertResult
from app.services import export_html
from app.services.pdf_extract import extract
from app.services.pipeline import run
from app.services.verify import checked_evidence_detail, missed_inner_text, sentences_with
from tests.test_pdf_extract import KOREAN, _arrow, _box, _image, _save
from tests.test_report import _deck, _fake_claude_with


def _formula_page(tmp_path) -> str:
    """자료구조_01 5쪽과 같은 짜임: 쪽 제목, 수식마다 위에 이름 줄(17pt), 수식(24pt). 이름 없는 수식과 문장 줄도 하나씩."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    page.insert_text((40, 60), "빅오 표기법", fontsize=30, fontname=KOREAN)
    page.insert_text((61, 138), "버블 정렬의 비교 횟수", fontsize=17, fontname=KOREAN)
    page.insert_text((91, 172), "T(n) = n(n - 1) / 2", fontsize=24)
    page.insert_text((61, 218), "이진 탐색의 비교 횟수", fontsize=17, fontname=KOREAN)
    page.insert_text((91, 252), "T(n) = log2 n + 1", fontsize=24)
    page.insert_text((61, 298), "이 식은 아래와 같이 정리된다.", fontsize=17, fontname=KOREAN)   # 문장: 이름이 아니다
    page.insert_text((91, 332), "y = 3x + 1", fontsize=24)
    page.insert_text((91, 430), "z = 2y", fontsize=24)                                       # 위에 아무것도 없다
    return _save(doc, tmp_path)


# ---------------------------------------------------------------- 문제 1: 수식 이름

def test_formula_gets_the_label_written_above_it(tmp_path):
    p = extract(_formula_page(tmp_path))[0]
    assert [f.label for f in p.formulas] == [
        "버블 정렬의 비교 횟수", "이진 탐색의 비교 횟수",
        "",    # '…정리된다.' 는 문장이라 이름으로 쓰지 않는다
        ""]    # 위에 붙은 줄이 없다 (멀리 있는 수식의 줄을 끌어오지 않는다)
    assert p.formulas[3].latex.replace(" ", "") == "z=2y"


def test_formula_label_goes_into_result_and_heading(tmp_path):
    r = run(_formula_page(tmp_path), "t", ai_time_budget=0)
    formulas = r["pages"][0]["formulas"]
    assert formulas[0]["label"] == "버블 정렬의 비교 횟수"
    assert ConvertResult.model_validate(r).pages[0].formulas[0].label == "버블 정렬의 비교 횟수"
    html = export_html.render(r, "규칙")
    # 제목은 '수식 N: 이름', 읽기 문장은 바로 아래 문단 (제목에 같은 읽기를 두 번 넣지 않는다)
    assert '<h3 id="m1" tabindex="-1">수식 1: 버블 정렬의 비교 횟수</h3>' in html
    assert f'<p class="say">{formulas[0]["reading"]}</p>' in html
    assert '1쪽 수식 1: 버블 정렬의 비교 횟수</a>' in html     # 목차에도 이름으로 (읽기 앞부분이 아니라)


# ---------------------------------------------------------------- 문제 2: MathML 안내

def test_mathml_help_says_english_and_gives_korean_reading_first(tmp_path):
    r = run(_formula_page(tmp_path), "t", ai_time_budget=0)
    html = export_html.render(r, "규칙")
    reading = r["pages"][0]["formulas"][0]["reading"]
    assert "MathCAT 추가 기능을 설치해야" not in html
    box = html[html.index("수식 1 구조로 탐색하기"):]
    assert "영어로 읽힐 수 있음" in box[:80]
    # 펼치면 한국어 읽기가 MathML보다 먼저 나온다
    assert box.index(f"한국어 읽기:</strong> {reading}") < box.index("<math")
    assert "한국어 규칙이 없어 영어로 읽습니다" in box


# ---------------------------------------------------------------- 문제 3: 흐름도의 되돌아가기 글

def test_arrow_note_beside_flowchart_is_part_of_the_figure(tmp_path):
    """흐름도 옆에 선 없이 글로만 적은 '← 다시 계산'은 그림 속 글자로 넣는다. 멀리 떨어진 화살표 글과 보통 글은 넣지 않는다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    ys = [60, 150, 240, 330]
    for i, (y, name) in enumerate(zip(ys, ["시작", "입력 받기", "계산", "출력"])):
        _box(page, (380, y, 580, y + 50), name)
        if i:
            _arrow(page, (480, ys[i - 1] + 50), (480, y))
    page.insert_text((250, 270), "← 다시 계산", fontsize=13, fontname=KOREAN)         # 상자 왼쪽 약 50pt
    page.insert_text((700, 180), "다른 이야기 줄", fontsize=13, fontname=KOREAN)        # 화살표 없는 글: 넣지 않음
    page.insert_text((20, 450), "→ 멀리 있는 글", fontsize=13, fontname=KOREAN)        # 멀리 떨어짐: 넣지 않음
    figs = extract(_save(doc, tmp_path))[0].figures
    assert len(figs) == 1
    joined = " ".join(figs[0].inner_text)
    assert "← 다시 계산" in joined
    assert "다른 이야기" not in joined and "멀리 있는" not in joined


def test_missed_inner_text_finds_dropped_loop_note():
    inner = ["시작: 정렬된 배열", "가운데 값 고르기", "찾는 값과 같은가? · 예 · 찾음: 끝", "아니요",
             "← 다시 가운데 값 고르기 · 작으면 왼쪽 절반 크면 오른쪽 절반"]
    told = ("정렬된 배열에서 시작해 가운데 값을 고릅니다. 찾는 값과 같은지 비교해 같으면 찾았으므로 끝납니다. "
            "아니면 작을 때 왼쪽 절반, 클 때 오른쪽 절반으로 범위를 좁힙니다.")
    assert missed_inner_text(inner, "다이어그램", told) == ["← 다시 가운데 값 고르기"]
    # 설명이 되돌아가기를 말하면(끝말이 달라도) 빠진 것이 없다
    assert missed_inner_text(inner, "다이어그램", told + " 그다음 다시 가운데 값을 고르며 반복합니다.") == []
    # 갈림길 이름표('아니요')는 설명이 '아니면'으로 말하므로 보충하지 않는다 (재테스트 2회차에 덧붙었다)
    assert missed_inner_text(["아니요", "예"], "다이어그램", "같지 않으면 범위를 줄입니다.") == []
    # 그래프는 화살표 글만 본다 (축 눈금·범례·색 글자 줄은 보지 않는다)
    assert missed_inner_text(["ms", "선형 탐색", "초록색 글자: 12 · 45"], "꺾은선그래프", "설명") == []
    assert missed_inner_text(["→ 증가 구간"], "꺾은선그래프", "설명") == ["→ 증가 구간"]


def test_pipeline_appends_missed_figure_text(tmp_path, monkeypatch):
    """AI 설명에 빠진 그림 속 글은 결과(missed_text)와 내려받기 HTML에 원본 글자 그대로 들어간다."""
    _fake_claude_with(monkeypatch, lambda n: {"kind": "다이어그램", "summary": "계산 순서",
                                              "detail": "시작에서 입력을 받고 계산한 뒤 출력합니다."})
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=540)
    ys = [60, 150, 240, 330]
    for i, (y, name) in enumerate(zip(ys, ["시작", "입력 받기", "계산", "출력"])):
        _box(page, (380, y, 580, y + 50), name)
        if i:
            _arrow(page, (480, ys[i - 1] + 50), (480, y))
    page.insert_text((250, 270), "← 다시 입력", fontsize=13, fontname=KOREAN)
    r = run(_save(doc, tmp_path), "t")
    fig = r["pages"][0]["figures"][0]
    assert fig["missed_text"] == ["← 다시 입력"]
    html = export_html.render(r, "Claude")
    assert "그림 속 글 보충:</strong>" in html and "“← 다시 입력”" in html


# ---------------------------------------------------------------- 문제 4: '확인 필요'는 규칙으로, 근거를 보여 준다

def test_evidence_matching_ignores_punctuation_arrows_and_ellipsis():
    src = "작으면 왼쪽 절반 / 크면 오른쪽 절반 ← 다시 가운데 값 고르기. 이진 탐색은 정렬된 배열에서 쓴다."
    kept, dropped = checked_evidence_detail(
        ["다시 가운데 값 고르기",                 # 화살표를 뺐다
         "작으면 왼쪽 절반, 크면 오른쪽 절반",       # 문장 부호가 다르다
         "이진 탐색은 … 배열에서 쓴다",            # 줄임표로 가운데를 줄였다
         "배열에서 쓴다 … 이진 탐색은",            # 순서가 뒤바뀐 조각은 근거가 아니다
         "원본에 없는 문장"], src)
    assert kept == ["다시 가운데 값 고르기", "작으면 왼쪽 절반, 크면 오른쪽 절반", "이진 탐색은 … 배열에서 쓴다"]
    assert dropped == ["배열에서 쓴다 … 이진 탐색은", "원본에 없는 문장"]
    # AI가 프롬프트의 자료 이름표를 붙여 옮긴 문장도 찾는다 (재테스트의 자료구조_01 그림 3)
    assert checked_evidence_detail(["[이 쪽의 글] 이진 탐색은 정렬된 배열에서 쓴다"], src)[1] == []
    assert checked_evidence_detail(["[이 쪽의 글] 원본에 없는 문장"], src)[1] == ["[이 쪽의 글] 원본에 없는 문장"]
    # 같은 입력이면 언제나 같은 판정
    assert checked_evidence_detail(["원본에 없는 문장"], src) == checked_evidence_detail(["원본에 없는 문장"], src)


def test_item_count_matching_the_value_table_is_not_flagged():
    """'언어 5가지'의 5는 그림에 적혀 있지 않아도 값 표의 항목 수와 같으면 '확인 필요'가 아니다. 다르면 그대로 알린다."""
    from app.services.verify import item_count_matches
    data = [["언어", "%"], ["파이썬", "64"], ["C", "41"], ["자바", "33"], ["C++", "22"], ["자바스크립트", "12"]]
    assert item_count_matches("5", "언어 5가지를 비교한 그래프", data)
    assert not item_count_matches("6", "언어 6가지를 비교한 그래프", data)      # 값 표와 다르다
    assert not item_count_matches("5", "5배 많습니다", data)                   # 항목 수를 센 말이 아니다
    assert not item_count_matches("5", "언어 5가지", [])                        # 값 표가 없다


def test_sentences_with_numbers():
    detail = "버블 정렬은 12ms에서 2,880ms로 늘어납니다. 선형 탐색은 2에서 32로 늘어납니다. 7배 빠릅니다."
    assert sentences_with(["2880", "7"], detail) == ["버블 정렬은 12ms에서 2,880ms로 늘어납니다.", "7배 빠릅니다."]


def test_dropped_evidence_alone_is_not_a_check_needed_warning(tmp_path, monkeypatch):
    """근거 문장을 원본에서 못 찾은 것만으로는 '확인 필요'를 붙이지 않는다. 뺀 문장은 접어서 그대로 보여 준다.
    (1차 변환의 그림 3: 값이 모두 맞는데 '원본에 없는 내용이 섞였을 수 있습니다'가 붙었다)"""
    _fake_claude_with(monkeypatch, lambda n: {"evidence": ["1쪽 제목", "AI가 바꿔 적은 근거 문장"]})
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    r = run(pdf, "t")
    fig = r["pages"][0]["figures"][0]
    assert fig["evidence_unfound"] == ["AI가 바꿔 적은 근거 문장"] and fig["evidence_dropped"] == 1
    html = export_html.render(r, "Claude")
    assert "확인 필요" not in html
    assert "원본에서 찾지 못한 근거 문장 (1개)" in html and "<li>AI가 바꿔 적은 근거 문장</li>" in html
    assert "원본에 없는 숫자는 없었습니다" in html


def test_number_warning_shows_the_sentence(tmp_path, monkeypatch):
    """원본에 없는 숫자로 '확인 필요'를 붙일 때, 그 숫자가 나온 설명 문장을 함께 보여 준다."""
    _fake_claude_with(monkeypatch, lambda n: {"summary": "단계 비교 사진",
                                              "detail": "왼쪽은 준비 단계입니다. 오른쪽은 7단계입니다."})
    pdf = _deck(tmp_path, 1, {0: [((280, 150, 680, 430), _image(400, 280, seed=3))]})
    r = run(pdf, "t")
    fig = r["pages"][0]["figures"][0]
    assert fig["warn"] == ["7"] and fig["warn_sentences"] == ["오른쪽은 7단계입니다."]
    html = export_html.render(r, "Claude")
    warn = html[html.index('<div class="warn">'):]
    assert "확인 필요:" in warn and "<li>오른쪽은 7단계입니다.</li>" in warn[:warn.index("</div>")]


# ---------------------------------------------------------------- 코드 리뷰(2026-11-26)에서 나온 경우

def test_lead_in_lines_and_deco_bullets_are_not_formula_labels(tmp_path):
    """'다음과 같이', '정리하면 다음과 같음', '아래 식에서 …', 장식 글머리표 줄은 수식 이름이 아니다."""
    doc = pymupdf.open()
    page = doc.new_page(width=960, height=700)
    lines = ["다음과 같이", "정리하면 다음과 같음", "식으로 나타내 보자", "따라서 다음이 성립",
             "아래 식에서 n은 데이터 개수", "Ø 평균의 정의"]
    for i, t in enumerate(lines):
        y = 60 + i * 100
        page.insert_text((61, y), t, fontsize=17, fontname=KOREAN)
        page.insert_text((91, y + 34), f"y = {i + 2}x + 1", fontsize=24)
    p = extract(_save(doc, tmp_path))[0]
    assert len(p.formulas) == len(lines)
    assert [f.label for f in p.formulas] == [""] * len(lines)


def test_missed_text_ignores_case_and_noun_endings():
    told = "스택에 push 로 넣고 pop 으로 꺼냅니다. 입력을 받아 계산합니다."
    assert missed_inner_text(["Stack", "Push", "Pop", "입력 받기"], "다이어그램", told) == ["Stack"]


def test_evidence_without_letters_or_with_changed_decimals_is_not_found():
    src = "성장률은 3.5%이다. (1)과 (2)를 비교한다. 12개"
    kept, dropped = checked_evidence_detail(["→ → → →", "[캡션] ……", "성장률은 35%", "성장률은 3.5%"], src)
    assert kept == ["성장률은 3.5%"]
    assert dropped == ["→ → → →", "[캡션] ……", "성장률은 35%"]
