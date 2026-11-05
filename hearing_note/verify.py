"""AI 설명의 숫자 검사: 원본(쪽 글 + 그림 속 글자)에 없는 숫자는 '확인 필요'.  [담당: 송은아]

시각장애 사용자는 AI가 틀려도 스스로 알아채기 어렵다. 그래서 근거 없는 숫자를 표시한다.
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
