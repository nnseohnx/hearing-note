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


def has_row_header(rows) -> bool:
    """첫 열이 글자(항목 이름)면 첫 열을 행 머리글로 본다: 본문 행의 60% 이상에서 첫 칸이 숫자가 아닌 글자일 때.
    (나머지 열이 숫자인지는 보지 않는다. '이름 | 설명' 같은 글자뿐인 표도 첫 열이 항목 이름이기 때문)"""
    body = rows[1:]
    if not body or len(rows[0]) < 2:
        return False
    first_col_text = sum(1 for r in body if r and r[0] and to_number(r[0]) is None)
    return first_col_text >= len(body) * 0.6


def summarize(rows: list[list[str]], caption: str = "") -> dict:
    header, body = rows[0], rows[1:]
    n_rows, n_cols = len(body), len(header)
    row_head = has_row_header(rows)
    # "표 1. 제목" → "제목" (번호는 화면에서 따로 붙임)
    title = re.sub(r"^\s*(표|Table)\s*\d+\s*[.:)]?\s*", "", caption, flags=re.I) or "제목 없는 표"

    parts = [f"{n_rows}행 {n_cols}열 표입니다."]
    parts.append("열 머리글은 " + ", ".join(h or "(빈칸)" for h in header) + "입니다.")
    if row_head:
        names = [r[0] if r else "" for r in body]
        shown = ", ".join(names[:6]) + (f" 외 {len(names) - 6}개" if len(names) > 6 else "")
        parts.append(f"행 항목은 {shown}입니다.")

    # 숫자 열마다 가장 큰 값 / 작은 값
    # 행 번호는 enumerate 로 들고 다닌다. (body.index 로 찾으면 내용이 똑같은 행이 둘일 때 앞 행 번호가 나온다)
    highlights = []
    for c in range(1 if row_head else 0, n_cols):
        vals = [(to_number(r[c]), i, r) for i, r in enumerate(body, 1) if c < len(r)]
        vals = [x for x in vals if x[0] is not None]
        if len(vals) < 2 or len(vals) < n_rows * 0.6:
            continue
        hi = max(vals, key=lambda x: x[0])
        lo = min(vals, key=lambda x: x[0])
        label = lambda x: x[2][0] if row_head else f"{x[1]}번째 행"
        highlights.append(f"{header[c]}은(는) {label(hi)}이(가) {hi[2][c]}(으)로 가장 크고, "
                          f"{label(lo)}이(가) {lo[2][c]}(으)로 가장 작습니다.")
    parts += highlights[:3]

    # 한 줄씩 읽기 문장
    sentences = []
    for i, r in enumerate(body, 1):
        if row_head:
            cells = [f"{header[c]} {r[c]}" for c in range(1, min(len(r), n_cols)) if r[c]]
            sentences.append(f"{r[0] if r else ''}: " + ", ".join(cells))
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
