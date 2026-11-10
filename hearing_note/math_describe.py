r"""수식을 '한국어 읽기 문장'과 'MathML'로 바꾼다. AI 없이 규칙만으로 동작.  [담당: 임유정]

흐름
  원문 (LaTeX 예: \frac{a}{b},  또는 PDF 글자 예: x² + y² = z²)
    → normalize()   유니코드 기호를 LaTeX 모양으로 맞춘다 (² → ^{2}, π → \pi)
    → _Parser       LaTeX를 나무 구조(노드)로 쪼갠다
    → _read()       한국어 읽기 문장   예) \frac{a}{b} → "b 분의 a",  x^{2} → "x 제곱"
    → _ml()         MathML (NVDA+MathCAT 등에서 구조 탐색용)

읽는 법을 바꾸고 싶으면 아래 SYMBOLS 사전만 고치면 된다.
규칙에 없는 명령(예: \foo)은 'unknown'에 담아 화면에 "확인 필요"로 표시한다. (나중에 LLM 보완 예정)
"""
import html
import re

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
    # 함수 이름
    "sin": ("사인", "sin", "mi"), "cos": ("코사인", "cos", "mi"), "tan": ("탄젠트", "tan", "mi"),
    "log": ("로그", "log", "mi"), "ln": ("자연로그", "ln", "mi"), "exp": ("익스포넨셜", "exp", "mi"),
    "max": ("맥스", "max", "mi"), "min": ("민", "min", "mi"), "det": ("행렬식", "det", "mi"),
    # 큰 연산자 (위·아래 첨자를 따로 읽음)
    "sum": ("합", "∑", "mo"), "prod": ("곱", "∏", "mo"), "int": ("적분", "∫", "mo"),
    "lim": ("극한", "lim", "mo"),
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
    # 한 글자 기호
    "+": ("플러스", "+", "mo"), "-": ("마이너스", "−", "mo"), "=": ("이퀄", "=", "mo"),
    "<": ("작음", "<", "mo"), ">": ("큼", ">", "mo"), "/": ("나누기", "/", "mo"),
    "(": ("괄호 열고", "(", "mo"), ")": ("괄호 닫고", ")", "mo"),
    "[": ("대괄호 열고", "[", "mo"), "]": ("대괄호 닫고", "]", "mo"),
    "|": ("세로선", "|", "mo"), ",": ("쉼표", ",", "mo"), "!": ("팩토리얼", "!", "mo"),
    "'": ("프라임", "′", "mo"), "%": ("퍼센트", "%", "mo"),
}
BIG_OPS = {"sum", "prod", "int", "lim"}
SPACING = {",", ";", ":", "!", " ", "quad", "qquad", "displaystyle", "textstyle", "limits"}
FRAC_CMDS = {"frac", "dfrac", "tfrac"}
TEXT_CMDS = {"text", "textrm", "mathrm", "mbox", "operatorname"}
STYLE_CMDS = {"mathbf", "mathit", "mathcal", "mathbb", "boldsymbol", "mathsf"}
DELIM_CMDS = {"left", "right", "big", "Big", "bigl", "bigr", "Bigl", "Bigr"}
ACCENTS = {  # 이름: (읽기, 위에 붙는 글자)
    "overline": ("바", "¯"), "bar": ("바", "¯"), "hat": ("햇", "^"), "widehat": ("햇", "^"),
    "vec": ("벡터", "→"), "dot": ("닷", "˙"), "tilde": ("틸드", "~"),
}

# ---------------------------------------------------------------------------
# 2. 유니코드 → LaTeX 맞추기 (PDF에서 뽑은 글자는 x² 처럼 나온다)
# ---------------------------------------------------------------------------
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿⁱ", "0123456789+-ni")
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋ₙᵢ", "0123456789+-ni")
_UNI2CMD = {}
for _name, (_r, _ch, _t) in SYMBOLS.items():
    if len(_ch) == 1 and not _ch.isascii() and _name.isalpha():
        _UNI2CMD.setdefault(_ch, _name)
_UNI2CMD.update({"·": "cdot", "Σ": "sum", "∑": "sum", "Π": "prod", "∏": "prod"})
_FUNC_WORD = re.compile(r"(?<![\\A-Za-z])(sin|cos|tan|log|ln|exp|lim|max|min)(?![A-Za-z])")


def normalize(src: str) -> str:
    """$...$ 표시를 벗기고, 유니코드 수학 기호를 LaTeX 명령으로 바꾼다."""
    s = src.strip()
    for a, b in (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]")):
        if s.startswith(a) and s.endswith(b) and len(s) > len(a) + len(b):
            s = s[len(a):-len(b)].strip()
            break
    s = s.replace("−", "-").replace("–", "-").replace("∕", "/")
    s = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿⁱ]+", lambda m: "^{" + m.group().translate(_SUP) + "}", s)
    s = re.sub(r"[₀₁₂₃₄₅₆₇₈₉₊₋ₙᵢ]+", lambda m: "_{" + m.group().translate(_SUB) + "}", s)
    s = re.sub(r"√\(([^()]*)\)", r"\\sqrt{\1}", s)
    s = s.replace("√", "\\sqrt ")
    s = "".join(f"\\{_UNI2CMD[c]} " if c in _UNI2CMD else c for c in s)
    s = _FUNC_WORD.sub(r"\\\1 ", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# 3. LaTeX → 나무 구조
#    노드 모양: ("num","3") ("var","x") ("text","속도") ("char",".") ("sym","alpha")
#              ("unknown","foo") ("group",[...]) ("frac",분자,분모) ("sqrt",안,몇제곱근)
#              ("script",밑,아래첨자,위첨자) ("accent","hat",안) ("binom",n,k)
# ---------------------------------------------------------------------------
# 숫자는 10,000 처럼 천 단위 쉼표가 있어도 한 덩어리로 읽는다
_TOKEN = re.compile(r"\\([A-Za-z]+|.)|(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)|([A-Za-z])|([가-힣]+)|(\S)")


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
        return nodes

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
                return ("group", self.parse_list(stop_at_brace=True))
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


def _read(node, unknown: list) -> str:
    kind = node[0]
    if kind == "group":
        return " ".join(p for p in (_read(n, unknown) for n in node[1]) if p)
    if kind in ("num", "var", "text", "char"):
        return node[1]
    if kind == "sym":
        return SYMBOLS[node[1]][0]
    if kind == "unknown":
        if "\\" + node[1] not in unknown:
            unknown.append("\\" + node[1])
        return node[1]
    if kind == "frac":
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
        return f"벡터 {inner}" if node[1] == "vec" else f"{inner} {word}"
    if kind == "script":
        return _read_script(node, unknown)
    return ""


def _read_script(node, unknown: list) -> str:
    _, base, sub, sup = node
    b = _only(base)
    sub_r = _read(sub, unknown) if sub is not None else ""
    sup_r = _read(sup, unknown) if sup is not None else ""

    # 큰 연산자: 합·곱·적분·극한
    if b is not None and b[0] == "sym" and b[1] in BIG_OPS:
        # 뒤에 오는 식과 구분되도록 끝에 쉼표를 붙인다
        word = SYMBOLS[b[1]][0]
        if b[1] == "lim":
            return f"{sub_r} 일 때의 극한," if sub_r else f"{word},"
        if b[1] == "int":
            if sub_r and sup_r:
                return f"{sub_r} 부터 {sup_r} 까지 적분,"
            return f"{sub_r} 에서 적분," if sub_r else f"{word},"
        if sub_r and sup_r:
            return f"{sub_r} 부터 {sup_r} 까지의 {word},"
        return f"{sub_r} 에 대한 {word}," if sub_r else f"{word},"

    # 로그의 밑:  \log_2 → "밑이 2 인 로그"
    if b is not None and b[0] == "sym" and b[1] == "log" and sub_r and not sup_r:
        return f"밑이 {sub_r} 인 로그"

    text = _read(base, unknown)
    if not _is_simple(base):
        text = f"{text} 끝"  # 밑이 길면 어디까지인지 알려 준다
    if sub_r:
        text = f"{text} 아래첨자 {sub_r}"
    if sup_r:
        s = _only(sup)
        if s == ("num", "2"):
            text += " 제곱"
        elif s == ("num", "3"):
            text += " 세제곱"
        elif s in (("sym", "circ"),):
            text += " 도"
        elif s in (("sym", "prime"), ("sym", "'")):
            text += " 프라임"
        else:
            text += f" 의 {sup_r} 제곱"
    return text


# ---------------------------------------------------------------------------
# 5. 나무 구조 → MathML
# ---------------------------------------------------------------------------
def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _row(node) -> str:
    """MathML 자식 자리에 딱 하나의 요소가 들어가도록 <mrow>로 감싼다."""
    return f"<mrow>{_ml(node)}</mrow>"


def _ml(node) -> str:
    if node is None:
        return ""
    kind = node[0]
    if kind == "group":
        return "".join(_ml(n) for n in node[1])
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
        return f'<mover accent="true">{_row(node[2])}<mo>{_esc(ACCENTS[node[1]][1])}</mo></mover>'
    if kind == "script":
        _, base, sub, sup = node
        b = _only(base)
        big = b is not None and b[0] == "sym" and b[1] in ("sum", "prod", "lim")
        if sub is not None and sup is not None:
            tag = "munderover" if big else "msubsup"
            return f"<{tag}>{_row(base)}{_row(sub)}{_row(sup)}</{tag}>"
        if sub is not None:
            tag = "munder" if big else "msub"
            return f"<{tag}>{_row(base)}{_row(sub)}</{tag}>"
        tag = "mover" if big else "msup"
        return f"<{tag}>{_row(base)}{_row(sup)}</{tag}>"
    return ""


# ---------------------------------------------------------------------------
# 6. 밖에서 쓰는 함수
# ---------------------------------------------------------------------------
def to_korean(src: str) -> str:
    return describe(src)["reading"]


def describe(src: str) -> dict:
    """수식 하나 → {latex, reading, mathml, unknown, ok}"""
    latex = normalize(src)
    unknown: list[str] = []
    try:
        tree = _Parser(latex).parse()
        reading = _read(tree, unknown)
        reading = re.sub(r"\s+", " ", reading).replace(" ,", ",").strip()
        mathml = (f'<math xmlns="http://www.w3.org/1998/Math/MathML" display="block" '
                  f'alttext="{_esc(reading)}">{_row(tree)}</math>')
        return {"latex": latex, "reading": reading or "(빈 수식)", "mathml": mathml,
                "unknown": unknown, "ok": True}
    except Exception as e:  # 규칙으로 못 읽는 모양: 원문을 그대로 보여 준다
        return {"latex": latex, "reading": f"자동 변환 실패. 원문: {src}", "mathml": "",
                "unknown": [], "ok": False, "error": type(e).__name__}


# ---------------------------------------------------------------------------
# 7. 글 한 줄에서 수식 찾기 (pdf_extract.py 에서 사용)
# ---------------------------------------------------------------------------
_INLINE = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]")
_LATEX_CMD = re.compile(r"\\(frac|dfrac|sqrt|sum|int|prod|lim|cdot|times|leq|geq|neq|infty|partial"
                        r"|alpha|beta|gamma|theta|lambda|sigma|mu|pi|mathbf|left|binom)(?![A-Za-z])")
_REL = set("=≠≈≤≥<>")
_MATH_ONLY = set("±×÷√∑∏∫∂∇∞∈∉⊂⊆∪∩→⇒⇔⋅⁰¹²³⁴⁵⁶⁷⁸⁹ⁿ₀₁₂₃₄₅₆₇₈₉") | set(_UNI2CMD)
_FUNC_NAMES = {"sin", "cos", "tan", "log", "exp", "lim", "max", "min"}


def _mathy(s: str) -> bool:
    return any(c in s for c in "\\^_=+-*/<>") or any(c in _MATH_ONLY for c in s)


def looks_like_formula(line: str) -> bool:
    """LaTeX 표시가 없는 줄이 수식처럼 보이는지 (예: x² + y² = z²,  T(n) = 2T(n/2) + n)."""
    s = line.strip()
    if not 3 <= len(s) <= 120:
        return False
    chars = [c for c in s if not c.isspace()]
    hangul = sum("가" <= c <= "힣" for c in chars)
    if hangul > len(chars) * 0.2:  # 한글 문장은 수식이 아님
        return False
    has_rel = any(c in _REL for c in s)
    has_math = any(c in _MATH_ONLY for c in s) or "^{" in s
    if not (has_rel or has_math):
        return False
    words = [w for w in re.findall(r"[A-Za-z]{3,}", s) if w.lower() not in _FUNC_NAMES]
    if len(words) >= 2:  # 영어 문장·주소 등
        return False
    if has_math:
        return True
    return bool(re.search(r"[A-Za-z0-9)\]}]\s*[=<>≤≥≠≈]\s*[A-Za-z0-9(\-\\]", s))


def find_formulas(line: str) -> list[str]:
    """한 줄에서 수식 원문을 찾아 돌려준다. 없으면 빈 목록."""
    found = [next(g for g in m.groups() if g) for m in _INLINE.finditer(line)]
    found = [f.strip() for f in found if f.strip() and _mathy(f)]
    if found:
        return found
    if _LATEX_CMD.search(line) or looks_like_formula(line):
        return [line.strip()]
    return []
