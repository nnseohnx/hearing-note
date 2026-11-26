"""변환 결과를 '파일 하나짜리 접근성 HTML'로 만든다. (내려받기용)

인터넷이나 서버 없이도 열리도록 CSS와 JS를 HTML 안에 넣는다.
화면(frontend)과 같은 구조를 쓴다: h1(문서) → h2(쪽) → h3(표·그림·수식), caption, th scope, details.
"""
import pathlib
import re
import time

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..config import APP_DIR

# 내려받기용 결과 HTML을 남겨 두는 시간. 결과에는 강의자료의 글과 그림이 들어 있어서 오래 남기지 않는다.
# (원본 PDF는 변환이 끝나면 바로 지운다. 결과는 '내려받기' 단추를 누를 시간만큼만 남긴다)
KEEP_RESULT_SECONDS = 24 * 60 * 60


RESULT_NAME = re.compile(r"[0-9a-f]{10}\.html")   # 결과 HTML 이름: 결과 번호(job) 10자 + .html (routers/convert.py 의 JOB)


def remove_old_results(folder: pathlib.Path, keep_seconds: float = KEEP_RESULT_SECONDS) -> int:
    """folder 안의 결과 HTML 중 keep_seconds 보다 오래된 것을 지운다 → 지운 개수.
    결과 번호 이름(RESULT_NAME)인 파일만 지운다. (HEARING_NOTE_OUTPUT_DIR 를 다른 폴더로 바꿨을 때 남의 파일을 지우지 않게)
    지우지 못한 파일(다른 프로그램이 열어 둔 것 등)은 건너뛰고 다음에 다시 지운다. (변환을 멈추지 않는다)"""
    limit, removed = time.time() - keep_seconds, 0
    for path in folder.glob("*.html"):
        if not RESULT_NAME.fullmatch(path.name):
            continue
        try:
            if path.stat().st_mtime < limit:
                path.unlink()
                removed += 1
        except OSError:
            continue
    return removed

_env = Environment(loader=FileSystemLoader(APP_DIR / "templates"),
                   autoescape=select_autoescape(["html"]))


def page_ranges(pages: list[int]) -> str:
    """[1, 2, 3, 7] → "1~3쪽, 7쪽". (화면 frontend/src/utils/text.ts 의 pageRanges 와 같은 규칙)"""
    parts, start = [], None
    for i, n in enumerate(pages):
        if start is None:
            start = n
        if i + 1 == len(pages) or pages[i + 1] != n + 1:
            parts.append(f"{start}쪽" if start == n else f"{start}~{n}쪽")
            start = None
    return ", ".join(parts)


_env.filters["page_ranges"] = page_ranges


def _pages_with(result: dict, level: str) -> list[int]:
    """그 단계(error·check)의 알림이 있는 쪽 번호. 맨 위에 '처리하지 못한 곳'으로 모아 알린다."""
    return [p["number"] for p in result.get("pages", [])
            if any(n["level"] == level for n in p.get("notices", []))]


def _check_targets(result: dict) -> list[dict]:
    """결과 맨 위 '확인 필요' 요약의 링크들(href, label). 쪽 순서대로.

    쪽 알림(check), 그림(warn·checks), 수식(규칙에 없는 기호·변환 실패·고르지 못한 뜻), 장식 그림(warn)을 모두 센다.
    그림·수식은 제목(h3)으로, 쪽 알림은 쪽 제목(h2)으로, 장식 그림은 쪽 끝 장식 목록의 그 항목(id d번호)으로 간다.
    (화면 frontend/src/utils/checks.ts 의 checkTargets 와 같은 규칙)
    """
    targets = []
    for p in result.get("pages", []):
        n = p["number"]
        if any(x["level"] == "check" for x in p.get("notices", [])):
            targets.append({"href": f"#p{n}", "label": f"{n}쪽"})
        for f in p.get("figures", []):
            if f.get("warn") or f.get("checks"):
                targets.append({"href": f"#f{f['no']}", "label": f"{n}쪽 그림 {f['no']}"})
        for m in p.get("formulas", []):
            unsure = any(not (c.get("chosen_by") == "context" and c.get("chosen") is not None)
                         for c in m.get("choices") or [])
            if m.get("unknown") or not m.get("ok", True) or unsure:
                targets.append({"href": f"#m{m['no']}", "label": f"{n}쪽 수식 {m['no']}"})
        for d in p.get("decorations") or []:
            if d.get("warn"):
                targets.append({"href": f"#d{d['no']}", "label": f"{n}쪽 장식 그림 {d['no']}"})
    return targets


def render(result: dict, provider: str) -> str:
    css = (APP_DIR / "static" / "style.css").read_text(encoding="utf-8")
    js = (APP_DIR / "static" / "app.js").read_text(encoding="utf-8")
    return _env.get_template("result.html").render(r=result, provider=provider,
                                                   error_pages=_pages_with(result, "error"),
                                                   check_targets=_check_targets(result),
                                                   inline_css=css, inline_js=js)
