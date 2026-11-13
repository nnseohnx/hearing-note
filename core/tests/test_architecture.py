"""Core 코드 구조 규칙 시험.

사람이 기억해서 지키는 규칙은 바쁠 때 깨진다. 그래서 규칙을 시험으로 만들어 두고,
어기면 `poetry run pytest`가 실패해서 커밋 전에 알게 한다.
규칙이 바뀌면 이 시험도 같이 고친다(.claude/rules/coding.md 1절).
"""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def _python_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*.py") if "__pycache__" not in p.parts)


def _imported_modules(path: Path) -> set[str]:
    """그 파일이 불러오는 모듈 이름들 (from . import x 같은 상대 경로는 '.' 을 붙여 둔다)"""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add("." * node.level + (node.module or ""))
    return names


def _broken(files: list[Path], is_bad) -> list[str]:
    return [f"{p.relative_to(APP.parent).as_posix()}: {m}"
            for p in files for m in sorted(_imported_modules(p)) if is_bad(m)]


def _top(module: str) -> str:
    return module.lstrip(".").split(".")[0]


def test_services_do_not_depend_on_web_framework():
    """services/ 는 웹 프레임워크와 무관한 순수 파이썬 함수여야 한다. 주소는 routers/, 응답 모양은 schemas/에 둔다."""
    bad = _broken(_python_files(APP / "services"), lambda m: _top(m) in {"fastapi", "starlette"})
    assert not bad, "services/ 에서 fastapi를 불러오면 안 됩니다:\n" + "\n".join(bad)


def test_services_do_not_import_routers():
    """의존 방향은 routers → services 한쪽뿐이다. 반대로 부르면 순환 import가 생긴다."""
    bad = _broken(_python_files(APP / "services"), lambda m: "routers" in m.split("."))
    assert not bad, "services/ 가 routers/ 를 부르면 안 됩니다:\n" + "\n".join(bad)


def test_no_banned_libraries():
    """HTTP 호출은 httpx, 그림 설명은 anthropic SDK만 쓴다. Flask는 더 이상 쓰지 않는다."""
    banned = {
        "requests": "HTTP 호출은 httpx를 쓰세요",
        "flask": "Flask는 쓰지 않습니다(FastAPI로 옮김)",
        "openai": "AI 호출은 anthropic SDK만 씁니다",
        "google": "AI 호출은 anthropic SDK만 씁니다",
    }
    bad = [f"{line}  → {banned[line.rsplit(': ', 1)[1].lstrip('.').split('.')[0]]}"
           for line in _broken(_python_files(APP), lambda m: not m.startswith(".") and _top(m) in banned)]
    assert not bad, "쓰지 않기로 한 라이브러리를 불러옵니다:\n" + "\n".join(bad)


def _text_io_without_encoding(path: Path) -> list[str]:
    """encoding= 없이 글(텍스트)로 파일을 여는 곳. Windows는 기본 인코딩이 cp949라 한글이 깨진다."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        keywords = {k.arg for k in node.keywords}
        if "encoding" in keywords:
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == "open":
            mode = node.args[1] if len(node.args) > 1 else next(
                (k.value for k in node.keywords if k.arg == "mode"), None)
            is_binary = isinstance(mode, ast.Constant) and "b" in str(mode.value)
            if not is_binary:
                found.append(f"{path.relative_to(APP.parent).as_posix()}:{node.lineno} open()")
        elif isinstance(func, ast.Attribute) and func.attr in {"read_text", "write_text"}:
            found.append(f"{path.relative_to(APP.parent).as_posix()}:{node.lineno} .{func.attr}()")
    return found


def test_text_files_are_opened_as_utf8():
    bad = [line for p in _python_files(APP) for line in _text_io_without_encoding(p)]
    assert not bad, 'encoding="utf-8" 없이 파일을 엽니다:\n' + "\n".join(bad)
