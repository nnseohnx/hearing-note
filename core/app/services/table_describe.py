"""표를 '말로' 설명한다. AI 없이 규칙만으로 동작.

스크린리더 사용자는 표를 칸 단위로 이동하며 듣는데, 큰 표는 전체 그림을 잡기 어렵다.
그래서 표 앞에 '무엇을 비교하는 표인지, 크기, 눈에 띄는 값'을 먼저 알려 주고,
원하면 한 줄씩 문장으로 들을 수 있게 한다.
"""
import re

NUM_RE = re.compile(r"^[-+]?\d[\d,]*(\.\d+)?\s*%?$")


def to_number(s: str):
    s = s.strip()
    if not NUM_RE.match(s):
        return None
    try:
        return float(s.replace(",", "").replace("%", "").strip())
    except ValueError:
        return None


# ---- 조사 고르기: '학생 수은(는)' 대신 '학생 수는'처럼 받침에 맞는 조사 하나만 붙인다 ----
# 숫자 끝자리를 소리 내어 읽었을 때 받침: 0 영(ㅇ) 1 일(ㄹ) 2 이 3 삼(ㅁ) 4 사 5 오 6 육(ㄱ) 7 칠(ㄹ) 8 팔(ㄹ) 9 구
_DIGIT_END = {"0": "ㅇ", "1": "ㄹ", "2": "", "3": "ㅁ", "4": "", "5": "", "6": "ㄱ", "7": "ㄹ", "8": "ㄹ", "9": ""}
# 끝이 0인 정수: 10 십(ㅂ), 100 백(ㄱ), 1000 천(ㄴ), 10000 이상 만·억(ㄴ)
_ZEROS_END = {1: "ㅂ", 2: "ㄱ", 3: "ㄴ"}
# 영어 글자를 읽은 소리의 받침: L 엘, M 엠, N 엔, R 알 (나머지 에이·비·엑스… 는 받침 없음)
_LATIN_END = {"l": "ㄹ", "m": "ㅁ", "n": "ㄴ", "r": "ㄹ"}
# 기호를 읽은 소리의 받침: ² 제곱, ³ 세제곱, % 퍼센트
_SIGN_END = {"²": "ㅂ", "³": "ㅂ", "%": ""}
_JONG = "_ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"   # 종성 차례 (0번은 받침 없음)
_PAIRS = {"은는": ("은", "는"), "이가": ("이", "가"), "을를": ("을", "를"), "과와": ("과", "와"), "으로": ("으로", "로")}


def _final_sound(word: str):
    """낱말을 소리 내어 읽었을 때 끝 받침. 받침 없으면 "", 알 수 없으면 None."""
    # 닫는 괄호는 소리가 없으므로 그 앞 글자로 고른다: '값(명)' → '명' → '값(명)은'
    w = word.strip().rstrip(")]} ")
    if not w or w.endswith(("(", "[")):
        return None
    last = w[-1]
    if "가" <= last <= "힣":
        return _JONG[(ord(last) - 0xAC00) % 28].replace("_", "")
    if last in _SIGN_END:   # '²'.isdigit() 도 참이라 숫자보다 먼저 본다
        return _SIGN_END[last]
    if last in "0123456789":
        digits = re.search(r"[0-9]+(\.[0-9]+)?$", w.replace(",", "")).group()
        if "." in digits or last != "0":
            return _DIGIT_END[last]
        zeros = len(digits) - len(digits.rstrip("0"))
        if zeros == len(digits):   # 0 하나(또는 00)는 '영'
            return "ㅇ"
        return _ZEROS_END.get(zeros, "ㄴ")
    if last.isascii() and last.isalpha():
        return _LATIN_END.get(last.lower(), "")
    return None


def josa(word: str, pair: str) -> str:
    """낱말 뒤에 받침에 맞는 조사를 붙인다. josa('평균', '은는') → '평균은'.
    끝소리를 알 수 없으면 예전처럼 '은(는)' 두 가지를 다 적는다. ('으로'는 ㄹ 받침 뒤에서도 '로')"""
    with_batchim, without = _PAIRS[pair]
    end = _final_sound(word)
    if end is None:
        return f"{word}{with_batchim}({without})" if pair != "으로" else f"{word}(으)로"
    if pair == "으로":
        return word + ("로" if end in ("", "ㄹ") else "으로")
    return word + (with_batchim if end else without)


def _is_key_column(rows) -> bool:
    """첫 열이 x값·연도처럼 겹치지 않고 차례로 늘거나 주는 숫자 열인지. 그러면 행을 'n번째 행' 대신 그 값으로 가리킨다."""
    body = [r for r in rows[1:] if r]
    # 다른 열이 있어야 그 값으로 행을 가리킬 수 있고, 행이 둘뿐이면 차례로 는다는 것을 판단하기 어렵다
    if len(body) < 3 or len(rows[0]) < 2 or not rows[0][0].strip():
        return False
    values = [to_number(r[0]) for r in body]
    if any(v is None for v in values):
        return False
    steps = [b - a for a, b in zip(values, values[1:])]
    return all(s > 0 for s in steps) or all(s < 0 for s in steps)


def has_row_header(rows) -> bool:
    """첫 열이 글자(항목 이름)면 첫 열을 행 머리글로 본다: 본문 행의 60% 이상에서 첫 칸이 숫자가 아닌 글자일 때.
    (나머지 열이 숫자인지는 보지 않는다. '이름 | 설명' 같은 글자뿐인 표도 첫 열이 항목 이름이기 때문)"""
    body = rows[1:]
    if not body or len(rows[0]) < 2:
        return False
    first_col_text = sum(1 for r in body if r and r[0] and to_number(r[0]) is None)
    return first_col_text >= len(body) * 0.6


def summarize(rows: list[list[str]], caption: str = "", page_title: str = "") -> dict:
    """page_title: 표 캡션이 없을 때 대신 쓸 쪽 제목. ('표 1: 제목 없는 표'만으로는 어떤 표인지 알 수 없다)
    쪽 제목이 없거나 'N쪽'처럼 만든 이름이면 '제목 없는 표'로 둔다."""
    header, body = rows[0], rows[1:]
    n_rows, n_cols = len(body), len(header)
    row_head = has_row_header(rows)
    # "표 1. 제목" → "제목" (번호는 화면에서 따로 붙임)
    fallback = "" if re.fullmatch(r"\d+쪽", page_title.strip()) else page_title.strip()
    title = re.sub(r"^\s*(표|Table)\s*\d+\s*[.:)]?\s*", "", caption, flags=re.I) or fallback or "제목 없는 표"

    parts = [f"{n_rows}행 {n_cols}열 표입니다."]
    parts.append("열 머리글은 " + ", ".join(h or "(빈칸)" for h in header) + "입니다.")
    if row_head:
        names = [r[0] if r else "" for r in body]
        shown = ", ".join(names[:6]) + (f" 외 {len(names) - 6}개" if len(names) > 6 else "")
        parts.append(f"행 항목은 {shown}입니다.")

    # 숫자 열마다 가장 큰 값 / 작은 값
    # 행 번호는 enumerate 로 들고 다닌다. (body.index 로 찾으면 내용이 똑같은 행이 둘일 때 앞 행 번호가 나온다)
    # 행을 가리키는 말: 행 머리글이 있으면 그 이름('3분반이'), 첫 열이 x·연도 같은 열쇠 열이면 그 값('x가 3일 때'),
    # 둘 다 아니면 차례('2번째 행이')
    key_col = not row_head and _is_key_column(rows)

    def who(x) -> str:
        if key_col:
            return f"{josa(header[0], '이가')} {x[2][0]}일 때"
        return josa(x[2][0] if row_head else f"{x[1]}번째 행", "이가")

    highlights = []
    for c in range(1 if row_head or key_col else 0, n_cols):
        vals = [(to_number(r[c]), i, r) for i, r in enumerate(body, 1) if c < len(r)]
        vals = [x for x in vals if x[0] is not None]
        if len(vals) < 2 or len(vals) < n_rows * 0.6:
            continue
        hi = max(vals, key=lambda x: x[0])
        lo = min(vals, key=lambda x: x[0])
        highlights.append(f"{josa(header[c], '은는')} {who(hi)} {josa(hi[2][c], '으로')} 가장 크고, "
                          f"{who(lo)} {josa(lo[2][c], '으로')} 가장 작습니다.")
    parts += highlights[:3]

    # 한 줄씩 읽기 문장
    sentences = []
    for i, r in enumerate(body, 1):
        if row_head:
            cells = [f"{header[c]} {r[c]}" for c in range(1, min(len(r), n_cols)) if r[c]]
            sentences.append(f"{r[0] if r else ''}: " + ", ".join(cells))
        elif key_col and r:
            cells = [f"{header[c]} {r[c]}" for c in range(1, min(len(r), n_cols)) if r[c]]
            sentences.append(f"{header[0]} {r[0]}: " + ", ".join(cells))
        else:
            cells = [f"{header[c]} {r[c]}" for c in range(min(len(r), n_cols)) if r[c]]
            sentences.append(f"{i}번째 행: " + ", ".join(cells))

    return {
        "title": title,
        "summary": " ".join(parts),
        "row_header": row_head,
        "is_large": n_rows >= 6 or n_cols >= 5,
        "sentences": sentences,
    }


def row_sentences(rows: list[list[str]]) -> list[str]:
    """첫 칸이 행 머리글인 표(그래프에서 읽은 값 표)를 행마다 한 문장으로. '2022: 상승률(%) 5.1'
    스크린리더로 칸을 하나씩 옮기지 않고 행 단위로 이어 들을 수 있게 한다. 빈 머리글은 '(빈칸)'으로 읽는다."""
    if len(rows) < 2:
        return []
    header = rows[0]
    out = []
    for r in rows[1:]:
        name = (r[0] if r else "") or "(빈칸)"
        cells = [f"{(header[c] if c < len(header) else '') or '(빈칸)'} {r[c]}" for c in range(1, len(r)) if r[c]]
        out.append(f"{name}: {', '.join(cells)}" if cells else name)
    return out
