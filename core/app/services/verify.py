"""AI 설명의 숫자 검사: 원본(쪽 글 + 그림 속 글자 + AI에게 준 앞뒤 쪽 글)에 없는 숫자는 '확인 필요'.
AI가 든 근거 문장도 원본에 실제로 있는지 찾아본다.

시각장애 사용자는 AI가 틀려도 스스로 알아채기 어렵다. 그래서 근거 없는 숫자를 표시한다.
AI의 말을 그대로 믿지 않고, 값 표의 출처와 '설명 글 ↔ 값 표'가 서로 맞는지도 규칙으로 확인한다.
"""
import re
import unicodedata

NUM = re.compile(r"\d+(?:[.,]\d+)*")
MIN_EVIDENCE = 4     # 근거 문장의 최소 길이 (띄어쓰기 빼고). "매출" 같은 낱말 하나는 어디에나 있어서 근거가 되지 못한다
MAX_EVIDENCE = 300   # 근거 문장의 최대 길이 (띄어쓰기 빼고). 쪽 글을 통째로 옮기면 무엇이든 '원본에 있는 것'이 되기 때문


def _squeeze(text: str) -> str:
    """띄어쓰기·줄바꿈·따옴표를 빼고, 수학용 글자(𝐴)를 보통 글자로 맞춘다. (PDF에서 뽑은 글과 옮겨 적은 문장을 견주려고)"""
    return re.sub(r"[\s\"'“”‘’]+", "", unicodedata.normalize("NFKC", text))


def checked_evidence(evidence: list[str], *sources: str) -> tuple[list[str], int]:
    """AI가 '근거로 옮겨 적었다'는 문장을 원본(AI에게 준 글)에서 실제로 찾아본다 → (찾은 문장들, 찾지 못해 뺀 개수).

    원본에 없는 문장을 근거라고 보여 주면, 학생은 설명이 원본에 있다고 믿게 된다. 그래서 찾지 못한 문장은 빼고 개수를 알린다.
    띄어쓰기·따옴표 차이는 같은 것으로 본다. 너무 짧은 것(네 글자 미만)과 너무 긴 것(300자 넘게)은 근거로 치지 않는다.
    원본은 하나씩 따로 본다. (강의 제목 끝과 쪽 글 앞을 이어 붙인 문장처럼, 원본 둘에 걸친 것은 근거가 아니다)"""
    srcs = [_squeeze(s) for s in sources if s]
    kept, dropped = [], 0
    for e in evidence:
        quote = _squeeze(str(e))
        if MIN_EVIDENCE <= len(quote) <= MAX_EVIDENCE and any(quote in s for s in srcs):
            kept.append(str(e).strip())
        elif quote:   # 빈 줄은 근거도 아니고 '찾지 못한 근거'도 아니다
            dropped += 1
    return kept, dropped


def _norm(n: str) -> str:
    n = n.replace(",", "")
    return n.rstrip("0").rstrip(".") if "." in n else n


def unsupported_numbers(description: str, *sources: str) -> list[str]:
    src = {_norm(n) for s in sources for n in NUM.findall(s)}
    out = []
    for n in NUM.findall(description):
        if _norm(n) not in src and n not in out:
            out.append(n)
    return out


def _value_cells(rows: list[list[str]]) -> list[str]:
    """값 표에서 머리글 행과 첫 열(항목 이름)을 뺀 '값' 칸들."""
    return [c for row in rows[1:] for c in row[1:]]


def _table_numbers(rows: list[list[str]]) -> list[str]:
    """값 표에서 머리글 행만 뺀 모든 칸(첫 열 = 가로축 값·항목 이름 포함)의 숫자."""
    return [n for row in rows[1:] for c in row for n in NUM.findall(c)]


def overused_numbers(rows: list[list[str]], *sources: str) -> list[str]:
    """값 표에 원본보다 더 여러 번 나오는 숫자. 원본은 하나씩 따로 세어 가장 많이 나온 횟수를 쓴다.
    (쪽 글과 그림 속 글자는 같은 글자를 두 번 담고 있어서 더하면 안 된다)

    다른 칸의 숫자를 가져다 쓰면 숫자 하나하나는 원본에 있어서 '원본에 없는 숫자' 검사로는 잡히지 않는다.
    예) 꺾은선그래프의 가로축(1천·2천…)을 '선형 탐색' 선의 값 2·4·8로 잘못 옮기면, 4는 원본에 한 번인데 값 표에는 두 번 나온다."""
    have: dict[str, int] = {}
    for s in sources:
        counts: dict[str, int] = {}
        for n in NUM.findall(s or ""):
            counts[_norm(n)] = counts.get(_norm(n), 0) + 1
        for k, v in counts.items():
            have[k] = max(have.get(k, 0), v)
    used: dict[str, int] = {}
    shown: dict[str, str] = {}
    for n in _table_numbers(rows):
        used[_norm(n)] = used.get(_norm(n), 0) + 1
        shown.setdefault(_norm(n), n)
    return [shown[k] for k, v in used.items() if v > have.get(k, 0) and have.get(k, 0) > 0]


def check_data_source(claimed: str | None, rows: list[list[str]], *sources: str) -> str:
    """AI가 말한 '값을 얻은 방법'을 그대로 믿지 않고 코드가 다시 정한다.

    - "label": 값 표의 숫자가 모두 원본(쪽 글, 그림 속 글자)에 있고, 원본보다 여러 번 쓰인 숫자가 없다. → 원본으로 확인한 값
      첫 열(가로축 값·항목 이름)의 숫자도 본다. (가로축을 다른 선의 값으로 잘못 옮긴 표가 '확인함'으로 나가지 않게)
    - "estimate": 위를 하나라도 못 지킨다. AI가 "그림에 적혀 있었다"고 해도 확인하지 못했으면 이쪽.
    - "none": 값 칸(첫 열 빼고)에 숫자가 없다.
    """
    if not [n for c in _value_cells(rows) for n in NUM.findall(c)]:
        return "none"
    nums = _table_numbers(rows)
    if claimed == "label" and not unsupported_numbers(" ".join(nums), *sources) and not overused_numbers(rows, *sources):
        return "label"
    return "estimate"


ABOUT = re.compile(r"^\s*약\s*")


_UNIT_TAIL = re.compile(r"[%A-Za-z가-힣]{0,3}$")   # 숫자 뒤에 붙는 단위: 52%, 40명, 170cm
_COLOR_LINE = re.compile(r"^\S*색 글자:")             # pdf_extract 가 색깔별로 모은 값 글자 ('파란색 글자: 0 · 1 · 4')


def _value_label_text(lines: list[str]) -> str:
    """그림 속 글자 중 '값을 적은 글자'로 볼 수 있는 줄만 모은다.

    숫자(단위 포함)만 있는 줄('20', '40%', '0 20 40 60', '0 · 1 · 2')은 눈금일 수 있어 뺀다. 막대 하나에 적힌 값('37')처럼
    눈금이 아닌 줄도 함께 빠지지만, 놓치는 쪽(어림값으로 남김)이 어림값을 '확인함'으로 바꾸는 쪽보다 안전하다.
    이름과 함께 적힌 줄('전공 필수 52%')과 색깔별로 모은 값 글자 줄은 값 글자로 본다."""
    out = []
    for line in lines:
        body = line.strip()
        if _COLOR_LINE.match(body):
            out.append(body.split(":", 1)[1])
            continue
        tokens = [t for t in re.split(r"[\s·]+", body) if t]
        if tokens and all(NUM.fullmatch(_UNIT_TAIL.sub("", t)) for t in tokens):
            continue
        out.append(body)
    return " ".join(out)


# AI가 설명에서 스스로 값이 불확실하다고 한 말. 값을 가리키는 말 가까이에 있을 때만 본다.
#   잡는 것: '소수점 아래 자리는 확인이 필요합니다', '2025년 값은 끝이 잘려 2만 보입니다', '눈금이 흐릿해 읽기 어렵습니다'
#   잡지 않는 것: 'y축이 0에서 시작하지 않고 잘린 축이라 차이가 과장되어 보입니다'(그래프 모양 설명),
#                 '원본과 대조해 보면 일치합니다', '확인이 필요하지 않습니다'(부정)
_VALUE_WORD = r"(?:값|숫자|수치|눈금|소수|자리)"   # 맨 숫자는 넣지 않는다 ('y축이 0에서 시작하지 않고 잘린 축')
_UNSURE_WORD = r"(?:잘려|잘린|흐릿|불분명|읽기\s*어렵|정확하지\s*않|확인(?:이|을)?\s*필요(?!\s*하지))"
DOUBT = re.compile(rf"{_VALUE_WORD}[^.!?\n]{{0,25}}{_UNSURE_WORD}|{_UNSURE_WORD}[^.!?\n]{{0,15}}{_VALUE_WORD}")
DOUBT_CHECK = ("AI의 설명에 값을 확실히 읽지 못했다는 말이 있어서, 값 표도 원본으로 확인한 값으로 보지 않았습니다. "
               "원본 그림과 대조해 주세요.")


def doubts_values(said: str) -> bool:
    """AI 설명(요약·자세한 설명)이 값에 대해 스스로 의심을 말했는지. (달라진 점 설명은 보지 않는다:
    '앞 그림에서 2020년 이후가 잘린 모습'처럼 그림이 바뀐 모양을 말할 뿐이다)"""
    return bool(DOUBT.search(said or ""))


def confirm_printed_values(source: str, rows: list[list[str]], inner_text: list[str],
                           said: str = "") -> tuple[str, list[list[str]]]:
    """그림에 적힌 숫자를 옮긴 값 표는 AI가 '어림'이라고 해도 '원본으로 확인함'(label)으로 보고 '약'을 뗀다.
    단, AI가 설명(said)에서 스스로 '확인 필요'라고 한 그림은 확인함으로 올리지 않고, 확인함(label)이었어도 어림값(estimate)으로 내린다.
    (경제학원론 1쪽: 설명은 '2025년 값은 확인이 필요합니다', 값 표 제목은 '원본 글자로 확인함'이라 서로 다른 말을 했다)

    AI는 일부 값에만 '약'을 붙이곤 한다(그림에 0·1·4·9가 적혀 있는데 '약 0, 약 1, 약 4, 9'). 정확한 값을 어림값처럼 보여 주면
    학생이 믿지 못하므로, 코드가 다시 본다. 확인했다고 보는 조건(모두 맞아야 함):
      - 값 표의 숫자(첫 열 포함)가 모두 이 그림 속 글자에 있다 (쪽 글이 아니라 그림 자체의 글자)
      - 그림 속 글자보다 여러 번 쓰인 숫자가 없다 (다른 칸의 숫자를 옮기지 않았다)
      - 값 칸의 숫자가 모두 '값을 적은 글자' 줄에 있다 (_value_label_text). 숫자만 있는 줄은 눈금일 수 있어 세지 않는다.
        막대 높이를 눈금으로 어림한 '약 20'이 눈금 '20'과 우연히 같다고 '확인함'이 되면, 학생은 어림값을 정확한 값으로 믿는다
    이미 확인한 표(label)는 '약'만 뗀다. 숫자가 없는 표(none)와 글자 없는 이미지(image)는 건드리지 않는다."""
    if source not in ("label", "estimate"):
        return source, rows
    if doubts_values(said):
        return "estimate", rows
    text = " ".join(inner_text)
    if source == "estimate":
        values = [_norm(n) for c in _value_cells(rows) for n in NUM.findall(c)]
        printed = (values and text and not unsupported_numbers(" ".join(_table_numbers(rows)), text)
                   and not overused_numbers(rows, text)
                   and not unsupported_numbers(" ".join(values), _value_label_text(inner_text)))
        if not printed:
            return source, rows
    return "label", [row[:1] + [ABOUT.sub("", c) for c in row[1:]] for row in rows]


MAX_WORDS = ("가장 크", "가장 많", "가장 높", "최댓값", "최고")
MIN_WORDS = ("가장 작", "가장 적", "가장 낮", "최솟값", "최저")


def _single_series(rows: list[list[str]]) -> dict[str, float]:
    """'항목 | 값' 두 칸짜리 표만 {항목: 값}으로 바꾼다. 아니면 빈 dict (검사하지 않음)."""
    out = {}
    for row in rows[1:]:
        if len(row) != 2 or not row[0].strip():
            return {}
        nums = NUM.findall(row[1])
        if len(nums) != 1:
            return {}
        out[row[0].strip()] = float(nums[0].replace(",", ""))
    return out if len(out) >= 2 else {}


def _extreme_mismatch(text: str, values: dict[str, float], words: tuple, biggest: bool) -> list[str]:
    best = max(values.values()) if biggest else min(values.values())
    winners = [k for k, v in values.items() if v == best]
    if len(winners) != 1:   # 같은 값이 여럿이면 판단하지 않는다
        return []
    word = "큰" if biggest else "작은"
    out = []
    for sentence in re.split(r"[.!?\n]", text):
        if not any(w in sentence for w in words):
            continue
        named = [k for k in values if k in sentence]
        if named and winners[0] not in named:
            out.append(f"설명에서 '{named[0]}' 항목을 가장 {word} 값처럼 말했지만, "
                       f"값 표에서 가장 {word} 항목은 '{winners[0]}'입니다.")
    return out


def consistency_checks(kind: str, text: str, rows: list[list[str]]) -> list[str]:
    """설명 글과 값 표가 서로 맞는지 규칙으로 검사한다. 맞지 않는 점을 한국어 문장으로 돌려준다."""
    out = []
    values = _single_series(rows)
    if values:
        out += _extreme_mismatch(text, values, MAX_WORDS, biggest=True)
        out += _extreme_mismatch(text, values, MIN_WORDS, biggest=False)
        # 원그래프인데 값이 %라면 합이 100에 가까워야 한다. (반올림 때문에 ±2까지 허용)
        if "원" in kind and any("%" in c for c in _value_cells(rows)):
            total = sum(values.values())
            if abs(total - 100) > 2:
                out.append(f"원그래프 값의 합이 {total:g}%로, 100%와 차이가 큽니다.")
    return out
