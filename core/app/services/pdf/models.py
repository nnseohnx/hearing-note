"""PDF에서 뽑은 결과를 담는 모양: 쪽(Page)과 그 안의 표·그림·수식.

전체 흐름과 판단 규칙은 pdf_extract.py 맨 위 설명에 있다.
"""
from dataclasses import dataclass, field


@dataclass
class Table:
    rows: list[list[str]]
    caption: str = ""


@dataclass
class Figure:
    png: bytes
    bbox: tuple
    inner_text: list[str] = field(default_factory=list)  # 그림 영역 안의 글자 (축, 범례, 숫자)
    caption: str = ""
    kind: str = "image"   # image | vector
    # 잘라 낸 원본 이미지의 지문(get_image_info 의 digest, 16진수). 같은 사진 위에 화살표·강조 상자를 더해
    # 잘라 낸 그림이 달라져도 이 값은 같다. 도형으로 그린 그림은 빈 글자.
    source_digest: str = ""


@dataclass
class Formula:
    latex: str         # 찾은 수식 원문 (LaTeX 또는 x² 같은 글자)
    source: str        # 수식이 들어 있던 줄 전체
    bbox: tuple = ()
    label: str = ""    # 수식 바로 위에 적힌 짧은 이름 ('버블 정렬의 비교 횟수'). 없으면 빈 글자 (_formula_labels)


@dataclass
class Page:
    number: int
    title: str
    text: str
    tables: list[Table] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    formulas: list[Formula] = field(default_factory=list)
    filtered: dict[str, set[str]] = field(default_factory=dict)   # 규칙으로 거른 그림: 이유 → 그림 열쇠 모음
    errors: list[str] = field(default_factory=list)          # 오류가 나서 이 쪽에서 찾지 못한 것
    fragments: list[str] = field(default_factory=list)       # 읽지 않은 수식 조각 (원문)
    unsure_bullet: list[str] = field(default_factory=list)   # 줄 앞 '-'·'√'를 기호로 읽었지만 글머리표일 수도 있는 줄
    broken_glyphs: list[str] = field(default_factory=list)   # 글꼴 글자표가 잘못되어 깨져 뽑힌 글자 덩이 (예: '𝑉𝑉𝑉')
