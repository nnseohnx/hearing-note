"""변환 결과를 '파일 하나짜리 접근성 HTML'로 만든다. (내려받기용)

인터넷이나 서버 없이도 열리도록 CSS와 JS를 HTML 안에 넣는다.
화면(frontend)과 같은 구조를 쓴다: h1(문서) → h2(쪽) → h3(표·그림·수식), caption, th scope, details.
"""
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..config import APP_DIR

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


def render(result: dict, provider: str) -> str:
    css = (APP_DIR / "static" / "style.css").read_text(encoding="utf-8")
    js = (APP_DIR / "static" / "app.js").read_text(encoding="utf-8")
    return _env.get_template("result.html").render(r=result, provider=provider,
                                                   error_pages=_pages_with(result, "error"),
                                                   check_pages=_pages_with(result, "check"),
                                                   inline_css=css, inline_js=js)
