r"""수식 변환 테스트. 실행: pytest tests/test_math.py

계획서 목표: 수식 한국어 읽기 단위 테스트 100건. 1차(37건)는 핵심 규칙, 2차는 절댓값·행렬·미분·전치,
집합·논리·통계 기호와 PDF에서 뽑힌 글자를 더했다. 1차 37건의 기대 읽기는 팀이 정한 규칙이므로 바꾸지 않는다.
새 규칙을 만들면 READING_CASES 에 (원문, 기대 읽기) 한 줄을 추가하면 된다.
"""
import pathlib
import xml.etree.ElementTree as ET
import pymupdf
import pytest
from app.services.math_describe import describe, find_formulas, formula_fragment, has_math_signs, normalize, to_korean

READING_CASES = [
    # 글자로 쓴 함수 호출 (괄호 앞 낱말을 이름으로 묶을 때 sin·log 가 '\sin'으로 읽히지 않게, 2026-11-23 리뷰)
    ("f(x) = sin(x)", "f 괄호 열고 x 괄호 닫고 이퀄 사인 괄호 열고 x 괄호 닫고"),
    ("T(n) = O(n log(n))", "T 괄호 열고 n 괄호 닫고 이퀄 빅오 괄호 열고 n 로그 괄호 열고 n 괄호 닫고 괄호 닫고"),
    ("max(a, b)", "맥스 괄호 열고 a 쉼표 b 괄호 닫고"),
    ("exp(-x)", "익스포넨셜 괄호 열고 마이너스 x 괄호 닫고"),
    ("√(exp(x))", "루트 시작, 익스포넨셜 괄호 열고 x 괄호 닫고, 루트 끝"),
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

    # ---- 2차 (2026-11): 여기부터 새로 정한 읽기. 팀이 고칠 때는 math_describe.py 의 규칙과 같이 고친다 ----
    # PDF에서 뽑힌 글자: 결합 윗줄, 수학용 기울임 글자, 규칙에 없는 영어 낱말
    ("x̄", "x 바"),
    ("ȳ = 3", "y 바 이퀄 3"),
    ("𝑁_{𝑡} = 𝑁_{0} 𝑒^{𝑟𝑡}", "N 아래첨자 t 이퀄 N 아래첨자 0 e 의 r t 제곱"),
    ("𝜆 = 𝑒^{𝑟}", "람다 이퀄 e 의 r 제곱"),
    ("x = roots(c)", "x 이퀄 roots 괄호 열고 c 괄호 닫고"),
    ("c = poly(r)", "c 이퀄 poly 괄호 열고 r 괄호 닫고"),
    ("y′ = 2x", "y 프라임 이퀄 2 x"),
    # pdf_extract.py 가 아래첨자를 _{ } 로 내보낸 줄 + data/testset/annotations.csv 의 수식
    ("x̄ = (1/n) Σ x_{i}", "x 바 이퀄 괄호 열고 1 나누기 n 괄호 닫고 합 x 아래첨자 i"),
    ("σ^{2} = (1/n) Σ (x_{i} − μ)^{2}",
     "시그마 제곱 이퀄 괄호 열고 1 나누기 n 괄호 닫고 합 괄호 열고 x 아래첨자 i 마이너스 뮤 괄호 닫고 제곱"),
    ("T(n) = n(n − 1) / 2 = O(n^{2})",
     "T 괄호 열고 n 괄호 닫고 이퀄 n 괄호 열고 n 마이너스 1 괄호 닫고 나누기 2 이퀄 빅오 괄호 열고 n 제곱 괄호 닫고"),
    ("T(n) = log_{2} n + 1 = O(log n)",
     "T 괄호 열고 n 괄호 닫고 이퀄 밑이 2 인 로그 n 끝, 플러스 1 이퀄 빅오 괄호 열고 로그 n 괄호 닫고"),
    ("lim_{x→0} (sin x) / x = 1", "x 화살표 0 일 때의 극한, 괄호 열고 사인 x 괄호 닫고 나누기 x 이퀄 1"),
    ("∫₀¹ x² dx = 1/3", "0 부터 1 까지 적분, x 제곱 d x 이퀄 1 나누기 3"),
    ("∫_{0}^{1} x^{2} dx", "0 부터 1 까지 적분, x 제곱 d x"),
    ("log_{2} n", "밑이 2 인 로그 n"),
    ("x_{i}", "x 아래첨자 i"),
    ("d/dx x^{n} = n x^{n−1}", "x 에 대한 미분, x 의 n 제곱 이퀄 n 곱하기 x 의 n 마이너스 1 제곱"),
    # 절댓값·노름·바닥·천장 (짝이 맞을 때만. 짝이 안 맞으면 '세로선'으로 중립)
    ("|x|", "절댓값 x"),
    (r"\left| x-a \right|", "절댓값 시작, x 마이너스 a, 절댓값 끝"),
    ("|a| + |b|", "절댓값 a 플러스 절댓값 b"),
    ("|x|^{2}", "절댓값 x 제곱"),
    ("P(A|B) = P(A ∩ B) / P(B)",
     "P 괄호 열고 A 세로선 B 괄호 닫고 이퀄 P 괄호 열고 A 교집합 B 괄호 닫고 나누기 P 괄호 열고 B 괄호 닫고"),
    (r"P(A \mid B)", "P 괄호 열고 A 세로선 B 괄호 닫고"),
    (r"\{x \mid x > 0\}", "중괄호 열고 x 세로선 x 큼 0 중괄호 닫고"),
    (r"\|v\|", "노름 v"),
    (r"\lfloor x \rfloor", "바닥 함수 x"),
    (r"\lceil n/2 \rceil", "천장 함수 시작, n 나누기 2, 천장 함수 끝"),
    # 전치·역·여집합·한쪽 극한 (제곱으로 단정하지 않는다)
    ("A^{T}", "A 의 전치"),
    (r"(AB)^{T} = B^{T} A^{T}", "괄호 열고 A B 괄호 닫고 의 위첨자 T 이퀄 B 의 전치 A 의 전치"),
    (r"(1+r)^{T}", "괄호 열고 1 플러스 r 괄호 닫고 의 위첨자 T"),
    (r"A^{\mathrm{T}}", "A 의 전치"),
    (r"\beta^{T} x", "베타 의 전치 x"),
    (r"\begin{pmatrix} 1 & 2 \end{pmatrix}^{T}", "1행 2열 행렬 시작; 1행: 1, 2; 행렬 끝 의 전치"),
    (r"\mathbf{x}^{\top} A \mathbf{x}", "x 의 전치 A x"),
    ("A^{-1}", "A 의 역"),
    ("AA^{-1} = I", "A A 의 역 이퀄 I"),
    ("f^{-1}(x)", "f 의 역함수 괄호 열고 x 괄호 닫고"),
    (r"\sin^{-1} x", "사인 의 역함수 x"),
    ("x^{-1}", "x 의 마이너스 1 제곱"),
    ("A^{c}", "A 의 여집합"),
    (r"\lim_{x \to 0^{+}} f(x)", "x 화살표 0 플러스 일 때의 극한, f 괄호 열고 x 괄호 닫고"),
    # 미분 (분자·분모가 d·∂ 짝으로 맞을 때만. 아니면 보통 분수로)
    (r"\frac{d}{dx}", "x 에 대한 미분"),
    (r"\frac{d}{dx} x^{2} = 2x", "x 에 대한 미분, x 제곱 이퀄 2 x"),
    (r"\frac{dy}{dx}", "y 의 x 에 대한 미분"),
    (r"\frac{dx}{dt}", "x 의 t 에 대한 미분"),
    (r"\frac{d^{2}y}{dx^{2}}", "y 의 x 에 대한 2계 미분"),
    (r"\frac{\partial f}{\partial x}", "f 의 x 에 대한 편미분"),
    (r"\frac{\partial}{\partial t}", "t 에 대한 편미분"),
    (r"\frac{\partial^{2} f}{\partial x \partial y}", "f 의 x, y 에 대한 2계 편미분"),
    ("dy/dx = 2x", "y 의 x 에 대한 미분 이퀄 2 x"),
    ("∂f/∂x", "f 의 x 에 대한 편미분"),
    (r"\frac{d}{2}", "2 분의 d"),
    # 행렬·경우 나누기·여러 줄
    (r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}", "2행 2열 행렬 시작; 1행: a, b; 2행: c, d; 행렬 끝"),
    (r"A = \begin{bmatrix} 1 & 2 \\ 3 & 4 \end{bmatrix}",
     "A 이퀄 2행 2열 행렬 시작; 1행: 1, 2; 2행: 3, 4; 행렬 끝"),
    (r"\begin{pmatrix} x \\ y \\ z \end{pmatrix}", "3행 1열 행렬 시작; 1행: x; 2행: y; 3행: z; 행렬 끝"),
    (r"\begin{vmatrix} a & b \\ c & d \end{vmatrix} = ad - bc",
     "2행 2열 행렬식 시작; 1행: a, b; 2행: c, d; 행렬식 끝 이퀄 a d 마이너스 b c"),
    (r"\begin{array}{cc} a & b \\ c & d \end{array}", "2행 2열 배열 시작; 1행: a, b; 2행: c, d; 배열 끝"),
    (r"|x| = \begin{cases} x & x \geq 0 \\ -x & x < 0 \end{cases}",
     "절댓값 x 이퀄 경우 나누기 시작; x, 조건 x 크거나 같음 0; 마이너스 x, 조건 x 작음 0; 경우 나누기 끝"),
    (r"f(x) = \begin{cases} 1 & \text{if } x > 0 \\ 0 & \text{otherwise} \end{cases}",
     "f 괄호 열고 x 괄호 닫고 이퀄 경우 나누기 시작; 1, 조건 if x 큼 0; 0, 조건 otherwise; 경우 나누기 끝"),
    (r"\begin{aligned} y &= 2x + 1 \\ &= 5 \end{aligned}",
     "여러 줄 수식 시작; 1줄: y 이퀄 2 x 플러스 1; 2줄: 이퀄 5; 여러 줄 수식 끝"),
    # 큰 연산자 더하기
    (r"\iint_{D} f \, dA", "D 에서 이중적분, f d A"),
    (r"\iiint_{V} dV", "V 에서 삼중적분, d V"),
    (r"\oint_{C} F \cdot dr", "C 에서 폐곡선 적분, F 곱하기 d r"),
    (r"\sup_{x \in A} f(x)", "x 원소 A 에 대한 상한, f 괄호 열고 x 괄호 닫고"),
    (r"\max_{1 \leq i \leq n} a_{i}", "1 작거나 같음 i 작거나 같음 n 에 대한 맥스, a 아래첨자 i"),
    (r"\limsup_{n \to \infty} a_{n}", "n 화살표 무한대 일 때의 상극한, a 아래첨자 n"),
    (r"\arg\max_{x} f(x)", "x 에 대한 아그맥스, f 괄호 열고 x 괄호 닫고"),
    (r"\prod_{i=1}^{n} a_{i}", "i 이퀄 1 부터 n 까지의 곱, a 아래첨자 i"),
    (r"\int_{a}^{b} f(x) \, dx = F(b) - F(a)",
     "a 부터 b 까지 적분, f 괄호 열고 x 괄호 닫고 d x 이퀄 F 괄호 열고 b 괄호 닫고 마이너스 F 괄호 열고 a 괄호 닫고"),
    (r"\sum_{k=0}^{\infty} \frac{x^{k}}{k!}", "k 이퀄 0 부터 무한대 까지의 합, 분수 시작, k 팩토리얼 분의 x 의 k 제곱, 분수 끝"),
    (r"\lim_{n \to \infty} \left(1 + \frac{1}{n}\right)^{n} = e",
     "n 화살표 무한대 일 때의 극한, 괄호 열고 1 플러스 n 분의 1 괄호 닫고 의 n 제곱 이퀄 e"),
    # 함수 이름
    (r"\sinh x", "하이퍼볼릭 사인 x"),
    (r"\cosh x", "하이퍼볼릭 코사인 x"),
    (r"\sec^{2} x", "시컨트 제곱 x"),
    (r"\csc x + \cot x", "코시컨트 x 끝, 플러스 코탄젠트 x"),
    (r"\arcsin x", "아크사인 x"),
    (r"\arctan x", "아크탄젠트 x"),
    (r"\arg z", "편각 z"),
    (r"\gcd(a, b) = 1", "최대공약수 괄호 열고 a 쉼표 b 괄호 닫고 이퀄 1"),
    (r"\dim V = n", "차원 V 이퀄 n"),
    (r"\ker T", "커널 T"),
    (r"\operatorname{rank}(A) = 2", "랭크 괄호 열고 A 괄호 닫고 이퀄 2"),
    (r"\operatorname{tr}(A)", "대각합 괄호 열고 A 괄호 닫고"),
    # 관계·기하 기호
    (r"\vec{a} \perp \vec{b}", "벡터 a 수직 벡터 b"),
    (r"l_{1} \parallel l_{2}", "l 아래첨자 1 평행 l 아래첨자 2"),
    (r"\epsilon \ll 1", "엡실론 매우 작음 1"),
    (r"N \gg 1", "N 매우 큼 1"),
    (r"\overrightarrow{AB}", "벡터 A B"),
    (r"\langle u, v \rangle", "꺾쇠 열고 u 쉼표 v 꺾쇠 닫고"),
    (r"x \not\in A", "x 원소 아님 A"),
    # 집합·논리 (이산수학)
    (r"\neg (p \land q) \iff \neg p \lor \neg q", "부정 괄호 열고 p 그리고 q 괄호 닫고 필요충분조건 부정 p 또는 부정 q"),
    (r"p \leftrightarrow q", "p 양쪽 화살표 q"),
    (r"A \setminus B", "A 차집합 B"),
    (r"A \subsetneq B", "A 진부분집합 B"),
    (r"B \supseteq A", "B 포함하거나 같음 A"),
    (r"A \cup B = \varnothing", "A 합집합 B 이퀄 공집합"),
    (r"\forall x \in \mathbb{R}, x^{2} \geq 0", "모든 x 원소 R 쉼표 x 제곱 크거나 같음 0"),
    (r"\nexists x", "존재하지 않음 x"),
    (r"\therefore x = 1", "그러므로 x 이퀄 1"),
    (r"a \equiv b \pmod{n}", "a 합동 b 모드 n"),
    (r"a \bmod n", "a 모드 n"),
    (r"x \mapsto x^{2}", "x 대응 x 제곱"),
    (r"A \oplus B", "A 원 플러스 B"),
    (r"\binom{n}{k} = \frac{n!}{k!(n-k)!}",
     "n C k 이퀄 분수 시작, k 팩토리얼 괄호 열고 n 마이너스 k 괄호 닫고 팩토리얼 분의 n 팩토리얼, 분수 끝"),
    # 통계 기호
    (r"X \sim N(\mu, \sigma^{2})", "X 따름 N 괄호 열고 뮤 쉼표 시그마 제곱 괄호 닫고"),   # 확률변수 ∼ 분포(…)는 규칙으로 "따름"
    (r"\bar{x} \pm z_{\alpha/2} \frac{\sigma}{\sqrt{n}}",
     "x 바 플러스 마이너스 z 아래첨자 알파 나누기 2 분수 시작, 루트 n 분의 시그마, 분수 끝"),
    (r"\hat{p} = \frac{x}{n}", "p 햇 이퀄 n 분의 x"),
    (r"E(X) = \sum_{i} x_{i} p_{i}", "E 괄호 열고 X 괄호 닫고 이퀄 i 에 대한 합, x 아래첨자 i p 아래첨자 i"),
    (r"\operatorname{Var}(X) = \sigma^{2}", "분산 괄호 열고 X 괄호 닫고 이퀄 시그마 제곱"),
    ("Var(X) = E(X^{2}) - E(X)^{2}",
     "분산 괄호 열고 X 괄호 닫고 이퀄 E 괄호 열고 X 제곱 괄호 닫고 마이너스 E 괄호 열고 X 괄호 닫고 제곱"),
    (r"\rho = \frac{\operatorname{Cov}(X,Y)}{\sigma_{X} \sigma_{Y}}",
     "로 이퀄 분수 시작, 시그마 아래첨자 X 시그마 아래첨자 Y 분의 공분산 괄호 열고 X 쉼표 Y 괄호 닫고, 분수 끝"),
    (r"\Pr(A) = 0.5", "확률 괄호 열고 A 괄호 닫고 이퀄 0.5"),
    (r"\chi^{2}", "카이 제곱"),
    (r"\nu + \zeta", "뉴 플러스 제타"),
    # 기타
    (r"\frac{1}{1 + e^{-x}}", "분수 시작, 1 플러스 e 의 마이너스 x 제곱 분의 1, 분수 끝"),
    (r"e^{i\pi} + 1 = 0", "e 의 i 파이 제곱 플러스 1 이퀄 0"),
    (r"\ell + \hbar", "엘 플러스 에이치 바"),
    (r"a_{1}, \ldots, a_{n}", "a 아래첨자 1 쉼표 점점점 쉼표 a 아래첨자 n"),
    # 지수 안에 또 지수가 있으면 어디까지가 지수인지 알려 준다 ("x 제곱 제곱" 처럼 겹치지 않게)
    (r"e^{-x^{2}}", "e 의 지수 시작, 마이너스 x 제곱, 지수 끝"),
    (r"\int_{0}^{\infty} e^{-x^{2}} dx", "0 부터 무한대 까지 적분, e 의 지수 시작, 마이너스 x 제곱, 지수 끝 d x"),
    ("∂²f/∂x²", "f 의 x 에 대한 2계 편미분"),
    (r"\begin{pmatrix} \end{pmatrix}", "빈 행렬"),
    # 코드 리뷰에서 나온 경우: 괄호를 넘는 | 는 짝짓지 않는다 (틀린 뜻보다 중립 '세로선')
    ("P(A|B) = P(B|A)P(A)/P(B)",
     "P 괄호 열고 A 세로선 B 괄호 닫고 이퀄 P 괄호 열고 B 세로선 A 괄호 닫고 P 괄호 열고 A 괄호 닫고 나누기 "
     "P 괄호 열고 B 괄호 닫고"),
    (r"\{x | x > 0\} \cup \{y | y < 0\}",
     "중괄호 열고 x 세로선 x 큼 0 중괄호 닫고 합집합 중괄호 열고 y 세로선 y 작음 0 중괄호 닫고"),
    ("||a| - |b|| ≤ |a - b|",
     "세로선 세로선 a 세로선 마이너스 세로선 b 세로선 세로선 작거나 같음 세로선 a 마이너스 b 세로선"),
    ("|A||B| = |AB|", "절댓값 A 절댓값 B 이퀄 절댓값 시작, A B, 절댓값 끝"),
    ("||v|| = 1", "노름 v 이퀄 1"),
    (r"\lfloor \lfloor x \rfloor / 2 \rfloor", "바닥 함수 시작, 바닥 함수 x 나누기 2, 바닥 함수 끝"),
    (r"x \not{=} y", "x 같지 않음 y"),
    ("∂²f/∂x∂y", "f 의 x, y 에 대한 2계 편미분"),
    ("sec(x) + arg(z)", "시컨트 괄호 열고 x 괄호 닫고 플러스 편각 괄호 열고 z 괄호 닫고"),
    ("ŷ = b_{0} + b_{1} x", "y 햇 이퀄 b 아래첨자 0 플러스 b 아래첨자 1 x"),
    ("Hölder", "H ö l d e r"),
    ("a | b, c | d", "a 세로선 b 쉼표 c 세로선 d"),
    (r"\sum^{n} a", "n 까지의 합, a"),
    # 괄호 앞이 아니어도 모음이 든 다섯 글자 이상 영어 낱말은 낱말로 읽는다 (한 글자씩 끊지 않게)
    ("(survivorship) = n_{x}/n_{0}", "괄호 열고 survivorship 괄호 닫고 이퀄 n 아래첨자 x 나누기 n 아래첨자 0"),
    (r"\int f \, dxdy", "적분 f d x d y"),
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


def test_reading_cases_reach_plan_target():
    """계획서 목표: 수식 한국어 읽기 단위 테스트 100건 이상."""
    assert len(READING_CASES) >= 100


@pytest.mark.parametrize("src", [c[0] for c in READING_CASES])
def test_reading_cases_have_no_unknown(src):
    """읽기 시험에 넣은 수식은 모두 규칙으로 읽혀야 한다. ('확인 필요'가 남지 않음)"""
    d = describe(src)
    assert d["ok"] and d["unknown"] == []


@pytest.mark.parametrize("cmd", [
    r"\mid", r"\iint", r"\sim", r"\perp", r"\parallel", r"\ll", r"\neg", r"\land", r"\lor",
    r"\lfloor x \rfloor", r"\overrightarrow{v}", r"\arg", r"\sinh", r"\sec", r"\arcsin",
    r"\iiint", r"\oint", r"\gg", r"\lnot", r"\wedge", r"\vee", r"\lceil x \rceil", r"\cosh", r"\tanh",
    r"\csc", r"\cot", r"\arccos", r"\arctan", r"\sup", r"\inf", r"\limsup", r"\liminf",
    r"\supset", r"\supseteq", r"\setminus", r"\varnothing", r"\complement", r"\subsetneq", r"\ni",
    r"\therefore", r"\because", r"\Leftrightarrow", r"\leftrightarrow", r"\implies", r"\mapsto",
    r"\leftarrow", r"\gets", r"\Leftarrow", r"\longrightarrow", r"\oplus", r"\otimes", r"\nexists",
    r"\bmod", r"\pmod{n}", r"\gcd", r"\dim", r"\ker", r"\deg", r"\Pr", r"\ell", r"\hbar", r"\Re", r"\Im",
    r"\vdots", r"\ddots", r"\langle", r"\rangle", r"\lVert", r"\rVert", r"\top", r"\bot", r"\ast",
    r"\star", r"\bullet", r"\degree", r"\triangle", r"\leqslant", r"\geqslant", r"\lt", r"\gt",
    r"\zeta", r"\nu", r"\iota", r"\upsilon", r"\Xi", r"\Psi", r"\vartheta", r"\varrho",
    r"\underline{x}", r"\widetilde{x}", r"\ddot{x}", r"\cfrac{1}{2}", r"\operatorname*{argmax}",
    r"\not\in", r"\hline", r"\uparrow", r"\downarrow", r"\cong", r"\simeq",
])
def test_new_commands_are_known(cmd):
    """대학 1~2학년 강의(미적분, 선형대수, 통계, 이산수학)에 흔한 명령이 '확인 필요'로 남지 않는지."""
    d = describe(cmd)
    assert d["ok"] and d["unknown"] == [], d


def test_not_with_braces_does_not_crash():
    for src in [r"\not{\in}", r"\not\begin{pmatrix} a \end{pmatrix}", r"\not^{2}"]:
        d = describe(src)
        assert d["ok"], d


def test_unknown_environment_is_reported():
    d = describe(r"\begin{foo} a & b \end{foo}")
    assert d["unknown"] == [r"\begin{foo}"]
    ET.fromstring(d["mathml"])


def test_matrix_mathml_uses_mtable():
    ml = describe(r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}")["mathml"]
    assert ml.count("<mtr>") == 2 and ml.count("<mtd>") == 4
    assert "<mtable>" in ml and "<mo>(</mo>" in ml and "<mo>)</mo>" in ml
    ml = describe(r"\begin{cases} x & x \geq 0 \\ -x & x < 0 \end{cases}")["mathml"]
    assert "<mtable" in ml and ml.count("<mtr>") == 2 and "<mo>{</mo>" in ml


def test_abs_mathml_keeps_bars():
    ml = describe(r"\left| x-a \right|")["mathml"]
    assert ml.count("<mo>|</mo>") == 2
    ET.fromstring(ml)


def test_unicode_math_letters_are_plain():
    """수학용 기울임 글자(𝑁, 𝑡, 𝜆)는 보통 글자로 바꾼다. 위첨자 ² 같은 것은 그대로 첨자로 남는다."""
    assert normalize("𝑁𝑡= 𝜆𝑁𝑡−1") == r"Nt= \lambda Nt-1"
    assert normalize("𝑥²") == "x^{2}"
    assert normalize("x̄") == r"\bar{x}"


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
    # pdf_extract.py 가 아래첨자를 _{ } 로 내보낸 줄 (등호가 없어도 수식)
    ("log_{2} n", ["log_{2} n"]),
    ("lim_{x→0} (sin x) / x = 1", ["lim_{x→0} (sin x) / x = 1"]),
    ("∫_{0}^{1} x^{2} dx = 1/3", ["∫_{0}^{1} x^{2} dx = 1/3"]),
    ("|x| = 3", ["|x| = 3"]),
    ("-𝑁1 = 10 + 0.5 10 −0.1 10 = 14", ["-𝑁1 = 10 + 0.5 10 −0.1 10 = 14"]),
    ("x → 0^{+}", ["x → 0^{+}"]),
    # 코드 리뷰에서 나온 경우: 반열린구간, 이어지는 줄, 가운뎃점 글머리, 함수 이름 여럿
    ("x ∈ [0, 1)", ["x ∈ [0, 1)"]),
    ("t ∈ (0, T]", ["t ∈ (0, T]"]),
    ("+ 2xy + y² = 0", ["+ 2xy + y² = 0"]),
    ("· E = mc²", ["· E = mc²"]),
    ("arcsin x + arccos x = π/2", ["arcsin x + arccos x = π/2"]),
    ("cosh² x − sinh² x = 1", ["cosh² x − sinh² x = 1"]),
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
    # 실제 강의 PDF에서 수식으로 잘못 잡혔던 조각 (단위, 깨진 첨자, 앞뒤가 잘린 조각)
    "/m².",
    ": 1 m²",
    "1 m²",
    "+ ^{=}",
    "2 ^{=}",
    "+ ^{∝}",
    "′ x",
    "(Δ𝑡",
    "Δ𝑡^{= (𝑏−𝑑)𝑁𝑡}",
    "d𝑡^{= 𝑟𝑁}",
])
def test_not_formulas(line):
    assert find_formulas(line) == []


def test_pipeline_finds_formulas(tmp_path, monkeypatch):
    """수식이 든 PDF를 만들어 전체 흐름(PDF → 결과)을 확인한다."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    pdf = tmp_path / "math.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Pythagoras", fontsize=16)
    page.insert_text((72, 120), "x^2 + y^2 = z^2", fontsize=14)
    page.insert_text((72, 160), r"Fraction $\frac{a}{b}$ here", fontsize=14)
    doc.save(pdf)

    from app.services.pipeline import run
    r = run(str(pdf), "test")
    assert r["n_formulas"] == 2
    readings = [m["reading"] for m in r["pages"][0]["formulas"]]
    assert readings == ["x 제곱 플러스 y 제곱 이퀄 z 제곱", "b 분의 a"]


def test_sample_pdf_has_no_false_formulas(monkeypatch):
    """예시 PDF(표·그래프만 있음)에서 수식을 잘못 찾지 않는지."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from tests.test_basic import SAMPLE
    from app.services.pipeline import run
    assert run(str(SAMPLE), "t")["n_formulas"] == 0


RULE_DOC = pathlib.Path(__file__).resolve().parents[2] / "docs" / "수식_읽기_규칙.md"


def _doc_rows():
    """docs/수식_읽기_규칙.md 의 '읽기 확인' 표시 사이 표에서 (원문, 읽기)를 뽑는다."""
    text = RULE_DOC.read_text(encoding="utf-8")
    start, end = text.index("<!-- 읽기 확인 시작"), text.index("<!-- 읽기 확인 끝")
    rows = []
    for line in text[start:end].splitlines():
        if not line.startswith("| `"):
            continue
        cells = [c.strip().replace("\x00", "|") for c in line.replace("\\|", "\x00").strip("|").split("|")]
        src = cells[0].strip("`")
        reading = cells[2] if len(cells) == 4 else cells[1]   # 기호 표: 명령 | 기호 | 읽기 | 들어온 때
        rows.append((src, reading))
    return rows


def test_rule_doc_matches_code():
    """규칙 문서의 표가 코드가 실제로 읽는 것과 같은지. 한쪽만 고치면 여기서 알려 준다."""
    rows = _doc_rows()
    assert len(rows) >= 200
    wrong = [(src, reading, to_korean(src)) for src, reading in rows if to_korean(src) != reading]
    assert wrong == [], "문서와 코드의 읽기가 다릅니다 (원문, 문서, 코드): " + repr(wrong[:5])


@pytest.mark.parametrize("line", [
    "𝑁0 + 𝐵−𝐷= 𝑁(1)",          # 수식편집기의 수학용 기울임 글자만으로 된 식 (곤충생태학 27쪽)
    "𝑁(𝑡+ 1) = 𝑁(𝑡) + 𝑏𝑁(𝑡)",
])
def test_math_italic_letters_are_formulas(line):
    """수학용 기울임 글자(𝑁, 𝐵, 𝑡)도 보통 글자처럼 보고 수식인지 판단한다."""
    assert find_formulas(line) == [line]


@pytest.mark.parametrize("line,expected", [
    # 낱말을 잇는 '-'·'/' (양쪽 다 글자 두 개 이상이 붙은 낱말): 수식 기호가 아니다
    ("Wi-Fi", False), ("TCP/IP", False), ("Wi-Fi 6", False), ("IoT", False),
    # 수식 기호
    ("A + B", True), ("a/b", True), ("N-1", True), ("x-1", True), ("B/N0", True),
    ("dN/dt", True),            # 미분은 글자 두 개씩이어도 수식
    ("Wi-Fi + 5G", True),       # 낱말 말고 다른 기호가 있으면 수식
], ids=["WiFi", "TCPIP", "WiFi6", "IoT", "A+B", "a/b", "N-1", "x-1", "B/N0", "dN/dt", "WiFi+5G"])
def test_word_joining_hyphen_or_slash_is_not_a_math_sign(line, expected):
    """'Wi-Fi', 'TCP/IP' 처럼 낱말 속의 '-'·'/'는 수식 기호로 세지 않는다. (체크 표시 목록 '√ Wi-Fi'가 수식으로 남던 것)"""
    assert has_math_signs(line) is expected


@pytest.mark.parametrize("line", [
    ") = B/N(0)",          # 앞 글('출생률(b')이 다른 줄로 떨어져 나간 조각 (곤충생태학 27쪽)
    ", N(t)= N(0)",         # 쉼표로 시작: 앞이 잘림 (곤충생태학 35쪽)
    "1. r= 0 (b= d",        # 괄호 짝이 안 맞음: 뒤가 잘림 (곤충생태학 35쪽)
    "t) = N(0)e^{rt}",      # 'N(' 과 't) = …' 로 갈라진 조각: 번호표 'a)' 처럼 보여도 뒤에 빈칸이 없다
])
def test_cut_lines_with_relation_are_fragments(line):
    """관계 기호가 있어도 ')' ',' 로 시작하거나 괄호 짝이 안 맞으면 잘린 조각이다. 수식으로 읽지 않고 '확인 필요'로 알린다."""
    assert find_formulas(line) == []
    assert formula_fragment(line)


@pytest.mark.parametrize("line", [
    "1) y = 2x + 1",
    "a) x + y = 3",
    "가) x = 3",
    "2) f(x) = x^{2}",
    "Step 1) x = 2",
])
def test_numbered_formulas_are_formulas(line):
    """번호 '1)', 'a)', '가)' 가 붙은 식은 닫는 괄호 하나 때문에 잘린 조각으로 보지 않는다."""
    assert find_formulas(line) == [line]


# ---------------------------------------------------------------- 문장 속에 끼운 수식 (2026-11-19)
# 수식편집기의 수학용 글자(𝑋, 𝔼)가 든 줄은, 영어·한글 문장 사이에 끼운 수식만 떼어 낸다.
# (AI를위한수학 PDF: 'If |𝐶| > 4𝑛^{3/4} then FAIL' 의 |C| 가 수식으로 잡히지 않아 뜻 고르기를 하지 못했다)

@pytest.mark.parametrize("line, expected", [
    ("6. If |𝐶|> 4𝑛^{3/4} then FAIL", ["|𝐶|> 4𝑛^{3/4}"]),
    ("– Normal distribution 𝑋∼𝑁(𝜇, 𝜎^{2})", ["𝑋∼𝑁(𝜇, 𝜎^{2})"]),
    ("Remark: r.v.s 𝑋_{𝑘} are independent & 𝑋_{𝑘}∼𝐺𝑒𝑜(𝑝)", ["𝑋_{𝑘}∼𝐺𝑒𝑜(𝑝)"]),   # 약어·& 는 빼고, 짧은 𝑋_{𝑘} 는 내지 않는다
    ("따라서 𝑁(𝑡)= 𝑁(0)𝑒^{𝑟𝑡} 이다", ["𝑁(𝑡)= 𝑁(0)𝑒^{𝑟𝑡}"]),
    ("Let 𝑋 be a random variable and 𝑘−1 cards", []),     # 글자 하나, 짧은 식은 문장으로 충분하다
    ("Goal: bound the probability of 2𝔼[𝑋", []),           # 괄호 짝이 안 맞는 조각은 내지 않는다
    ("If x > 3 then stop here", []),                       # 수학용 글자가 없는 보통 문장은 전과 같다
])
def test_formulas_inside_sentences(line, expected):
    assert find_formulas(line) == expected


def test_formula_from_sentence_keeps_meaning_choices():
    """문장에서 떼어 낸 |𝐶| 도 '뜻이 갈리는 자리'(절댓값·원소 개수·행렬식)로 후보를 낸다."""
    d = describe("|𝐶|> 4𝑛^{3/4}")
    assert [c["meaning"] for c in d["choices"][0]["candidates"]] == ["절댓값", "원소 개수", "행렬식"]


@pytest.mark.parametrize("src, reading, spots", [
    (r"X \sim N(0, 1)", "X 따름 N 괄호 열고 0 쉼표 1 괄호 닫고", 0),
    (r"X_k \sim \operatorname{Geo}(p)", "X 아래첨자 k 따름 Geo 괄호 열고 p 괄호 닫고", 0),
    ("𝑋∼𝐵𝑖𝑛(𝑛, 𝑝)", "X 따름 Bin 괄호 열고 n 쉼표 p 괄호 닫고", 0),   # 수식편집기 글자
    (r"X \sim \mathcal{N}(0, 1)", "X 따름 N 괄호 열고 0 쉼표 1 괄호 닫고", 0),
    (r"f(n) \sim g(n)", "f 괄호 열고 n 괄호 닫고 물결 g 괄호 열고 n 괄호 닫고", 1),   # 점근: 맥락으로 고른다
    (r"x \sim N(0, 1)", "x 물결 N 괄호 열고 0 쉼표 1 괄호 닫고", 1),       # 소문자는 확률변수로 단정하지 않는다
    (r"X \sim Y", "X 물결 Y", 1),                                       # 오른쪽이 분포 이름(…)이 아니다
    (r"R \sim N(t)", "R 물결 N 괄호 열고 t 괄호 닫고", 1),               # 한 글자 이름에 모수 하나: N(t)는 개체 수일 수 있다
    (r"F \sim \Gamma(x+1)", "F 물결 대문자 감마 괄호 열고 x 플러스 1 괄호 닫고", 1),   # 감마 함수
    (r"S \sim N(t+1)/N(t)", "S 물결 N 괄호 열고 t 플러스 1 괄호 닫고 나누기 N 괄호 열고 t 괄호 닫고", 1),   # 뒤에 식이 이어짐
    (r"N \sim n(\log n)", "N 물결 n 괄호 열고 로그 n 괄호 닫고", 1),      # 소문자 n 은 분포 이름이 아니다
    (r"X \sim N(0,1), Y \sim U(0,1)", "X 따름 N 괄호 열고 0 쉼표 1 괄호 닫고 쉼표 Y 따름 U 괄호 열고 0 쉼표 1 괄호 닫고", 0),
])
def test_random_variable_follows_distribution_by_rule(src, reading, spots):
    """'확률변수 ∼ 분포 이름(…)'은 규칙으로 '따름'이라 읽고 AI에게 묻지 않는다. 아닌 모양은 지금처럼 맥락으로 고른다."""
    d = describe(src)
    assert d["reading"] == reading and len(d["choices"]) == spots


@pytest.mark.parametrize("line", ["𝔼[𝑋_{𝑘}]=", "• Event ℇ_{1}: ℓ_{𝑑}>", "x + y ="])
def test_formula_ending_with_relation_is_a_fragment(line):
    """관계 기호로 끝나는 줄은 오른쪽이 잘린 식이라 수식으로 읽지 않고 '확인 필요' 조각으로 알린다."""
    assert find_formulas(line) == [] and formula_fragment(line)


@pytest.mark.parametrize("src", [c[0] for c in READING_CASES])
def test_no_backslash_is_read_aloud(src):
    r"""읽기 문장과 MathML 설명(alttext)에 LaTeX 명령('\sin')이 그대로 남지 않는다. 학생에게 '역슬래시 사인'으로 들린다."""
    d = describe(src)
    alt = d["mathml"].split('alttext="', 1)[-1].split('"', 1)[0]
    assert "\\" not in d["reading"] and "\\" not in alt, src


@pytest.mark.parametrize("src, reading", [
    # PDF에 보이는 중괄호로 분자를 묶은 식: 중괄호를 지우면 f(x)만 h로 나누는 다른 식이 된다
    ("{f(x + h) − f(x)} / h",
     "중괄호 열고 f 괄호 열고 x 플러스 h 괄호 닫고 마이너스 f 괄호 열고 x 괄호 닫고 중괄호 닫고 나누기 h"),
    ("1 / {a + b}", "1 나누기 중괄호 열고 a 플러스 b 중괄호 닫고"),
    # 나누기가 붙지 않은 LaTeX 묶음과 첨자 묶음은 지금처럼 보이지 않는 묶음으로 둔다
    ("{a + b}", "a 플러스 b"),
    ("x^{n} / 2", "x 의 n 제곱 나누기 2"),
])
def test_visible_braces_next_to_division(src, reading):
    d = describe(src)
    assert d["reading"] == reading
    if "중괄호" in reading:
        assert "<mo>{</mo>" in d["mathml"] and "<mo>}</mo>" in d["mathml"]


@pytest.mark.parametrize("src, base", [
    ("(1 + 1/n)^{n}", "<mo>(</mo><mn>1</mn><mo>+</mo><mn>1</mn><mo>/</mo><mi>n</mi><mo>)</mo>"),
    ("[a + b]^{2}", "<mo>[</mo><mi>a</mi><mo>+</mo><mi>b</mi><mo>]</mo>"),
])
def test_script_on_closing_paren_covers_whole_group(src, base):
    """(…)^n 의 MathML에서 위첨자의 밑은 닫는 괄호 하나가 아니라 괄호로 묶인 전체다."""
    mathml = describe(src)["mathml"]
    assert f"<msup><mrow>{base}</mrow>" in mathml
    ET.fromstring(mathml)   # 잘 짜인 XML인지


@pytest.mark.parametrize("src, expected", [
    ("O(n^{2})", "빅오 괄호 열고 n 제곱 괄호 닫고"),                    # 빅오: 영문자 '오'(숫자 0과 헷갈림)가 아니다
    ("O(1) < O(2^{n})", "빅오 괄호 열고 1 괄호 닫고 작음 빅오 괄호 열고 2 의 n 제곱 괄호 닫고"),
    ("y = O + 1", "y 이퀄 O 플러스 1"),                                 # 괄호가 붙지 않은 O 는 글자 그대로
    ("n x^{n−1}", "n 곱하기 x 의 n 마이너스 1 제곱"),                   # (n x)^{n−1} 로 들리지 않게
    ("2x^{2}", "2 x 제곱"),                                              # 지수가 한 글자면 그대로
    ("AA^{-1} = I", "A A 의 역 이퀄 I"),                                # 글자 없는 지수는 그대로
    ("log_{2} n + 1", "밑이 2 인 로그 n 끝, 플러스 1"),                  # log₂(n + 1) 로 들리지 않게
    ("log_{2} (n + 1)", "밑이 2 인 로그 괄호 열고 n 플러스 1 괄호 닫고"),  # 괄호가 있으면 그대로
    (r"\sin x", "사인 x"),
    ("O(0, 0)", "O 괄호 열고 0 쉼표 0 괄호 닫고"),        # 원점 좌표는 빅오가 아니다 (리뷰)
    ("O(0)", "O 괄호 열고 0 괄호 닫고"),
])
def test_ambiguous_when_heard_nvda_2026_11_26(src, expected):
    """NVDA 테스트(2026-11-26) 문제 5: 소리로만 들으면 다른 식으로 들리던 읽기."""
    assert to_korean(src) == expected
