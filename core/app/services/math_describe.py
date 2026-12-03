r"""수식을 '한국어 읽기 문장'과 'MathML'로 바꾼다. AI 없이 규칙만으로 동작.

흐름
  원문 (LaTeX 예: \frac{a}{b},  또는 PDF 글자 예: x² + y² = z²)
    → normalize()   유니코드 기호를 LaTeX 모양으로 맞춘다 (² → ^{2}, π → \pi)
    → _Parser       LaTeX를 나무 구조(노드)로 쪼갠다
    → _read()       한국어 읽기 문장   예) \frac{a}{b} → "b 분의 a",  x^{2} → "x 제곱"
    → _ml()         MathML (NVDA+MathCAT 등에서 구조 탐색용)

읽는 법을 바꾸고 싶으면 아래 SYMBOLS 사전만 고치면 된다.
규칙에 없는 명령(예: \foo)은 'unknown'에 담아 화면에 "확인 필요"로 표시한다.

뜻이 갈리는 자리(|A|, \circ, \equiv, \sim, 벡터 사이의 \cdot, A^{-1}, (…)^{T})는 기본 읽기와 함께 '후보'를 낸다.
  후보 문장도 아래 CHOICES 사전에서만 나온다. 이 파일은 AI를 부르지 않는다.
  후보 중 무엇을 고를지는 math_context.py 가 쪽 글을 보고 정해서 describe(src, picks) 로 알려 준다.
  고르지 않으면(picks 없음) 지금까지와 똑같은 기본 읽기가 결과다.

뜻을 단정할 수 없는 기호는 틀린 뜻으로 읽지 않고 중립으로 읽는다.
  예) 짝 없는 | 는 '세로선'(조건부 확률·집합 조건·나누어떨어짐 중 무엇인지 모름), ~ 는 '물결'
      A^{T} 처럼 글자에 붙은 T 는 '전치', (1+r)^{T} 처럼 괄호에 붙어 뜻이 갈리면 '위첨자 T'
      A^{-1} 은 '역'(역행렬·역수 모두 맞는 말), 소문자 x^{-1} 은 그대로 '마이너스 1 제곱'
      | 는 같은 괄호 높이에서 짝이 맞고, 여는 | 앞이 글자가 아닐 때만 절댓값 (P(A|B), a|b 는 '세로선')
"""
import html
import re
import unicodedata

# ---------------------------------------------------------------------------
# 1. 규칙 사전   이름: (한국어 읽기, 화면에 보일 글자, MathML 태그)
#    MathML 태그: "mi" = 문자·함수 이름, "mo" = 연산자·기호
# ---------------------------------------------------------------------------
SYMBOLS = {
    # 그리스 문자
    "alpha": ("알파", "α", "mi"), "beta": ("베타", "β", "mi"), "gamma": ("감마", "γ", "mi"),
    "delta": ("델타", "δ", "mi"), "epsilon": ("엡실론", "ε", "mi"), "varepsilon": ("엡실론", "ε", "mi"),
    "theta": ("세타", "θ", "mi"), "lambda": ("람다", "λ", "mi"), "mu": ("뮤", "μ", "mi"),
    "pi": ("파이", "π", "mi"), "rho": ("로", "ρ", "mi"), "sigma": ("시그마", "σ", "mi"),
    "tau": ("타우", "τ", "mi"), "phi": ("피", "φ", "mi"), "varphi": ("피", "φ", "mi"),
    "omega": ("오메가", "ω", "mi"), "eta": ("에타", "η", "mi"), "xi": ("크사이", "ξ", "mi"),
    "chi": ("카이", "χ", "mi"), "psi": ("프사이", "ψ", "mi"), "kappa": ("카파", "κ", "mi"),
    "Gamma": ("대문자 감마", "Γ", "mi"), "Delta": ("대문자 델타", "Δ", "mi"),
    "Theta": ("대문자 세타", "Θ", "mi"), "Lambda": ("대문자 람다", "Λ", "mi"),
    "Sigma": ("대문자 시그마", "Σ", "mi"), "Phi": ("대문자 피", "Φ", "mi"),
    "Omega": ("대문자 오메가", "Ω", "mi"), "Pi": ("대문자 파이", "Π", "mi"),
    "zeta": ("제타", "ζ", "mi"), "nu": ("뉴", "ν", "mi"), "iota": ("이오타", "ι", "mi"),
    "upsilon": ("입실론", "υ", "mi"), "vartheta": ("세타", "ϑ", "mi"), "varrho": ("로", "ϱ", "mi"),
    "Xi": ("대문자 크사이", "Ξ", "mi"), "Psi": ("대문자 프사이", "Ψ", "mi"),
    "Upsilon": ("대문자 입실론", "Υ", "mi"),
    # 함수 이름
    "sin": ("사인", "sin", "mi"), "cos": ("코사인", "cos", "mi"), "tan": ("탄젠트", "tan", "mi"),
    "log": ("로그", "log", "mi"), "ln": ("자연로그", "ln", "mi"), "exp": ("익스포넨셜", "exp", "mi"),
    "max": ("맥스", "max", "mi"), "min": ("민", "min", "mi"), "det": ("행렬식", "det", "mi"),
    "sinh": ("하이퍼볼릭 사인", "sinh", "mi"), "cosh": ("하이퍼볼릭 코사인", "cosh", "mi"),
    "tanh": ("하이퍼볼릭 탄젠트", "tanh", "mi"), "sec": ("시컨트", "sec", "mi"),
    "csc": ("코시컨트", "csc", "mi"), "cot": ("코탄젠트", "cot", "mi"),
    "arcsin": ("아크사인", "arcsin", "mi"), "arccos": ("아크코사인", "arccos", "mi"),
    "arctan": ("아크탄젠트", "arctan", "mi"), "arg": ("편각", "arg", "mi"),
    "gcd": ("최대공약수", "gcd", "mi"), "dim": ("차원", "dim", "mi"), "ker": ("커널", "ker", "mi"),
    "deg": ("차수", "deg", "mi"), "Pr": ("확률", "Pr", "mi"),
    "Re": ("실수부", "ℜ", "mi"), "Im": ("허수부", "ℑ", "mi"),
    # 큰 연산자 (위·아래 첨자를 따로 읽음)
    "sum": ("합", "∑", "mo"), "prod": ("곱", "∏", "mo"), "int": ("적분", "∫", "mo"),
    "lim": ("극한", "lim", "mo"),
    "iint": ("이중적분", "∬", "mo"), "iiint": ("삼중적분", "∭", "mo"), "oint": ("폐곡선 적분", "∮", "mo"),
    "sup": ("상한", "sup", "mo"), "inf": ("하한", "inf", "mo"),
    "limsup": ("상극한", "lim sup", "mo"), "liminf": ("하극한", "lim inf", "mo"),
    # 연산·관계 기호
    "times": ("곱하기", "×", "mo"), "cdot": ("곱하기", "⋅", "mo"), "div": ("나누기", "÷", "mo"),
    "pm": ("플러스 마이너스", "±", "mo"), "mp": ("마이너스 플러스", "∓", "mo"),
    "leq": ("작거나 같음", "≤", "mo"), "le": ("작거나 같음", "≤", "mo"),
    "geq": ("크거나 같음", "≥", "mo"), "ge": ("크거나 같음", "≥", "mo"),
    "neq": ("같지 않음", "≠", "mo"), "ne": ("같지 않음", "≠", "mo"),
    "approx": ("근사", "≈", "mo"), "equiv": ("합동", "≡", "mo"), "propto": ("비례", "∝", "mo"),
    "to": ("화살표", "→", "mo"), "rightarrow": ("화살표", "→", "mo"),
    "Rightarrow": ("이면", "⇒", "mo"), "iff": ("필요충분조건", "⇔", "mo"),
    "in": ("원소", "∈", "mo"), "notin": ("원소 아님", "∉", "mo"),
    "subset": ("부분집합", "⊂", "mo"), "subseteq": ("부분집합 또는 같음", "⊆", "mo"),
    "cup": ("합집합", "∪", "mo"), "cap": ("교집합", "∩", "mo"), "emptyset": ("공집합", "∅", "mi"),
    "forall": ("모든", "∀", "mo"), "exists": ("존재", "∃", "mo"),
    "infty": ("무한대", "∞", "mi"), "partial": ("편미분", "∂", "mo"), "nabla": ("나블라", "∇", "mo"),
    "cdots": ("점점점", "⋯", "mo"), "ldots": ("점점점", "…", "mo"), "dots": ("점점점", "…", "mo"),
    "angle": ("각", "∠", "mo"), "circ": ("도", "∘", "mo"), "prime": ("프라임", "′", "mo"),
    "{": ("중괄호 열고", "{", "mo"), "}": ("중괄호 닫고", "}", "mo"),
    # 관계·기하
    "mid": ("세로선", "∣", "mo"), "sim": ("물결", "∼", "mo"), "simeq": ("근사적으로 같음", "≃", "mo"),
    "cong": ("합동", "≅", "mo"), "perp": ("수직", "⊥", "mo"), "parallel": ("평행", "∥", "mo"),
    "ll": ("매우 작음", "≪", "mo"), "gg": ("매우 큼", "≫", "mo"),
    "leqslant": ("작거나 같음", "≤", "mo"), "geqslant": ("크거나 같음", "≥", "mo"),
    "lt": ("작음", "<", "mo"), "gt": ("큼", ">", "mo"),
    "triangle": ("삼각형", "△", "mi"), "degree": ("도", "°", "mo"),
    # 논리·집합 (이산수학)
    "neg": ("부정", "¬", "mo"), "lnot": ("부정", "¬", "mo"),
    "land": ("그리고", "∧", "mo"), "wedge": ("그리고", "∧", "mo"),
    "lor": ("또는", "∨", "mo"), "vee": ("또는", "∨", "mo"),
    "supset": ("포함", "⊃", "mo"), "supseteq": ("포함하거나 같음", "⊇", "mo"),
    "subsetneq": ("진부분집합", "⊊", "mo"), "nsubseteq": ("부분집합 아님", "⊈", "mo"),
    "nsubset": ("부분집합 아님", "⊄", "mo"), "setminus": ("차집합", "∖", "mo"),
    "complement": ("여집합", "∁", "mi"), "varnothing": ("공집합", "∅", "mi"),
    "ni": ("원소로 가짐", "∋", "mo"), "nexists": ("존재하지 않음", "∄", "mo"),
    "therefore": ("그러므로", "∴", "mo"), "because": ("왜냐하면", "∵", "mo"),
    "Leftrightarrow": ("필요충분조건", "⇔", "mo"), "implies": ("이면", "⟹", "mo"),
    "leftrightarrow": ("양쪽 화살표", "↔", "mo"), "mapsto": ("대응", "↦", "mo"),
    "leftarrow": ("왼쪽 화살표", "←", "mo"), "gets": ("왼쪽 화살표", "←", "mo"),
    "Leftarrow": ("왼쪽 이중 화살표", "⇐", "mo"), "longrightarrow": ("화살표", "⟶", "mo"),
    "uparrow": ("위 화살표", "↑", "mo"), "downarrow": ("아래 화살표", "↓", "mo"),
    "oplus": ("원 플러스", "⊕", "mo"), "otimes": ("원 곱하기", "⊗", "mo"),
    "bmod": ("모드", "mod", "mo"), "top": ("탑", "⊤", "mi"), "intercal": ("탑", "⊺", "mi"),
    "bot": ("바텀", "⊥", "mi"),
    # 묶는 기호 (짝이 맞으면 절댓값·노름·바닥·천장으로 묶어 읽는다)
    "lfloor": ("바닥 열고", "⌊", "mo"), "rfloor": ("바닥 닫고", "⌋", "mo"),
    "lceil": ("천장 열고", "⌈", "mo"), "rceil": ("천장 닫고", "⌉", "mo"),
    "langle": ("꺾쇠 열고", "⟨", "mo"), "rangle": ("꺾쇠 닫고", "⟩", "mo"),
    "Vert": ("이중 세로선", "‖", "mo"), "lVert": ("이중 세로선", "‖", "mo"),
    "rVert": ("이중 세로선", "‖", "mo"),
    # 그 밖의 문자·점
    "ell": ("엘", "ℓ", "mi"), "hbar": ("에이치 바", "ℏ", "mi"),
    "vdots": ("세로 점점점", "⋮", "mo"), "ddots": ("대각선 점점점", "⋱", "mo"),
    "ast": ("별표", "∗", "mo"), "star": ("별", "⋆", "mo"), "bullet": ("점", "•", "mo"),
    # 한 글자 기호
    "+": ("플러스", "+", "mo"), "-": ("마이너스", "−", "mo"), "=": ("이퀄", "=", "mo"),
    "<": ("작음", "<", "mo"), ">": ("큼", ">", "mo"), "/": ("나누기", "/", "mo"),
    "(": ("괄호 열고", "(", "mo"), ")": ("괄호 닫고", ")", "mo"),
    "[": ("대괄호 열고", "[", "mo"), "]": ("대괄호 닫고", "]", "mo"),
    "|": ("세로선", "|", "mo"), ",": ("쉼표", ",", "mo"), "!": ("팩토리얼", "!", "mo"),
    "'": ("프라임", "′", "mo"), "%": ("퍼센트", "%", "mo"),
}
BIG_OPS = {"sum", "prod", "int", "lim", "iint", "iiint", "oint", "sup", "inf", "limsup", "liminf",
           "max", "min"}
INT_OPS = {"int", "iint", "iiint", "oint"}     # "a 부터 b 까지 적분", "D 에서 이중적분"
LIMIT_OPS = {"lim", "limsup", "liminf"}         # "x 화살표 0 일 때의 극한"
UNDER_OPS = BIG_OPS - INT_OPS                   # MathML에서 첨자를 아래·위에 두는 것
SPACING = {",", ";", ":", "!", " ", "quad", "qquad", "displaystyle", "textstyle", "limits",
           "hline", "nonumber", "notag", "\\"}
FRAC_CMDS = {"frac", "dfrac", "tfrac", "cfrac"}
TEXT_CMDS = {"text", "textrm", "mathrm", "mbox"}
# \operatorname{...} 과 PDF의 roots(c) 같은 낱말. 아래에 없는 낱말은 원문 그대로 읽는다 (한 글자씩 끊지 않음)
OPERATOR_WORDS = {
    "Var": "분산", "var": "분산", "Cov": "공분산", "cov": "공분산", "Corr": "상관계수",
    "rank": "랭크", "tr": "대각합", "Tr": "대각합", "sgn": "부호", "sign": "부호",
    "argmax": "아그맥스", "argmin": "아그민", "diag": "대각", "span": "생성", "proj": "정사영",
}
ARG_OPS = {"argmax", "argmin"}                  # 첨자를 큰 연산자처럼 읽는 낱말
# 짝으로 묶어 읽는 기호: 여는 것 → (닫는 것, 종류)
PAIRS = {"lfloor": ("rfloor", "floor"), "lceil": ("rceil", "ceil")}
SAME_BARS = {"|": "abs", "Vert": "norm", "lVert": "norm", "rVert": "norm"}
DELIM_READ = {"abs": "절댓값", "norm": "노름", "floor": "바닥 함수", "ceil": "천장 함수"}
DELIM_ML = {"abs": ("|", "|"), "norm": ("‖", "‖"), "floor": ("⌊", "⌋"), "ceil": ("⌈", "⌉")}
# 행렬·경우 나누기·여러 줄 수식 환경
MATRIX_ENVS = {"matrix": ("행렬", "", ""), "pmatrix": ("행렬", "(", ")"), "bmatrix": ("행렬", "[", "]"),
               "Bmatrix": ("행렬", "{", "}"), "vmatrix": ("행렬식", "|", "|"),
               "Vmatrix": ("행렬", "‖", "‖"), "smallmatrix": ("행렬", "", ""), "array": ("배열", "", "")}
CASES_ENVS = {"cases", "dcases"}
LINES_ENVS = {"aligned", "align", "align*", "gathered", "gather", "gather*", "split", "eqnarray",
              "eqnarray*", "multline", "alignat", "equation", "equation*"}
STYLE_CMDS = {"mathbf", "mathit", "mathcal", "mathbb", "boldsymbol", "mathsf"}
DELIM_CMDS = {"left", "right", "big", "Big", "bigl", "bigr", "Bigl", "Bigr"}
ACCENTS = {  # 이름: (읽기, 위에 붙는 글자)
    "overline": ("바", "¯"), "bar": ("바", "¯"), "hat": ("햇", "^"), "widehat": ("햇", "^"),
    "vec": ("벡터", "→"), "dot": ("닷", "˙"), "tilde": ("틸드", "~"),
    "overrightarrow": ("벡터", "→"), "widetilde": ("틸드", "~"), "ddot": ("더블 닷", "¨"),
    "underline": ("밑줄", "_"),
}
VECTOR_ACCENTS = {"vec", "overrightarrow"}   # "벡터 v" 처럼 앞에 읽는 것
UNDER_ACCENTS = {"underline"}                # MathML에서 아래에 붙는 것
# 뜻이 갈리는 자리의 후보   자리 이름: [(뜻, 읽기 틀), ...]
#   {x} 자리에는 그 자리의 식을 읽은 말이 들어간다. 예) |A| 의 "{x} 의 원소 개수" → "A 의 원소 개수"
#   어떤 모양이 '뜻이 갈리는 자리'인지는 아래 4-2절 _spot_of(), _spot_between() 에 있다.
#   후보를 고치면 docs/수식_읽기_규칙.md 9절의 표도 같이 고친다 (시험이 둘이 같은지 확인한다).
CHOICES = {
    "abs":     [("절댓값", "절댓값 {x}"), ("원소 개수", "{x} 의 원소 개수"), ("행렬식", "{x} 의 행렬식")],
    "circ":    [("함수 합성", "합성")],
    "equiv":   [("합동", "합동"), ("논리 동치", "동치"), ("항등", "항상 같음")],
    # ≅: 기하에서는 합동, 수치해석·물리에서는 '근사적으로 같음' (f(x_{i+1}) ≅ f(x_i) + …, 2차 사용자 시험)
    "cong":    [("합동", "합동"), ("근사적으로 같음", "근사적으로 같음")],
    "sim":     [("분포를 따름", "따름"), ("닮음", "닮음"), ("점근적으로 같음", "점근적으로 같음")],
    "cdot":    [("곱하기", "곱하기"), ("내적", "내적")],
    "inverse": [("역행렬", "{x} 의 역행렬"), ("역함수", "{x} 의 역함수")],
    "paren_T": [("전치", "{x} 의 전치"), ("거듭제곱", "{x} 의 T 제곱")],
}
BETWEEN_CHOICES = {"circ", "equiv", "cong", "sim", "cdot"}   # 두 식 사이에 놓였을 때만 뜻이 갈리는 기호
TRANSPOSE_MARKS = (("var", "T"), ("text", "T"), ("sym", "top"), ("sym", "intercal"))   # 위첨자 T, ⊤, ⊺

# ---------------------------------------------------------------------------
# 2. 유니코드 → LaTeX 맞추기 (PDF에서 뽑은 글자는 x² 처럼 나온다)
# ---------------------------------------------------------------------------
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿⁱ", "0123456789+-ni")
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋ₙᵢ", "0123456789+-ni")
_NO_UNI = {"bullet"}   # • 는 글머리표로 더 많이 쓰이므로 기호로 바꾸지 않는다
_UNI2CMD = {}
for _name, (_r, _ch, _t) in SYMBOLS.items():
    if len(_ch) == 1 and not _ch.isascii() and _name.isalpha() and _name not in _NO_UNI:
        _UNI2CMD.setdefault(_ch, _name)
_UNI2CMD.update({"·": "cdot", "Σ": "sum", "∑": "sum", "Π": "prod", "∏": "prod", "⊺": "top"})
_FUNC_WORD = re.compile(r"(?<![\\A-Za-z])(sinh|cosh|tanh|arcsin|arccos|arctan|sin|cos|tan|cot|csc"
                        r"|log|ln|exp|lim|max|min|det|gcd)(?![A-Za-z])")
# PDF에서 뽑힌 x̄ 처럼 글자 뒤에 붙는 결합 기호 → 악센트 명령
_COMBINING = {"\u0304": "bar", "\u0305": "overline", "\u0302": "hat", "\u0303": "tilde",
              "\u0307": "dot", "\u0308": "ddot", "\u20d7": "vec"}
_COMBINING_RE = re.compile(r"(?<![A-Za-z])(\w)([" + "".join(_COMBINING) + "])(?![A-Za-z])")
# d/dx, dy/dx, ∂f/∂x 처럼 글자로 쓴 미분 → \frac
_DERIV_TEXT = re.compile(r"(?<![A-Za-z\\])([d∂])([²³]?[A-Za-z]?)\s*/\s*((?:\1[A-Za-z][²³]?)+)(?![A-Za-z])")
# roots(c), Var(X) 처럼 괄호 앞의 세 글자 이상 영어 낱말 → \operatorname (한 글자씩 끊어 읽지 않게)
_WORD_CALL = re.compile(r"(?<![\\A-Za-z{])([A-Za-z]{3,})(?=\s*\()")
# (survivorship) 처럼 괄호 앞이 아니어도, 모음이 둘 이상 든 다섯 글자 이상 영어 낱말 → 낱말로 읽기
# (dxdy 처럼 변수를 붙여 쓴 것은 짧거나 모음이 없어서 걸리지 않는다)
_LONG_WORD = re.compile(r"(?<![\\A-Za-z{])([A-Za-z]{5,})(?![A-Za-z])")


def _is_latin(c: str) -> bool:
    return c.isalpha() and c.isascii() or "\u00c0" <= c <= "\u024f"


def _plain_math_letters(s: str) -> str:
    """수학용 기울임·굵은 글자(𝑁, 𝑡, 𝜆, 𝐱 …)를 보통 글자로, ȳ 같은 합친 글자를 글자 + 결합 기호로 바꾼다.
    위첨자 ² 나 한글, 영어 낱말 속 글자(Hölder 의 ö)는 건드리지 않는다."""
    out = []
    for i, c in enumerate(s):
        if "\U0001D400" <= c <= "\U0001D7FF" or c == "ℎ":   # 수학용 글자 → 보통 글자
            out.append(unicodedata.normalize("NFKC", c))
            continue
        d = unicodedata.normalize("NFD", c)                  # ȳ 처럼 한 글자로 합쳐진 것 → y + 윗줄
        alone = not (i > 0 and _is_latin(s[i - 1])) and not (i + 1 < len(s) and _is_latin(s[i + 1]))
        out.append(d if len(d) == 2 and d[1] in _COMBINING and d[0].isascii() and alone else c)
    return "".join(out)


def _sqrt_parens(s: str) -> str:
    r"""'√( … )' → '\sqrt{ … }'. 안에 괄호가 또 있어도 짝을 세어 닫는 괄호를 찾는다.
    ('√(Var(X))'의 덮개는 Var(X) 전체. 예전에는 안에 괄호가 없을 때만 바꿔 '루트 괄호 열고 …'로 읽혔다) 짝이 없으면 그대로 둔다."""
    out, i = "", 0
    while (j := s.find("√(", i)) != -1:
        depth, k = 0, j + 1
        while k < len(s):
            depth += {"(": 1, ")": -1}.get(s[k], 0)
            if depth == 0:
                break
            k += 1
        if k >= len(s):   # 짝 없음: 그대로 둔다
            break
        out += s[i:j] + "\\sqrt{" + _sqrt_parens(s[j + 2:k]) + "}"
        i = k + 1
    return out + s[i:]


def normalize(src: str) -> str:
    """$...$ 표시를 벗기고, 유니코드 수학 기호를 LaTeX 명령으로 바꾼다."""
    s = src.strip()
    for a, b in (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
        if s.startswith(a) and s.endswith(b) and len(s) > len(a) + len(b):
            s = s[len(a):-len(b)].strip()
            break
    s = _plain_math_letters(s)
    s = _COMBINING_RE.sub(lambda m: f"\\{_COMBINING[m.group(2)]}{{{m.group(1)}}}", s)
    s = s.replace("−", "-").replace("–", "-").replace("∕", "/")
    if "||" in s and s.count("|") == 2 * s.count("||") and s.count("||") % 2 == 0:
        s = s.replace("||", "‖")   # ||v|| = 1 → 노름. |A||B| 나 ||a|-|b|| 처럼 섞이면 그대로 둔다
    s = _DERIV_TEXT.sub(lambda m: f"\\frac{{{m.group(1)}{m.group(2)}}}{{{m.group(3)}}}", s)
    s = re.sub(r"\\arg\s*\\(max|min)(?![A-Za-z])", r"\\operatorname*{arg\1}", s)
    s = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿⁱ]+", lambda m: "^{" + m.group().translate(_SUP) + "}", s)
    s = re.sub(r"[₀₁₂₃₄₅₆₇₈₉₊₋ₙᵢ]+", lambda m: "_{" + m.group().translate(_SUB) + "}", s)
    # 괄호 앞 낱말(Var(X))은 근호를 \sqrt{ 로 바꾸기 전에 이름으로 묶는다. ('\sqrt{Var(X)}'의 '{' 뒤에서는 찾지 않으므로)
    # sin·log 처럼 _FUNC_WORD 가 맡는 이름은 건드리지 않는다. (먼저 \operatorname{sin} 으로 묶으면 뒤에서 '\sin'이 그대로 읽혔다)
    s = _WORD_CALL.sub(lambda m: m.group(0) if _FUNC_WORD.fullmatch(m.group(1))
                       else f"\\operatorname{{{m.group(1)}}}", s)
    s = _sqrt_parens(s)
    s = s.replace("√", "\\sqrt ")
    s = "".join(f"\\{_UNI2CMD[c]} " if c in _UNI2CMD else c for c in s)
    s = _FUNC_WORD.sub(r"\\\1 ", s)
    s = _LONG_WORD.sub(lambda m: (f"\\operatorname{{{m.group(1)}}}"
                                  if sum(c in "aeiouAEIOU" for c in m.group(1)) >= 2 else m.group(1)), s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# 3. LaTeX → 나무 구조
#    노드 모양: ("num","3") ("var","x") ("text","속도") ("char",".") ("sym","alpha")
#              ("unknown","foo") ("group",[...]) ("frac",분자,분모) ("sqrt",안,몇제곱근)
#              ("script",밑,아래첨자,위첨자) ("accent","hat",안) ("binom",n,k)
#              ("op","rank") ("delim","abs",안) ("env","pmatrix",[[칸,...],...]) ("pmod",안) ("not",안)
#              ("said",고른 읽기,원래 노드)  ← 맥락으로 고른 자리 (4-2절). 파서는 만들지 않는다
# ---------------------------------------------------------------------------
# 숫자는 10,000 처럼 천 단위 쉼표가 있어도 한 덩어리로 읽는다
_TOKEN = re.compile(r"\\([A-Za-z]+|.)|(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)|([A-Za-z])|([가-힣]+)|(\S)")


def _bar_of(node):
    """node 가 묶는 기호(또는 첨자 붙은 묶는 기호)면 그 기호 이름."""
    base = node[1] if node[0] == "script" else node
    return base[1] if base[0] == "sym" else None


def _wrap(kind, inner_nodes, closer):
    """여는 기호~닫는 기호 사이를 ("delim", 종류, 안) 으로 묶는다. 닫는 기호의 첨자는 묶음에 붙인다."""
    node = ("delim", kind, ("group", inner_nodes))
    if closer[0] == "script":
        return ("script", node, closer[2], closer[3])
    return node


_OPENERS = {"(", "[", "{", "langle"}
_CLOSERS = {")", "]", "}", "rangle"}


def _depths(nodes: list) -> list:
    """각 자리의 괄호 높이 ( [ \\{ ⟨ 안으로 들어갈수록 1씩 커진다."""
    out, d = [], 0
    for n in nodes:
        name = _bar_of(n)
        if name in _CLOSERS:
            d -= 1
        out.append(d)
        if name in _OPENERS:
            d += 1
    return out


def _operand_before(nodes: list, k: int) -> bool:
    """k 자리 앞이 글자(변수·그리스 문자)인지. a|b (나누어떨어짐) 처럼 글자 바로 뒤의 | 는 절댓값이 아니다."""
    if k == 0:
        return False
    prev = nodes[k - 1]
    prev = prev[1] if prev[0] == "script" else prev
    return prev[0] == "var" or (prev[0] == "sym" and SYMBOLS[prev[1]][2] == "mi")


def _pair_delims(nodes: list) -> list:
    """같은 줄 안에서 짝이 맞는 묶는 기호를 묶는다. 뜻을 단정할 수 없으면 묶지 않는다(→ '세로선').

    - ⌊…⌋, ⌈…⌉: 같은 종류가 안에 또 있으면 높이를 세어 짝을 찾는다. 안쪽도 다시 묶는다.
    - |…|, ‖…‖: 같은 기호가 짝수 개이고, 앞에서부터 둘씩 짝지었을 때 모든 짝이
        안이 비어 있지 않고, 같은 괄호 높이에 있고 그 사이에서 괄호 밖으로 나가지 않고,
        여는 기호 바로 앞이 글자가 아닐 때만.
      (P(A|B), {x | x>0}, a|b, ||a|-|b|| 처럼 그렇지 않으면 하나도 묶지 않는다)
    """
    out, i = [], 0
    while i < len(nodes):
        name = _bar_of(nodes[i]) if nodes[i][0] != "script" else None
        if name in PAIRS:
            close, kind = PAIRS[name]
            depth, j = 0, None
            for k in range(i + 1, len(nodes)):
                inner_name = _bar_of(nodes[k])
                if inner_name == name and nodes[k][0] != "script":
                    depth += 1
                elif inner_name == close:
                    if depth == 0:
                        j = k
                        break
                    depth -= 1
            if j is not None:
                out.append(_wrap(kind, _pair_delims(nodes[i + 1:j]), nodes[j]))
                i = j + 1
                continue
        out.append(nodes[i])
        i += 1
    nodes = out
    for kind in ("abs", "norm"):
        marks = [k for k, n in enumerate(nodes) if SAME_BARS.get(_bar_of(n)) == kind]
        if not marks or len(marks) % 2:
            continue
        depth = _depths(nodes)
        pairs = list(zip(marks[0::2], marks[1::2]))
        if any(b - a < 2 or nodes[a][0] == "script" or depth[a] != depth[b]
               or min(depth[a:b + 1]) < depth[a] or _operand_before(nodes, a) for a, b in pairs):
            continue
        out, last = [], 0
        for a, b in pairs:
            out += nodes[last:a]
            out.append(_wrap(kind, nodes[a + 1:b], nodes[b]))
            last = b + 1
        nodes = out + nodes[last:]
    return nodes


class _Parser:
    def __init__(self, latex: str):
        self.src = latex
        self.toks = []
        for m in _TOKEN.finditer(latex):
            cmd, num, var, text, ch = m.groups()
            kind, val = (("cmd", cmd) if cmd is not None else ("num", num) if num else
                         ("var", var) if var else ("text", text) if text else ("char", ch))
            self.toks.append([kind, val, m.start(), m.end()])
        self.pos = 0

    def peek(self):
        return self.toks[self.pos] if self.pos < len(self.toks) else None

    def next(self):
        t = self.peek()
        self.pos += 1
        return t

    def is_char(self, c) -> bool:
        t = self.peek()
        return t is not None and t[0] == "char" and t[1] == c

    def parse(self):
        return ("group", self.parse_list(stop_at_brace=False))

    def is_cmd(self, name) -> bool:
        t = self.peek()
        return t is not None and t[0] == "cmd" and t[1] == name

    def parse_list(self, stop_at_brace: bool):
        nodes = []
        while self.peek() is not None:
            if self.is_char("}"):
                self.next()
                if stop_at_brace:
                    break
                continue  # 짝 없는 } 는 무시
            node = self.parse_scripted()
            if node is not None:
                nodes.append(node)
        return _pair_delims(nodes)

    def parse_cell(self):
        r"""행렬·경우 나누기의 한 칸: & 나 \\ 나 \end 앞까지."""
        nodes = []
        while self.peek() is not None and not (self.is_char("&") or self.is_cmd("\\") or self.is_cmd("end")):
            if self.is_char("}"):
                self.next()
                continue
            node = self.parse_scripted()
            if node is not None:
                nodes.append(node)
        return ("group", _pair_delims(nodes))

    def parse_env(self):
        r"""\begin{이름} … \end{이름} → ("env", 이름, 줄 목록). 줄은 칸 목록."""
        name = self._raw_text_arg()
        if name == "array" and self.is_char("{"):
            self._raw_text_arg()  # 칸 정렬 지정 {cc} 은 읽지 않는다
        rows, row = [], []
        while self.peek() is not None:
            row.append(self.parse_cell())
            if self.is_char("&"):
                self.next()
                continue
            if self.is_cmd("\\"):
                self.next()
                rows.append(row)
                row = []
                continue
            if self.is_cmd("end"):
                self.next()
                self._raw_text_arg()
            break
        rows.append(row)
        rows = [r for r in rows if any(c[1] for c in r)]   # 끝에 붙은 줄바꿈으로 생긴 빈 줄은 뺀다
        return ("env", name, rows)

    def parse_scripted(self):
        base = self.parse_atom()
        if base is None:
            return None
        sub = sup = None
        while self.is_char("^") or self.is_char("_"):
            mark = self.next()[1]
            arg = self.parse_arg()
            if mark == "^":
                sup = arg
            else:
                sub = arg
        return ("script", base, sub, sup) if (sub or sup) else base

    def parse_arg(self):
        """명령 뒤에 오는 인자 하나. {..} 이거나 글자 하나."""
        t = self.peek()
        if t is None:
            return ("group", [])
        if t[0] == "char" and t[1] == "{":
            self.next()
            return ("group", self.parse_list(stop_at_brace=True))
        if t[0] == "num" and len(t[1]) > 1 and "." not in t[1]:
            # \frac12 처럼 숫자가 붙어 있으면 한 자리만 가져간다
            first, t[1] = t[1][0], t[1][1:]
            return ("num", first)
        return self.parse_atom() or ("group", [])

    def _raw_text_arg(self) -> str:
        """\\text{...} 안의 글자를 띄어쓰기 그대로 가져온다."""
        if not self.is_char("{"):
            t = self.next()
            return t[1] if t else ""
        start = self.next()[3]
        depth = 1
        while self.peek() is not None:
            t = self.next()
            if t[0] == "char" and t[1] == "{":
                depth += 1
            elif t[0] == "char" and t[1] == "}":
                depth -= 1
                if depth == 0:
                    return self.src[start:t[2]].strip()
        return self.src[start:].strip()

    def parse_atom(self):
        t = self.next()
        if t is None:
            return None
        kind, val = t[0], t[1]
        if kind == "char":
            if val == "{":
                start = self.pos - 1
                inner = self.parse_list(stop_at_brace=True)
                # 나누기(/) 바로 앞뒤의 { } 는 PDF에 보이는 중괄호다. '{f(x+h) − f(x)} / h' 의 중괄호를
                # LaTeX 묶음처럼 지우면 f(x)만 h로 나누는 다른 식으로 들린다. 그래서 중괄호로 읽고 보여 준다.
                before = self.toks[start - 1] if start > 0 else None
                if self.is_char("/") or (before is not None and before[0] == "char" and before[1] == "/"):
                    return ("group", [("sym", "{"), *inner, ("sym", "}")])
                return ("group", inner)
            if val in "^_":  # 밑 없이 첨자가 나온 경우: 빈 밑을 둔다
                self.pos -= 1
                return ("group", [])
            if val == "}":
                return None
            return ("sym", val) if val in SYMBOLS else ("char", val)
        if kind != "cmd":
            return (kind, val)
        # ---- 명령 ----
        if val in SPACING:
            return None
        if val in FRAC_CMDS:
            return ("frac", self.parse_arg(), self.parse_arg())
        if val == "binom":
            return ("binom", self.parse_arg(), self.parse_arg())
        if val == "sqrt":
            index = None
            if self.is_char("["):
                self.next()
                nodes = []
                while self.peek() is not None and not self.is_char("]"):
                    n = self.parse_scripted()
                    if n is not None:
                        nodes.append(n)
                self.next()
                index = ("group", nodes)
            return ("sqrt", self.parse_arg(), index)
        if val in TEXT_CMDS:
            return ("text", self._raw_text_arg())
        if val == "operatorname":
            if self.is_char("*"):
                self.next()
            return ("op", self._raw_text_arg())
        if val == "begin":
            return self.parse_env()
        if val == "end":   # 짝 없는 end
            self._raw_text_arg()
            return None
        if val == "pmod":
            return ("pmod", self.parse_arg())
        if val == "not":
            inner = self.parse_atom()
            negated = {("sym", "in"): "notin", ("sym", "="): "neq", ("sym", "subset"): "nsubset",
                       ("sym", "subseteq"): "nsubseteq", ("sym", "exists"): "nexists"}
            key = _only(inner)
            if key is not None and key[0] == "sym" and key in negated:
                return ("sym", negated[key])
            return ("not", inner) if inner is not None else None
        if val == "|":
            return ("sym", "Vert")
        if val in STYLE_CMDS:
            return self.parse_arg()
        if val in DELIM_CMDS:
            d = self.parse_atom()
            return None if d == ("char", ".") else d
        if val in ACCENTS:
            return ("accent", val, self.parse_arg())
        if val in SYMBOLS:
            return ("sym", val)
        return ("unknown", val)


# ---------------------------------------------------------------------------
# 4. 나무 구조 → 한국어 읽기
# ---------------------------------------------------------------------------
SELF_CLOSED = {"delim", "env", "pmod"}   # 읽기가 스스로 '…끝'으로 닫히거나 한 덩어리인 것


def _is_simple(node) -> bool:
    if node is None:
        return True
    if node[0] in ("num", "var", "sym", "text", "char"):
        return True
    if node[0] == "group":
        return len(node[1]) == 1 and _is_simple(node[1][0])
    return False


def _only(node):
    """{x} 처럼 하나만 든 묶음이면 안의 것을 꺼낸다."""
    while node is not None and node[0] == "group" and len(node[1]) == 1:
        node = node[1][0]
    return node


def _is_func_head(node) -> bool:
    """sin·log 처럼 바로 뒤의 글자 하나를 인자로 받는 함수 이름인지 (log_2, sin^2 처럼 첨자가 붙은 것도)."""
    if node[0] == "script":
        node = _only(node[1])
    return node is not None and node[0] == "sym" and node[1] in _FUNC_SYMS


def _big_o_arg(nodes: list, at: int) -> bool:
    """nodes[at] 의 '(' 부터 짝이 맞는 ')' 까지가 빅오의 인자로 보이는지. 맨 바깥에 쉼표가 있거나('O(0, 0)')
    숫자만 있으면('O(0)') 원점 O 의 좌표로 보고 빅오로 읽지 않는다. 'O(1)'만은 빅오로 본다. (코드 리뷰 2026-11-26)"""
    depth, inner = 0, []
    for n in nodes[at:]:
        if n == ("sym", "("):
            depth += 1
            if depth == 1:
                continue
        elif n == ("sym", ")"):
            depth -= 1
            if depth == 0:
                break
        if depth == 1 and n == ("sym", ","):
            return False
        inner.append(n)
    if inner and all(m[0] == "num" for m in inner) and inner != [("num", "1")]:
        return False
    return True


def _read_seq(nodes: list, unknown: list) -> str:
    """나란히 놓인 노드를 차례로 읽는다. 듣기만 해서는 다른 식으로 들리는 자리에 말을 더한다 (NVDA 테스트 2026-11-26).
    - 빅오: 'O(' 의 대문자 O 는 '빅오'(원점 좌표 'O(0, 0)'은 빼고). 영문자 '오'로 읽으면 숫자 0 과 헷갈리고, 교과서식 읽기도 아니다
    - 함수 인자의 끝: 'log_2 n + 1' 처럼 함수 이름 + 글자 하나 뒤에 +·− 가 이어지면 '로그 n 끝,' 으로 끊는다
      ('밑이 2 인 로그 n 플러스 1'은 log_2(n + 1)과 같은 소리였다)
    - 계수 뒤 거듭제곱: 'n x^{n−1}' 처럼 글자 뒤에 지수가 긴 거듭제곱이 오면 '곱하기'를 넣는다
      ('n x 의 n 마이너스 1 제곱'은 (n x)^{n−1} 로도 들렸다). 지수가 한 글자인 '2 x 제곱'과
      글자 없는 지수('A A^{-1}'의 '역')는 그대로 둔다"""
    parts = []
    for k, n in enumerate(nodes):
        nxt = nodes[k + 1] if k + 1 < len(nodes) else None
        if n == ("var", "O") and nxt == ("sym", "(") and _big_o_arg(nodes, k + 1):
            parts.append("빅오")
            continue
        p = _read(n, unknown)
        if p:
            parts.append(p)
        if (nxt is not None and nxt[0] == "script" and nxt[2] is None and nxt[3] is not None
                and not _is_simple(nxt[3]) and n[0] in ("var", "num")
                and any(m[0] == "var" for m in (_only(nxt[3])[1] if _only(nxt[3])[0] == "group" else []))
                and _only(nxt[1]) is not None and _only(nxt[1])[0] == "var"):
            parts.append("곱하기")
        if (k >= 1 and _is_func_head(nodes[k - 1]) and n[0] in ("var", "num")
                and nxt in (("sym", "+"), ("sym", "-"))):
            parts.append("끝,")
    return " ".join(parts)


def _read(node, unknown: list) -> str:
    kind = node[0]
    if kind == "group":
        return _read_seq(node[1], unknown)
    if kind in ("num", "var", "text", "char"):
        return node[1]
    if kind == "said":   # 맥락으로 고른 자리: 고른 후보의 읽기를 그대로 쓴다
        return node[1]
    if kind == "sym":
        return SYMBOLS[node[1]][0]
    if kind == "op":
        if node[1] in OPERATOR_WORDS:
            return OPERATOR_WORDS[node[1]]
        if node[1] in SYMBOLS and SYMBOLS[node[1]][2] == "mi":   # sec(x), arg(z) 처럼 괄호 앞 함수 이름
            return SYMBOLS[node[1]][0]
        return node[1]
    if kind == "delim":
        name, inner = DELIM_READ[node[1]], _read(node[2], unknown)
        if _is_simple(node[2]):
            return f"{name} {inner}"
        return f"{name} 시작, {inner}, {name} 끝"
    if kind == "env":
        return _read_env(node, unknown)
    if kind == "pmod":
        return f"모드 {_read(node[1], unknown)}"
    if kind == "not":
        return f"{_read(node[1], unknown)} 아님"
    if kind == "unknown":
        if "\\" + node[1] not in unknown:
            unknown.append("\\" + node[1])
        return node[1]
    if kind == "frac":
        deriv = _read_derivative(node[1], node[2], unknown)
        if deriv:
            return deriv
        num, den = _read(node[1], unknown), _read(node[2], unknown)
        if _is_simple(node[1]) and _is_simple(node[2]):
            return f"{den} 분의 {num}"
        return f"분수 시작, {den} 분의 {num}, 분수 끝"
    if kind == "sqrt":
        inner = _read(node[1], unknown)
        name = "루트" if node[2] is None else f"{_read(node[2], unknown)} 제곱근"
        if _is_simple(node[1]):
            return f"{name} {inner}"
        return f"{name} 시작, {inner}, {name.split()[-1]} 끝"
    if kind == "binom":
        return f"{_read(node[1], unknown)} C {_read(node[2], unknown)}"
    if kind == "accent":
        word, inner = ACCENTS[node[1]][0], _read(node[2], unknown)
        return f"벡터 {inner}" if node[1] in VECTOR_ACCENTS else f"{inner} {word}"
    if kind == "script":
        return _read_script(node, unknown)
    return ""


def _d_mark(node):
    """미분 기호 d·∂ 인지 보고 (종류, 차수 노드)를 돌려준다. d², ∂² 처럼 위첨자가 차수."""
    order = None
    if node is not None and node[0] == "script" and node[2] is None:
        node, order = _only(node[1]), node[3]
    if node == ("var", "d"):
        return "미분", order
    if node == ("sym", "partial"):
        return "편미분", order
    return None, None


def _read_derivative(num, den, unknown: list) -> str:
    r"""\frac{d}{dx}, \frac{dy}{dx}, \frac{\partial^2 f}{\partial x \partial y} 를 미분으로 읽는다.

    분자·분모가 d(또는 ∂)와 변수 짝으로 딱 맞고 차수가 같을 때만. 아니면 '' (보통 분수로 읽음).
    """
    num_items = num[1] if num[0] == "group" else [num]
    den_items = den[1] if den[0] == "group" else [den]
    if not num_items or len(den_items) < 2 or len(den_items) % 2:
        return ""
    kind, num_order = _d_mark(num_items[0])
    if kind is None:
        return ""
    names, total, symbolic = [], 0, []
    for mark, var in zip(den_items[0::2], den_items[1::2]):
        k, extra = _d_mark(mark)
        power = None
        if var[0] == "script" and var[2] is None:
            var, power = _only(var[1]), var[3]
        if k != kind or extra is not None or var is None or var[0] not in ("var", "sym"):
            return ""
        name = _read(var, unknown)
        if name not in names:
            names.append(name)
        p = _only(power)
        if power is None:
            total += 1
        elif p is not None and p[0] == "num" and p[1].isdigit():
            total += int(p[1])
        else:
            symbolic.append(_read(power, unknown))
    order_n = _only(num_order)
    if num_order is None:
        num_r, ok = "1", total == 1 and not symbolic
    elif order_n is not None and order_n[0] == "num" and order_n[1].isdigit():
        num_r, ok = order_n[1], int(order_n[1]) == total and not symbolic
    else:
        num_r = _read(num_order, unknown)
        ok = total == 0 and symbolic == [num_r]
    if not ok:
        return ""
    order_word = "" if num_r == "1" else f"{num_r}계 "
    target = f"{', '.join(names)} 에 대한 {order_word}{kind}"
    if not num_items[1:]:
        return f"{target},"   # 연산자만: 뒤에 오는 식과 구분되게 쉼표
    return f"{_read(('group', num_items[1:]), unknown)} 의 {target}"


def _read_env(node, unknown: list) -> str:
    _, name, rows = node
    cells = [[_read(c, unknown) for c in row] for row in rows]
    if name in CASES_ENVS:
        parts = []
        for row in cells:
            value, cond = row[0], " ".join(c for c in row[1:] if c)
            parts.append(f"{value}, 조건 {cond}" if cond else value)
        return "경우 나누기 시작; " + "; ".join(parts) + "; 경우 나누기 끝"
    if name in LINES_ENVS:
        lines = [" ".join(c for c in row if c) for row in cells]
        return ("여러 줄 수식 시작; " + "; ".join(f"{i}줄: {t}" for i, t in enumerate(lines, 1))
                + "; 여러 줄 수식 끝")
    if name not in MATRIX_ENVS:
        unknown.append("\\begin{" + name + "}")
    word = MATRIX_ENVS.get(name, ("배열", "", ""))[0]
    if not cells:
        return f"빈 {word}"
    n_cols = max((len(r) for r in cells), default=0)
    body = "; ".join(f"{i}행: " + ", ".join(row) for i, row in enumerate(cells, 1))
    return f"{len(cells)}행 {n_cols}열 {word} 시작; {body}; {word} 끝"


# 이름이 두 글자 이상인 함수 기호 (sin, log …): f^{-1} 처럼 '역함수'로 읽을 대상
_FUNC_SYMS = {n for n, v in SYMBOLS.items() if v[2] == "mi" and v[1].isascii() and len(v[1]) > 1}


def _sup_meaning(b, s, sup_r: str):
    """위첨자를 '제곱'으로 단정하면 틀릴 수 있는 경우의 읽기. 해당 없으면 None."""
    letter = b is not None and b[0] == "var" and b[1] != "e"
    upper = letter and b[1].isupper()
    greek = b is not None and b[0] == "sym" and SYMBOLS[b[1]][2] == "mi" and b[1] not in _FUNC_SYMS
    # 전치: A^T, x^⊤, β^T, 행렬^T.  (1+r)^T 처럼 괄호에 붙으면 거듭제곱일 수도 있어 '위첨자 T' 로 중립
    if s in TRANSPOSE_MARKS:
        if letter or greek or (b is not None and b[0] == "env"):
            return " 의 전치"
        if b == ("sym", ")"):
            return " 의 위첨자 T"
    # 역: A^{-1} 은 '역', f^{-1}·sin^{-1} 은 '역함수'. x^{-1} 같은 소문자는 그대로 '마이너스 1 제곱'
    if sup_r == "마이너스 1" and b is not None:
        if upper:
            return " 의 역"
        if (b[0] == "var" and b[1] in "fgh") or (b[0] == "sym" and b[1] in _FUNC_SYMS):
            return " 의 역함수"
    # 여집합: A^c, A^∁
    if s in (("var", "c"), ("sym", "complement")) and upper:
        return " 의 여집합"
    # 한쪽 극한 0^+, 0^-
    if s == ("sym", "+"):
        return " 플러스"
    if s == ("sym", "-"):
        return " 마이너스"
    return None


def _read_script(node, unknown: list) -> str:
    _, base, sub, sup = node
    b = _only(base)
    sub_r = _read(sub, unknown) if sub is not None else ""
    sup_r = _read(sup, unknown) if sup is not None else ""

    # \operatorname*{argmax}_x 는 큰 연산자처럼 읽는다
    if b is not None and b[0] == "op" and b[1] in ARG_OPS and sub_r:
        return f"{sub_r} 에 대한 {OPERATOR_WORDS[b[1]]},"

    # 큰 연산자: 합·곱·적분·극한·상한…
    only_sup = bool(sup_r) and not sub_r and b is not None and b[0] == "sym" and b[1] not in INT_OPS | {"sum", "prod"}
    if b is not None and b[0] == "sym" and b[1] in BIG_OPS and not only_sup:
        # 뒤에 오는 식과 구분되도록 끝에 쉼표를 붙인다
        word = SYMBOLS[b[1]][0]
        if b[1] in LIMIT_OPS:
            return f"{sub_r} 일 때의 {word}," if sub_r else f"{word},"
        if b[1] in INT_OPS:
            if sub_r and sup_r:
                return f"{sub_r} 부터 {sup_r} 까지 {word},"
            if sup_r:
                return f"{sup_r} 까지 {word},"
            return f"{sub_r} 에서 {word}," if sub_r else f"{word},"
        if sup_r and not sub_r and b[1] in ("sum", "prod"):
            return f"{sup_r} 까지의 {word},"
        if sub_r and sup_r:
            return f"{sub_r} 부터 {sup_r} 까지의 {word},"
        return f"{sub_r} 에 대한 {word}," if sub_r else f"{word},"

    # 로그의 밑:  \log_2 → "밑이 2 인 로그"
    if b is not None and b[0] == "sym" and b[1] == "log" and sub_r and not sup_r:
        return f"밑이 {sub_r} 인 로그"

    text = _read(base, unknown)
    shape = _original(b)[0] if b is not None else None   # 고른 자리는 원래 모양으로 본다
    if not _is_simple(base) and shape not in SELF_CLOSED:
        text = f"{text} 끝"  # 밑이 길면 어디까지인지 알려 준다
    if sub_r:
        text = f"{text} 아래첨자 {sub_r}"
    if sup_r:
        s = _only(sup)
        meaning = _sup_meaning(b, s, sup_r)
        if meaning:
            text += meaning
        elif s == ("num", "2"):
            text += " 제곱"
        elif s == ("num", "3"):
            text += " 세제곱"
        elif s in (("sym", "circ"),):
            text += " 도"
        elif s in (("sym", "prime"), ("sym", "'")):
            text += " 프라임"
        elif _has_script(sup):
            text += f" 의 지수 시작, {sup_r}, 지수 끝"   # e^{-x^2}: 지수 안의 '제곱'과 헷갈리지 않게
        else:
            text += f" 의 {sup_r} 제곱"
    return text


def _original(node):
    """맥락으로 고른 자리("said")면 원래 노드. 읽기 말고 '모양'을 볼 때 쓴다.
    (고른 뒤에도 "지수 시작 … 지수 끝" 같은 경계 표시가 고르기 전과 같게 붙도록)"""
    while node is not None and node[0] == "said":
        node = node[2]
    return node


def _has_script(node) -> bool:
    """묶음 안에 첨자가 또 들어 있는지."""
    node = _original(node)
    if node is None:
        return False
    if node[0] == "script":
        return True
    return node[0] == "group" and any(_has_script(n) for n in node[1])


# ---------------------------------------------------------------------------
# 4-2. 뜻이 갈리는 자리와 후보
#      같은 모양인데 과목·맥락에 따라 뜻이 달라지는 자리를 찾고, CHOICES 사전으로 후보 읽기를 만든다.
#      고른 후보가 있으면 그 자리를 ("said", 고른 읽기, 원래 노드) 로 바꾼 나무를 읽는다.
#      고르지 않은 자리는 건드리지 않으므로 읽기가 지금까지와 똑같다.
# ---------------------------------------------------------------------------
_MOD = re.compile(r"\\[pb]?mod(?![A-Za-z])|(?<![A-Za-z\\])mod(?![A-Za-z])")   # \pmod{n}, \bmod, (mod n)


def _spot(name: str, symbol: str, neutral: str, x: str = "") -> dict:
    return {"symbol": symbol, "neutral": neutral,
            "candidates": [(meaning, frame.replace("{x}", x)) for meaning, frame in CHOICES[name]]}


def _capital(node) -> str | None:
    """대문자 한 글자(A, Σ)면 그 글자."""
    v = _only(node)
    if v is not None and v[0] == "var" and v[1].isupper():
        return v[1]
    if v is not None and v[0] == "sym" and SYMBOLS[v[1]][0].startswith("대문자 "):
        return SYMBOLS[v[1]][1]
    return None


def _spot_of(node) -> dict | None:
    """노드 하나만 보고 알 수 있는 '뜻이 갈리는 자리'. 아니면 None."""
    if node[0] == "delim" and node[1] == "abs" and _capital(node[2]):
        # |A|: 대문자 하나를 감싼 세로선. 절댓값일 수도, 집합의 원소 개수나 행렬식일 수도 있다
        return _spot("abs", f"|{_capital(node[2])}|", _read(node, []), _read(node[2], []))
    if node[0] != "script" or node[3] is None:
        return None
    _, base, sub, sup = node
    under = _read(("script", base, sub, None) if sub is not None else base, [])   # 위첨자를 뺀 부분의 읽기
    if _read(sup, []) == "마이너스 1" and _capital(base) and _only(base)[0] == "var":
        # A^{-1}: '역'은 틀린 말이 아니지만, 역행렬인지 역함수인지는 맥락이 정한다
        return _spot("inverse", f"{_capital(base)}^{{-1}}", _read(node, []), under)
    if _only(sup) in TRANSPOSE_MARKS and _only(base) == ("sym", ")"):
        # (…)^{T}: 괄호에 붙은 T 는 전치일 수도, T 제곱일 수도 있다
        return _spot("paren_T", "(…)^{T}", _read(node, []), under)
    return None


def _is_vector(node) -> bool:
    b = _only(node[1]) if node[0] == "script" else _only(node)
    return b is not None and b[0] == "accent" and b[1] in VECTOR_ACCENTS


# 식의 맨 앞에 올 수 있는 기호: 여는 괄호, 큰 연산자, 묶는 기호, 부호·부정·한정 기호
_OPERAND_STARTS = (_OPENERS | BIG_OPS | set(PAIRS) | set(SAME_BARS)
                   | {"-", "partial", "nabla", "neg", "lnot", "forall", "exists", "nexists", "angle"})


def _starts_operand(node) -> bool:
    """이 노드가 '식'의 시작일 수 있는지. (+ = , 닫는 괄호 같은 기호면 아니다)"""
    b = node[1] if node[0] == "script" else node
    if b[0] == "char":
        return False
    return b[0] != "sym" or SYMBOLS[b[1]][2] == "mi" or b[1] in _OPERAND_STARTS


def _spot_between(nodes: list, i: int, has_mod: bool) -> dict | None:
    r"""두 식 사이에 놓인 기호(\circ \equiv \sim \cdot)가 '뜻이 갈리는 자리'인지. 아니면 None.

    뜻이 분명하면 자리로 보지 않는다(규칙이 정한 읽기 그대로):
      30 \circ, 1 \sim 5 (숫자 뒤), a \equiv b \pmod{n} (모드가 있으면 합동), 2 \cdot 3 (벡터 사이가 아니면 곱하기)
      x \circ + y \circ = 180 \circ (오른쪽이 식이 아니라 + = 같은 기호: 두 식 사이가 아니다)
    """
    node = nodes[i]
    if node[0] != "sym" or node[1] not in BETWEEN_CHOICES or not 0 < i < len(nodes) - 1:
        return None
    name, left = node[1], nodes[i - 1]
    left = left[1] if left[0] == "script" else left
    left_is_operator = left[0] == "sym" and SYMBOLS[left[1]][2] == "mo" and left[1] not in _CLOSERS
    if left_is_operator or left[0] == "char" or not _starts_operand(nodes[i + 1]):
        return None
    if name in ("circ", "sim") and left[0] == "num":
        return None
    if name == "equiv" and has_mod:
        return None
    if name == "cdot" and not (_is_vector(nodes[i - 1]) and _is_vector(nodes[i + 1])):
        return None
    return _spot(name, SYMBOLS[name][1], SYMBOLS[name][0])


# 확률분포 이름 (소문자로 견줌). 'X ∼ 이름(…)' 이면 ∼ 는 '분포를 따름'으로 정한다
# 확률분포 이름 (대소문자 그대로 견줌). 'X ∼ 이름(…)' 이면 ∼ 는 '분포를 따름'으로 정한다
# 한 글자 이름(N, U)은 모수가 둘 이상일 때만 분포로 본다: 'N(μ, σ²)', 'U(0, 1)'. 'R ∼ N(t)'의 N(t)는 개체 수 같은 함수일 수 있다
DISTRIBUTIONS = {"Normal", "Norm", "Bin", "Binom", "Binomial", "Geo", "Geom", "Geometric", "Poisson", "Pois", "Po",
                 "Exp", "Expo", "Exponential", "Unif", "Uniform", "Ber", "Bern", "Bernoulli", "Gamma", "Beta",
                 "Mult", "Multinomial", "Hypergeometric", "HyperGeom", "NegBin", "NB", "Cauchy", "Weibull", "Lognormal",
                 "LogNormal", "Laplace", "Logistic", "Dir", "Dirichlet", "Cat", "Categorical"}
ONE_LETTER_DISTRIBUTIONS = {"N", "U"}
_RELATIONS_AFTER = {("sym", ","), ("char", ";"), ("sym", "="), ("sym", "<"), ("sym", ">"), ("sym", "le"), ("sym", "leq"),
                    ("sym", "ge"), ("sym", "geq"), ("sym", "neq"), ("sym", "approx")}


def _capital_variable(node) -> bool:
    """대문자 한 글자 변수(첨자 허용)인지. 확률변수 X, X_k, Y_{i} 처럼."""
    if node[0] == "script" and node[3] is None:
        node = node[1]
    return node[0] == "var" and len(node[1]) == 1 and node[1].isupper()


def _distribution_name(node) -> str | None:
    r"""분포 이름이면 그 이름(N, Bin, Geo, \mathcal{N} 의 N …), 아니면 None. 감마 함수 Γ 같은 기호는 보지 않는다."""
    if node[0] == "group" and len(node[1]) == 1:   # \mathcal{N}
        node = node[1][0]
    if node[0] in ("var", "op", "text") and isinstance(node[1], str):
        if node[1] in DISTRIBUTIONS or node[1] in ONE_LETTER_DISTRIBUTIONS:
            return node[1]
    return None


def _follows_distribution(nodes: list, i: int) -> bool:
    r"""'X \sim N(0, 1)', 'X_k \sim \operatorname{Geo}(p)' 처럼 대문자 확률변수와 분포 이름(…) 사이의 \sim 인지.
    이 모양이면 '분포를 따름'이 분명해서 맥락(Claude)에 묻지 않는다. (실행마다 '모름'과 '따름'으로 흔들리던 것)
    아래는 걸리지 않는다 (지금처럼 맥락으로 고르거나 중립으로 읽는다).
      - 'f(n) \sim g(n)'(점근), '\triangle ABC \sim \triangle DEF'(닮음): 왼쪽이 대문자 한 글자가 아니다
      - 'R \sim N(t)', 'F \sim \Gamma(x+1)': 한 글자 이름에 모수가 하나뿐이거나, 분포 이름이 아니다
      - 'S \sim N(t+1)/N(t)': 분포 이름(…) 뒤에 식이 더 이어진다 (괄호 뒤는 끝이거나 쉼표·관계 기호여야 한다)"""
    if not 0 < i < len(nodes) - 2 or nodes[i] != ("sym", "sim"):
        return False
    name = _distribution_name(nodes[i + 1])
    if not (_capital_variable(nodes[i - 1]) and name and nodes[i + 2] == ("sym", "(")):
        return False
    depth, commas = 0, 0
    for j in range(i + 2, len(nodes)):
        if nodes[j] == ("sym", "("):
            depth += 1
        elif nodes[j] == ("sym", ")"):
            depth -= 1
            if depth == 0:
                break
        elif nodes[j] == ("sym", ",") and depth == 1:
            commas += 1
    else:
        return False   # 닫는 괄호가 없다
    if j + 1 < len(nodes) and nodes[j + 1] not in _RELATIONS_AFTER:
        return False
    return name not in ONE_LETTER_DISTRIBUTIONS or commas >= 1


def _valid_pick(k, spot: dict) -> int | None:
    """고른 후보 번호가 그 자리의 후보 범위 안의 정수면 그 번호, 아니면 None(고르지 않은 것으로 본다)."""
    ok = isinstance(k, int) and not isinstance(k, bool) and 0 <= k < len(spot["candidates"])
    return k if ok else None


def _resolve(node, picks: dict, spots: list, has_mod: bool):
    """나무를 돌며 뜻이 갈리는 자리를 차례로 spots 에 담고, 고른 자리를 바꾼 새 나무를 돌려준다.

    picks = {자리 번호(0부터): 후보 번호(0부터)}. 번호가 맞지 않으면 고르지 않은 것으로 본다.
    자리 번호는 나무를 도는 순서라서, 같은 수식이면 무엇을 골랐든 항상 같다.
    """
    def put(spot, original):
        k = _valid_pick(picks.get(len(spots)), spot)
        spots.append(spot)
        return original if k is None else ("said", spot["candidates"][k][1], original)

    def go(n):
        return _resolve(n, picks, spots, has_mod) if n is not None else None

    spot = _spot_of(node)
    if spot is not None:
        return put(spot, node)
    kind = node[0]
    if kind == "group":
        out = []
        for i, n in enumerate(node[1]):
            if _follows_distribution(node[1], i):   # 뜻이 분명한 X ∼ 분포(…): 후보를 내지 않고 규칙으로 '따름'
                out.append(("said", dict(CHOICES["sim"])["분포를 따름"], n))
                continue
            between = _spot_between(node[1], i, has_mod)
            out.append(put(between, n) if between is not None else go(n))
        return ("group", out)
    if kind in ("frac", "binom"):
        return (kind, go(node[1]), go(node[2]))
    if kind == "sqrt":
        return (kind, go(node[1]), go(node[2]))
    if kind == "script":
        return (kind, go(node[1]), go(node[2]), go(node[3]))
    if kind in ("accent", "delim"):
        return (kind, node[1], go(node[2]))
    if kind == "env":
        return (kind, node[1], [[go(cell) for cell in row] for row in node[2]])
    if kind in ("pmod", "not"):
        return (kind, go(node[1]))
    return node


# ---------------------------------------------------------------------------
# 5. 나무 구조 → MathML
# ---------------------------------------------------------------------------
def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _row(node) -> str:
    """MathML 자식 자리에 딱 하나의 요소가 들어가도록 <mrow>로 감싼다."""
    return f"<mrow>{_ml(node)}</mrow>"


_ML_OPENER = {")": "(", "]": "[", "}": "{"}


def _ml_list(nodes: list) -> str:
    """나란한 노드들의 MathML. '(1 + 1/n)^{n}' 처럼 닫는 괄호에 붙은 첨자는 괄호로 묶인 전체에 붙인다.
    (그대로 두면 밑이 ')' 하나라서, 구조로 탐색하면 '닫는 괄호의 n 제곱'이 된다)"""
    parts, opens = [], []   # opens: (여는 괄호, parts 안의 자리)
    for n in nodes:
        base = n[1] if n[0] == "script" else n
        closer = base[1] if base[0] == "sym" and base[1] in _ML_OPENER else None
        if closer and opens and opens[-1][0] == _ML_OPENER[closer]:
            _, at = opens.pop()
            if n[0] == "script":
                inner = "".join(parts[at:]) + _ml(base)
                del parts[at:]
                parts.append(_ml(("script", ("mlraw", inner), n[2], n[3])))
                continue
        elif base[0] == "sym" and n[0] != "script" and base[1] in _ML_OPENER.values():
            opens.append((base[1], len(parts)))
        parts.append(_ml(n))
    return "".join(parts)


def _ml(node) -> str:
    if node is None:
        return ""
    kind = node[0]
    if kind == "group":
        return _ml_list(node[1])
    if kind == "mlraw":   # _ml_list 가 미리 만든 MathML 조각
        return node[1]
    if kind == "num":
        return f"<mn>{_esc(node[1])}</mn>"
    if kind == "var":
        return f"<mi>{_esc(node[1])}</mi>"
    if kind == "text":
        return f"<mtext>{_esc(node[1])}</mtext>"
    if kind == "char":
        return f"<mo>{_esc(node[1])}</mo>"
    if kind == "sym":
        _, ch, tag = SYMBOLS[node[1]]
        return f"<{tag}>{_esc(ch)}</{tag}>"
    if kind == "unknown":
        return f"<mtext>{_esc(chr(92) + node[1])}</mtext>"
    if kind == "op":
        return f"<mi>{_esc(node[1])}</mi>"
    if kind == "delim":
        left, right = DELIM_ML[node[1]]
        return f"<mrow><mo>{_esc(left)}</mo>{_ml(node[2])}<mo>{_esc(right)}</mo></mrow>"
    if kind == "env":
        return _ml_env(node)
    if kind == "pmod":
        return f"<mrow><mo>(</mo><mo>mod</mo>{_ml(node[1])}<mo>)</mo></mrow>"
    if kind == "not":
        return f'<menclose notation="updiagonalstrike">{_row(node[1])}</menclose>'
    if kind == "frac":
        return f"<mfrac>{_row(node[1])}{_row(node[2])}</mfrac>"
    if kind == "sqrt":
        if node[2] is not None:
            return f"<mroot>{_row(node[1])}{_row(node[2])}</mroot>"
        return f"<msqrt>{_ml(node[1])}</msqrt>"
    if kind == "binom":
        return (f'<mrow><mo>(</mo><mfrac linethickness="0">{_row(node[1])}{_row(node[2])}</mfrac>'
                f"<mo>)</mo></mrow>")
    if kind == "accent":
        mark = f"<mo>{_esc(ACCENTS[node[1]][1])}</mo>"
        if node[1] in UNDER_ACCENTS:
            return f'<munder accentunder="true">{_row(node[2])}{mark}</munder>'
        return f'<mover accent="true">{_row(node[2])}{mark}</mover>'
    if kind == "script":
        _, base, sub, sup = node
        b = _only(base)
        big = b is not None and ((b[0] == "sym" and b[1] in UNDER_OPS) or (b[0] == "op" and b[1] in ARG_OPS))
        if sub is not None and sup is not None:
            tag = "munderover" if big else "msubsup"
            return f"<{tag}>{_row(base)}{_row(sub)}{_row(sup)}</{tag}>"
        if sub is not None:
            tag = "munder" if big else "msub"
            return f"<{tag}>{_row(base)}{_row(sub)}</{tag}>"
        tag = "mover" if big else "msup"
        return f"<{tag}>{_row(base)}{_row(sup)}</{tag}>"
    return ""


def _ml_env(node) -> str:
    _, name, rows = node
    body = "".join("<mtr>" + "".join(f"<mtd>{_ml(c)}</mtd>" for c in row) + "</mtr>" for row in rows)
    if name in CASES_ENVS:
        return f'<mrow><mo>{{</mo><mtable columnalign="left">{body}</mtable></mrow>'
    if name in LINES_ENVS:
        return f'<mtable columnalign="left">{body}</mtable>'
    _, left, right = MATRIX_ENVS.get(name, ("", "", ""))
    fence_l = f"<mo>{_esc(left)}</mo>" if left else ""
    fence_r = f"<mo>{_esc(right)}</mo>" if right else ""
    return f"<mrow>{fence_l}<mtable>{body}</mtable>{fence_r}</mrow>"


# ---------------------------------------------------------------------------
# 6. 밖에서 쓰는 함수
# ---------------------------------------------------------------------------
def to_korean(src: str) -> str:
    return describe(src)["reading"]


def _say(tree, unknown: list) -> str:
    reading = re.sub(r"\s+", " ", _read(tree, unknown))
    return reading.replace(" ,", ",").replace(" ;", ";").strip().rstrip(",")


def describe(src: str, picks: dict[int, int] | None = None) -> dict:
    """수식 하나 → {latex, reading, mathml, unknown, ok, choices, chosen_by}

    picks 는 뜻이 갈리는 자리에서 고른 후보 {자리 번호: 후보 번호} (math_context.py 가 쪽 글을 보고 정한다).
    없으면 기본(중립) 읽기다. choices 는 자리마다 하나씩:
      {symbol 기호, neutral 그 자리의 기본 읽기, candidates [{meaning 뜻, part 그 자리의 읽기, reading 수식 전체 읽기}],
       chosen 고른 후보 번호 또는 None, chosen_by "context"|"neutral", evidence 근거 구절, reason 고르지 못한 이유}
    chosen_by: "rule" 뜻이 갈리는 자리가 없음 · "context" 모든 자리를 맥락으로 고름 · "neutral" 고르지 못한 자리가 있음
    MathML 은 구조만 담으므로 무엇을 골라도 같고, alttext 만 최종 읽기로 바뀐다.
    """
    latex = normalize(src)
    picks = dict(picks or {})
    unknown: list[str] = []
    try:
        tree = _Parser(latex).parse()
        has_mod = bool(_MOD.search(latex))
        spots: list[dict] = []
        reading = _say(_resolve(tree, picks, spots, has_mod), unknown)
        mathml = (f'<math xmlns="http://www.w3.org/1998/Math/MathML" display="block" '
                  f'alttext="{_esc(reading)}">{_row(tree)}</math>')
        choices = []
        for i, spot in enumerate(spots):
            chosen = _valid_pick(picks.get(i), spot)
            choices.append({
                "symbol": spot["symbol"], "neutral": spot["neutral"],
                # 후보마다 '이 자리만 그 후보로 바꿔 읽은 수식 전체'를 같이 낸다 (화면에서 다른 후보를 들을 수 있게)
                "candidates": [{"meaning": meaning, "part": part,
                                "reading": _say(_resolve(tree, {**picks, i: j}, [], has_mod), [])}
                               for j, (meaning, part) in enumerate(spot["candidates"])],
                "chosen": chosen, "chosen_by": "neutral" if chosen is None else "context",
                "evidence": "", "reason": ""})
        chosen_by = ("rule" if not choices else
                     "context" if all(c["chosen"] is not None for c in choices) else "neutral")
        return {"latex": latex, "reading": reading or "(빈 수식)", "mathml": mathml,
                "unknown": unknown, "ok": True, "choices": choices, "chosen_by": chosen_by}
    except Exception as e:  # 규칙으로 못 읽는 모양: 원문을 그대로 보여 준다
        return {"latex": latex, "reading": f"자동 변환 실패. 원문: {src}", "mathml": "",
                "unknown": [], "ok": False, "error": type(e).__name__, "choices": [], "chosen_by": "rule"}


# ---------------------------------------------------------------------------
# 7. 글 한 줄에서 수식 찾기 (pdf/formulas.py 에서 사용)
# ---------------------------------------------------------------------------
_INLINE = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]")
_LATEX_CMD = re.compile(r"\\(frac|dfrac|sqrt|sum|int|prod|lim|cdot|times|leq|geq|neq|infty|partial"
                        r"|alpha|beta|gamma|theta|lambda|sigma|mu|pi|mathbf|left|binom)(?![A-Za-z])")
_REL = set("=≠≈≤≥<>")
# 글 속에서도 흔히 쓰여서 이것만으로는 수식이라고 보지 않는 기호 (예: 1∼5쪽, ∴ 결론, ⟨참고⟩)
_WEAK = set("∼≃≅↔←↑↓⟶↦∴∵⟨⟩△°⋆∗‖∣⊤⊺ℓℏ⋮⋱ℜℑ⇐⟹∁")
_MATH_ONLY = set("±×÷√∑∏∫∂∇∞∈∉⊂⊆∪∩→⇒⇔⋅⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ₀₁₂₃₄₅₆₇₈₉") | (set(_UNI2CMD) - _WEAK)
# 수식이 아닌 조각을 거르는 규칙 (실제 강의 PDF에서 잘못 잡혔던 것)
_BAD_START = set("/:+′^)]}×÷·,;.")                      # 앞이 잘린 조각: "/m².", ": 1 m²", "+ ^{=}", "′ x"
_REL_IN_SUP = re.compile(r"\^\{[^}]*[=≠≈≤≥<>∝]")          # 위첨자 안에 관계 기호: 수식편집기 분수가 깨진 것
_UNIT_ONLY = re.compile(r"[\d.,\s]*(?:[kcmμµn]?m|kg|g|m?s|m?L|k?Hz|°C)(?:²|³|\^\{[23]\})?"
                        r"(?:/(?:s|m|h)(?:²|³|\^\{[23]\})?)?[.,]?")      # 숫자 + 단위만: "1 m²"
_SCALE_ONLY = re.compile(r"10(?:[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+|\^\{?[-−]?\d+\}?)")             # 축 배율: "× 10³"
_FUNC_NAMES = ({n for n, v in SYMBOLS.items() if n.isalpha() and n.islower() and len(n) >= 3 and n.isascii()}
               | {w.lower() for w in OPERATOR_WORDS})   # 영어 문장으로 보지 않을 함수 이름
FUNC_NAMES = _FUNC_NAMES   # pdf/formulas.py 가 분수 식 옆 영어 낱말을 가를 때도 쓴다


# 줄 앞 번호표: 1) a) 가) iv) Step 1). 뒤에 빈칸이 오고 그다음이 관계 기호가 아니어야 한다
# ('N(' 과 갈라진 조각 't) = N(0)' 은 번호표가 아니다)
_LIST_LABEL = re.compile(r"^(?:Step\s*)?(?:\d{1,2}|[A-Za-z]|[가-힣]|[ivxIVX]{1,4})\)\s+(?![=≠≈≤≥<>])")


def _mathy(s: str) -> bool:
    return any(c in s for c in "\\^_=+-*/<>") or any(c in _MATH_ONLY for c in s)


# 낱말을 잇는 '-'·'/': 양쪽 다 영어 글자가 두 개 이상 붙은 낱말 ('Wi-Fi', 'TCP/IP'). 'a/b', 'N-1', 'x-1' 은 해당 없음
_WORD = r"[A-Za-z\d]*[A-Za-z]{2}[A-Za-z\d]*"
_JOINED_WORD = re.compile(r"(?<![\w\\])" + _WORD + r"(?:[-‐‑/]" + _WORD + r")+(?!\w)")


def has_math_signs(line: str) -> bool:
    """연산·관계 기호나 수학 기호가 하나라도 있는지. (글머리표를 뗀 낱말 'IoT' 같은 것을 수식으로 남기지 않으려고)
    낱말을 잇는 '-'·'/'('Wi-Fi', 'TCP/IP')는 세지 않는다. 단 미분 'dN/dt' 는 수식 기호로 센다."""
    return _mathy(_JOINED_WORD.sub(lambda m: m.group() if _DERIV_TEXT.search(m.group()) else " ", line))


def _classify_line(line: str) -> str | None:
    """줄 하나가 수식인지 본다. "formula"(수식), "fragment"(수식처럼 보이지만 잘린 조각), None(수식 아님).
    수식편집기의 수학용 기울임 글자(𝑁, 𝐵, 𝑡)는 보통 글자로 보고 판단한다. (𝑁0 + 𝐵−𝐷= 𝑁(1) 을 놓치지 않게)"""
    s = "".join(unicodedata.normalize("NFKC", c) if "\U0001D400" <= c <= "\U0001D7FF" or c == "ℎ" else c
                for c in line.strip())
    if not 3 <= len(s) <= 120:
        return None
    chars = [c for c in s if not c.isspace()]
    hangul = sum("가" <= c <= "힣" for c in chars)
    if hangul > len(chars) * 0.2:  # 한글 문장은 수식이 아님
        return None
    has_rel = any(c in _REL for c in s)
    has_math = any(c in _MATH_ONLY for c in s) or "^{" in s or "_{" in s
    if not (has_rel or has_math):
        return None
    rest = s.lstrip("".join(_BAD_START) + " ")
    if not has_rel and (_UNIT_ONLY.fullmatch(rest) or _SCALE_ONLY.fullmatch(rest)):
        return None    # 숫자 + 단위뿐 ("1 m²", "/m².") 이나 그래프 축 배율 ("× 10³"): 수식이 아님
    if _REL_IN_SUP.search(s):
        return "fragment"   # 위첨자 안에 관계 기호: 수식편집기 분수가 깨진 것
    body = _LIST_LABEL.sub("", s, count=1)   # '1) y = 2x + 1' 의 번호표 ')' 는 괄호 짝에 넣지 않는다
    opened, closed = body.count("(") + body.count("["), body.count(")") + body.count("]")   # [0, 1) 같은 반열린구간 허용
    if not has_rel and (s[0] in _BAD_START or opened != closed):
        return "fragment"   # 앞이 잘린 조각("′ x", "+ ^{−}"), 괄호 짝이 안 맞는 조각("(Δt")
    if has_rel and (s[0] in ")]},;:" or opened != closed):
        return "fragment"   # 관계 기호가 있어도 앞·뒤가 잘린 식(") = B/N(0)", ", N(t)= N(0)", "1. r= 0 (b= d")
    if s[0] in _REL and not has_math and any(c.isalnum() for c in s):
        return "fragment"   # 왼쪽이 잘린 식("= 3x + 2"): 조용히 버리지 않고 조각으로 알린다
    if has_rel and s.rstrip(" ,.")[-1:] in _REL:
        return "fragment"   # 오른쪽이 잘린 식("𝔼[𝑋_{𝑘}]=", "Event ℇ1: ℓ𝑑 >"): 관계 기호로 끝난다
    words = [w for w in re.findall(r"[A-Za-z]{3,}", s) if w.lower() not in _FUNC_NAMES]
    if len(words) >= 2:  # 영어 문장·주소 등
        return None
    if has_math:
        return "formula"
    if re.search(r"[A-Za-z0-9)\]}|]\s*[=<>≤≥≠≈]\s*[A-Za-z0-9(\-\\|]", s):
        return "formula"
    return None


def looks_like_formula(line: str) -> bool:
    """LaTeX 표시가 없는 줄이 수식처럼 보이는지 (예: x² + y² = z²,  T(n) = 2T(n/2) + n)."""
    return _classify_line(line) == "formula"


def formula_fragment(line: str) -> bool:
    """수식처럼 보이지만 잘린 조각이라 읽지 않는 줄인지. (결과에 '확인 필요'로 원문을 알린다)"""
    if find_formulas(line):
        return False
    return _classify_line(line) == "fragment"


def _math_letter(c: str) -> bool:
    """수식편집기의 수학용 글자(𝑋, 𝔼, 𝜎, ℓ)인지. 보통 글의 알파벳과 구별되는 글자라 수식이 어디서 시작하는지 알려 준다."""
    return "\U0001D400" <= c <= "\U0001D7FF" or c in "ℓℇℎ"


# 글 속 수식을 떼어 낼 때 칸막이로 보는 낱말: 영어 낱말(두 글자 이상)과 한글 낱말. 함수 이름(log, max …)은 수식의 일부다
_SENTENCE_WORD = re.compile(r"[A-Za-z]{2,}|[가-힣]+")
INLINE_MIN = 3    # 글 속에서 떼어 낸 수식의 최소 길이 (빈칸 빼고). '𝑟,' 처럼 글자 하나는 수식으로 내지 않는다
INLINE_LONG = 10  # 관계 기호나 괄호류가 없으면 이 길이 이상이어야 낸다. ('𝑋_{𝑘}', '𝑘−1' 같은 글 속 짧은 식은 문장으로 충분하다)
_INLINE_STRONG = set("|[⌈⌊∼∈∉∑∏∫∪∩⊂⊆") | _REL   # 이것이 있으면 짧아도 수식으로 낸다 (뜻이 갈리는 |A|, ∼ 도 여기)
_ABBREV = re.compile(r"^(?:[A-Za-z]\.)+[A-Za-z]?\s+|^&\s*")   # 덩이 앞의 약어('r.v.s', 'i.e.')나 '&'는 수식이 아니다


def _math_runs(line: str) -> list[str]:
    """영어·한글 문장 속에 끼워 넣은 수식을 떼어 낸다. (예: 'If |𝐶|> 4𝑛^{3/4} then FAIL' → ['|𝐶|> 4𝑛^{3/4}'])
    수식편집기의 수학용 글자(𝑋, 𝔼)가 든 줄에서만 한다. 보통 글자로 쓴 줄은 낱말과 변수를 가를 수 없어서 하지 않는다.
    낱말 사이의 덩이 중 아래를 모두 만족하는 것만 수식으로 본다.
      - 수학용 글자가 있고, 빈칸 빼고 INLINE_MIN 글자 이상
      - 관계 기호·괄호류(| [ ⌈ ⌊)·∼·∈·∑ 같은 기호가 있거나, 없으면 INLINE_LONG 글자 이상 ('𝑃(𝑋)', '𝑘−1' 만으로는 내지 않는다)
      - 괄호 짝이 맞고, 관계·연산 기호나 닫는 괄호로 시작하지 않는다 (잘린 조각은 내지 않는다)"""
    if not any(_math_letter(c) for c in line):
        return []
    pieces, last = [], 0
    for m in _SENTENCE_WORD.finditer(line):
        if m.group().lower() in _FUNC_NAMES:
            continue
        pieces.append(line[last:m.start()])
        last = m.end()
    pieces.append(line[last:])
    out = []
    for p in pieces:
        p = _ABBREV.sub("", p.strip(" \t,.:;–•-")).strip(" \t,.:;")
        dense = p.replace(" ", "")
        if len(dense) < INLINE_MIN or not any(_math_letter(c) for c in p):
            continue
        if not any(c in _INLINE_STRONG for c in p) and len(dense) < INLINE_LONG:
            continue
        if p[0] in _BAD_START or p[0] in _REL or p[0] in "−":
            continue
        if (p.count("(") != p.count(")") or p.count("[") != p.count("]") or p.count("{") != p.count("}")
                or p.count("|") % 2):
            continue
        out.append(p)
    return out


def find_formulas(line: str) -> list[str]:
    """한 줄에서 수식 원문을 찾아 돌려준다. 없으면 빈 목록.
    줄 전체가 수식이 아니면(영어 문장 등) 글 속에 끼운 수식을 찾아본다 (_math_runs)."""
    found = [next(g for g in m.groups() if g) for m in _INLINE.finditer(line)]
    found = [f.strip() for f in found if f.strip() and _mathy(f)]
    if found:
        return found
    if _LATEX_CMD.search(line) or looks_like_formula(line):
        return [line.strip()]
    if _classify_line(line) is None:
        return _math_runs(line)
    return []
