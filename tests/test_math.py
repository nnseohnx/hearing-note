r"""수식 변환 테스트. 실행: pytest tests/test_math.py

계획서 목표: 수식 한국어 읽기 단위 테스트 100건. 지금은 1차로 핵심 규칙만 넣었다.
새 규칙을 만들면 READING_CASES 에 (원문, 기대 읽기) 한 줄을 추가하면 된다.
"""
import xml.etree.ElementTree as ET
import pymupdf
import pytest
from hearing_note.math_describe import describe, find_formulas, normalize, to_korean

READING_CASES = [
    # 분수
    (r"\frac{a}{b}", "b 분의 a"),
    (r"\frac12", "2 분의 1"),
    (r"\frac{a+b}{c}", "분수 시작, c 분의 a 플러스 b, 분수 끝"),
    # 거듭제곱·첨자
    ("x^{2}", "x 제곱"),
    ("x^3", "x 세제곱"),
    ("x^{n}", "x 의 n 제곱"),
    ("e^{-x}", "e 의 마이너스 x 제곱"),
    ("a_{i}", "a 아래첨자 i"),
    ("x_1^2", "x 아래첨자 1 제곱"),
    ("90^\\circ", "90 도"),
    # 루트
    (r"\sqrt{x}", "루트 x"),
    (r"\sqrt{x+1}", "루트 시작, x 플러스 1, 루트 끝"),
    (r"\sqrt[3]{8}", "3 제곱근 8"),
    # 연산·관계
    ("a + b - c = d", "a 플러스 b 마이너스 c 이퀄 d"),
    (r"a \times b \div c", "a 곱하기 b 나누기 c"),
    (r"x \leq y \geq z \neq w", "x 작거나 같음 y 크거나 같음 z 같지 않음 w"),
    (r"x \pm 1", "x 플러스 마이너스 1"),
    ("f(x)", "f 괄호 열고 x 괄호 닫고"),
    ("n!", "n 팩토리얼"),
    # 그리스 문자·함수
    (r"\alpha + \beta", "알파 플러스 베타"),
    (r"2\pi r", "2 파이 r"),
    (r"\sin x", "사인 x"),
    (r"\log_2 n", "밑이 2 인 로그 n"),
    # 큰 연산자
    (r"\sum_{i=1}^{n} i", "i 이퀄 1 부터 n 까지의 합, i"),
    (r"\int_0^1 x \, dx", "0 부터 1 까지 적분, x d x"),
    (r"\lim_{x \to 0} x", "x 화살표 0 일 때의 극한, x"),
    # 기타
    (r"\binom{n}{k}", "n C k"),
    (r"\vec{v}", "벡터 v"),
    (r"\bar{x}", "x 바"),
    (r"\text{속도} = \frac{\text{거리}}{\text{시간}}", "속도 이퀄 시간 분의 거리"),
    (r"\left( a \right)", "괄호 열고 a 괄호 닫고"),
    # PDF에서 나오는 유니코드 수식
    ("x² + y² = z²", "x 제곱 플러스 y 제곱 이퀄 z 제곱"),
    ("a₁ + a₂", "a 아래첨자 1 플러스 a 아래첨자 2"),
    ("√(x+1)", "루트 시작, x 플러스 1, 루트 끝"),
    ("E = mc²", "E 이퀄 m c 제곱"),
    ("n = 10,000", "n 이퀄 10,000"),
    ("$x^2$", "x 제곱"),
]


@pytest.mark.parametrize("src,expected", READING_CASES)
def test_reading(src, expected):
    assert to_korean(src) == expected


@pytest.mark.parametrize("src", [c[0] for c in READING_CASES])
def test_mathml_is_valid_xml(src):
    d = describe(src)
    root = ET.fromstring(d["mathml"])  # 깨진 MathML이면 여기서 오류
    assert root.tag == "{http://www.w3.org/1998/Math/MathML}math"
    assert root.get("alttext") == d["reading"]


def test_mathml_structure():
    ml = describe(r"\frac{a}{b}")["mathml"]
    assert "<mfrac><mrow><mi>a</mi></mrow><mrow><mi>b</mi></mrow></mfrac>" in ml
    assert "<msup>" in describe("x^2")["mathml"]
    assert "<munderover>" in describe(r"\sum_{i=1}^{n} i")["mathml"]


def test_mathml_escapes_special_chars():
    ml = describe("a < b")["mathml"]
    assert "<mo>&lt;</mo>" in ml
    ET.fromstring(ml)


def test_unknown_command_is_reported():
    d = describe(r"\foo{x} + 1")
    assert d["unknown"] == [r"\foo"]
    assert d["ok"] is True


def test_normalize():
    assert normalize("x² + y₁") == "x^{2} + y_{1}"
    assert normalize("$\\frac{a}{b}$") == r"\frac{a}{b}"
    assert normalize("sin x") == r"\sin x"


@pytest.mark.parametrize("line,expected", [
    (r"Inline $\frac{a}{b}$ example", [r"\frac{a}{b}"]),
    ("x² + y² = z²", ["x² + y² = z²"]),
    ("T(n) = 2T(n/2) + n", ["T(n) = 2T(n/2) + n"]),
    (r"\sum_{i=1}^{n} i", [r"\sum_{i=1}^{n} i"]),
    ("a = 3", ["a = 3"]),
])
def test_find_formulas(line, expected):
    assert find_formulas(line) == expected


@pytest.mark.parametrize("line", [
    "5주차: 정렬 알고리즘 성능 비교",
    "표 1. 정렬 알고리즘별 시간 복잡도와 실행 시간(ms, n=10,000)",
    "Time complexity = O(n^2)",
    "https://example.com/?x=1",
    "Price $5 and $10",
    "O(n log n)",
])
def test_not_formulas(line):
    assert find_formulas(line) == []


def test_pipeline_finds_formulas(tmp_path, monkeypatch):
    """수식이 든 PDF를 만들어 전체 흐름(PDF → 결과)을 확인한다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    pdf = tmp_path / "math.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Pythagoras", fontsize=16)
    page.insert_text((72, 120), "x^2 + y^2 = z^2", fontsize=14)
    page.insert_text((72, 160), r"Fraction $\frac{a}{b}$ here", fontsize=14)
    doc.save(pdf)

    from hearing_note.pipeline import run
    r = run(str(pdf), "test")
    assert r["n_formulas"] == 2
    readings = [m["reading"] for m in r["pages"][0]["formulas"]]
    assert readings == ["x 제곱 플러스 y 제곱 이퀄 z 제곱", "b 분의 a"]


def test_sample_pdf_has_no_false_formulas(monkeypatch):
    """예시 PDF(표·그래프만 있음)에서 수식을 잘못 찾지 않는지."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    from tests.test_basic import SAMPLE
    from hearing_note.pipeline import run
    assert run(str(SAMPLE), "t")["n_formulas"] == 0
