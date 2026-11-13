"""AI 설명의 숫자 검사: 원본(쪽 글 + 그림 속 글자)에 없는 숫자는 '확인 필요'.

시각장애 사용자는 AI가 틀려도 스스로 알아채기 어렵다. 그래서 근거 없는 숫자를 표시한다.
AI의 말을 그대로 믿지 않고, 값 표의 출처와 '설명 글 ↔ 값 표'가 서로 맞는지도 규칙으로 확인한다.
"""
import re

NUM = re.compile(r"\d+(?:[.,]\d+)*")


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


def check_data_source(claimed: str | None, rows: list[list[str]], *sources: str) -> str:
    """AI가 말한 '값을 얻은 방법'을 그대로 믿지 않고 코드가 다시 정한다.

    - "label": 값 표의 숫자가 모두 원본(쪽 글, 그림 속 글자)에 있다. → 원본으로 확인한 값
    - "estimate": 숫자가 하나라도 원본에 없다. AI가 "그림에 적혀 있었다"고 해도 확인하지 못했으면 이쪽.
    - "none": 값 표에 숫자가 없다.
    """
    nums = [n for c in _value_cells(rows) for n in NUM.findall(c)]
    if not nums:
        return "none"
    if claimed == "label" and not unsupported_numbers(" ".join(nums), *sources):
        return "label"
    return "estimate"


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
            out.append(f"설명에서 '{named[0]}'을(를) 가장 {word} 값처럼 말했지만, "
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
