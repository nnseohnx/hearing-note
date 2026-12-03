"""영역(사각형) 사이의 거리·겹침 계산, 가까운 도형 묶기, 도형 색 꺼내기. 표·그림·범례 찾기가 함께 쓴다.

전체 흐름과 판단 규칙은 pdf_extract.py 맨 위 설명에 있다.
"""
from collections import defaultdict
import pymupdf
from .common import CELL_GAP, NEAR


GRID_CELL = 24         # 도형 묶기에서 가까운 도형만 찾으려고 쪽을 나누는 격자 칸 크기 (pt). 결과에는 영향이 없다


def _overlaps(a, b, ratio=0.5) -> bool:
    inter = a & b
    if inter.is_empty:
        return False
    return inter.get_area() > ratio * min(a.get_area(), b.get_area())


def _clusters(boxes: list[tuple], window, tol: float = NEAR) -> list[tuple[tuple, list[int]]]:
    """네모들을 PyMuPDF cluster_drawings()와 같은 규칙으로 묶는다. → [(묶음 영역 (x0, y0, x1, y1), 들어간 네모 번호들)]

    규칙: 아래(y1)·왼쪽(x0)이 가장 앞인 남은 네모에서 시작해, 묶음 영역에서 tol 안에 들어오는 네모를 넣고 영역을 넓히기를
    더 넣을 것이 없을 때까지 되풀이한다. 영역이 넓어지면 닿는 네모는 늘기만 하므로, 넣는 순서와 관계없이 묶음은 같다.
    PyMuPDF는 이것을 할 때마다 남은 네모 전체를 훑어서(떨어진 점 4천 개면 수천만 번) 수십 초 걸린다.
    여기서는 쪽을 GRID_CELL 격자로 나눠 묶음 영역 근처 칸의 네모만 본다.
    window(쪽 영역 등) 밖으로 나간 네모는 가장자리 칸에 넣는다. (아주 큰 도형도 칸 수가 한정되게. 결과는 같다)
    """
    gx0, gy0 = int(window.x0 // GRID_CELL) - 1, int(window.y0 // GRID_CELL) - 1
    gx1, gy1 = int(window.x1 // GRID_CELL) + 1, int(window.y1 // GRID_CELL) + 1

    def cells(x0, y0, x1, y1):
        cx0, cx1 = (min(max(int(v // GRID_CELL), gx0), gx1) for v in (x0, x1))
        cy0, cy1 = (min(max(int(v // GRID_CELL), gy0), gy1) for v in (y0, y1))
        return ((cx, cy) for cx in range(cx0, cx1 + 1) for cy in range(cy0, cy1 + 1))

    order = sorted(range(len(boxes)), key=lambda i: (boxes[i][3], boxes[i][0]))
    grid = defaultdict(list)
    for i, b in enumerate(boxes):
        for c in cells(*b):
            grid[c].append(i)
    alive = [True] * len(boxes)
    out = []
    for s in order:
        if not alive[s]:
            continue
        alive[s] = False
        x0, y0, x1, y1 = boxes[s]
        members, grew = [s], True
        while grew:   # 영역 근처 칸을 한 번 다 볼 동안 아무것도 넣지 않았으면 끝
            grew = False
            for c in cells(x0 - tol, y0 - tol, x1 + tol, y1 + tol):
                for j in grid.get(c, ()):
                    if not alive[j]:
                        continue
                    a = boxes[j]
                    if a[2] < x0 - tol or a[0] > x1 + tol or a[3] < y0 - tol or a[1] > y1 + tol:
                        continue   # PyMuPDF are_neighbors 와 같은 비교
                    alive[j] = False
                    members.append(j)
                    x0, y0, x1, y1 = min(x0, a[0]), min(y0, a[1]), max(x1, a[2]), max(y1, a[3])
                    grew = True
        out.append(((x0, y0, x1, y1), members))
    return out


def _inside(drawings, rect, pad=3.0) -> list[dict]:
    box = rect + (-pad, -pad, pad, pad)
    return [d for d in drawings if box.contains(pymupdf.Rect(d["rect"]))]


def _touching(a, b) -> bool:
    """두 네모(x0, y0, x1, y1)가 옆이나 위아래로 맞붙어 있는지. (틈은 CELL_GAP까지, 맞닿은 변이 짧은 쪽 길이의 절반 이상)"""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    side = ((abs(ax1 - bx0) <= CELL_GAP or abs(bx1 - ax0) <= CELL_GAP)
            and min(ay1, by1) - max(ay0, by0) > 0.5 * min(ay1 - ay0, by1 - by0))
    stacked = ((abs(ay1 - by0) <= CELL_GAP or abs(by1 - ay0) <= CELL_GAP)
               and min(ax1, bx1) - max(ax0, bx0) > 0.5 * min(ax1 - ax0, bx1 - bx0))
    return side or stacked


def _nearest(lines: list[float], v: float) -> int:
    """v 에 가장 가까운 칸 경계의 번호."""
    return min(range(len(lines)), key=lambda i: abs(lines[i] - v))


def _color(c) -> tuple | None:
    return tuple(round(v, 2) for v in c) if c else None


def _gap(a, b) -> float:
    """두 영역 사이의 거리 (겹치면 0)."""
    dx = max(b.x0 - a.x1, a.x0 - b.x1, 0)
    dy = max(b.y0 - a.y1, a.y0 - b.y1, 0)
    return (dx * dx + dy * dy) ** 0.5


def _iou(a, b) -> float:
    """두 영역이 얼마나 같은 자리인지 (겹친 넓이 / 합친 넓이)."""
    inter = (a & b).get_area()
    return inter / ((a | b).get_area() or 1)
