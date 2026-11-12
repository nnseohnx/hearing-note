"""그래프·그림을 말로 설명한다.

- .env 에 ANTHROPIC_API_KEY 또는 GEMINI_API_KEY 가 있으면 AI가 그림을 보고 설명한다.
- 키가 없으면 '그림 안에 적힌 글자(축 이름, 숫자, 범례)'만으로 기본 안내를 만든다.
AI에게는 그림과 함께 '같은 쪽의 글, 앞뒤 쪽의 글, 캡션'을 맥락으로 준다. (맥락 기반 설명)
"""
import base64, json, os, re
import requests

PROMPT = """당신은 시각장애 대학생을 위해 강의자료 속 그림을 말로 설명하는 조교입니다.
학생은 스크린리더로 이 설명을 '듣습니다'. 짧고 분명한 한국어 문장으로 쓰세요.

[강의 제목] {lecture}
[그림 캡션] {caption}
[그림 안에 적힌 글자] {inner}
[이 쪽의 글] {cur}
[앞 쪽의 글] {prev}
[뒤 쪽의 글] {next}

규칙
1. 그림과 위 글에 없는 숫자나 사실은 절대 지어내지 마세요. 읽기 어려운 값은 "약"을 붙이거나 생략하세요.
2. 로고·배경·장식 그림이면 decorative 를 true 로 하세요.
3. 그래프라면 그래프 종류, 가로축/세로축이 무엇인지, 전체 추세, 가장 큰 값/작은 값, 강의에서 이 그래프가 말하려는 점 순서로 설명하세요.
4. 그래프에서 값을 읽을 수 있으면 data 에 표 형태로 넣으세요. (첫 행은 머리글) 읽을 수 없으면 빈 배열.
5. 아래 JSON 하나만 출력하세요. 다른 말은 쓰지 마세요.

{{"decorative": false,
 "kind": "막대그래프 | 꺾은선그래프 | 원그래프 | 산점도 | 다이어그램 | 사진 | 기타",
 "summary": "40자 안팎의 한 줄 요약",
 "detail": "3~6문장 상세 설명",
 "data": [["항목","값"],["A","10"]],
 "evidence": ["설명에 근거로 쓴 원문 문장"]}}"""


def _provider():
    if os.getenv("ANTHROPIC_API_KEY"):
        return "claude"
    if os.getenv("GEMINI_API_KEY"):
        return "gemini"
    return None


def provider_name() -> str:
    return {"claude": "Claude", "gemini": "Gemini", None: "AI 없음(기본 안내)"}[_provider()]


def _first_text_block(content_blocks: list[dict]) -> str:
    """Claude 응답 content 는 블록 배열인데, 모델이 '생각(thinking)'을 먼저 보내면
    content[0]이 text가 아닐 수 있다. 그래서 type == "text" 인 첫 블록을 찾아서 쓴다."""
    for block in content_blocks:
        if block.get("type") == "text":
            return block["text"]
    raise ValueError("Claude 응답에 text 블록이 없습니다.")


def _ask_claude(png: bytes, prompt: str) -> str:
    r = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": os.getenv("CLAUDE_MODEL", "claude-sonnet-5"), "max_tokens": 1200,
              "messages": [{"role": "user", "content": [
                  {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                               "data": base64.b64encode(png).decode()}},
                  {"type": "text", "text": prompt}]}]},
        timeout=90)
    r.raise_for_status()
    return _first_text_block(r.json()["content"])


def _ask_gemini(png: bytes, prompt: str) -> str:
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "content-type": "application/json"},
        json={"contents": [{"parts": [
            {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(png).decode()}},
            {"text": prompt}]}],
            "generationConfig": {"response_mime_type": "application/json"}},
        timeout=90)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def _parse_json(raw: str) -> dict:
    raw = raw[raw.find("{"): raw.rfind("}") + 1]
    return json.loads(raw)


def fallback(inner_text: list[str], caption: str) -> dict:
    """AI 없이 만드는 기본 안내."""
    nums = [t for t in inner_text if re.search(r"\d", t)]
    words = [t for t in inner_text if not re.search(r"\d", t)]
    summary = caption or ("그래프 또는 그림" + (f": {words[0]}" if words else ""))
    detail = []
    if inner_text:
        detail.append("그림 안에 적힌 글자를 위에서부터 읽으면 다음과 같습니다.")
    else:
        detail.append("그림 안에서 읽을 수 있는 글자가 없습니다. 이미지로 된 그림이라 자동 설명이 필요합니다.")
    return {"decorative": False, "kind": "기타", "summary": summary[:60],
            "detail": " ".join(detail), "data": [], "evidence": [],
            "note": "AI 키가 설정되지 않아 그림 속 글자만 보여 드립니다." if not nums and not words else
                    "AI 키가 설정되지 않아 그림 속 글자만 보여 드립니다. 그래프의 모양은 설명되지 않았습니다."}


def describe(png: bytes, ctx: dict, inner_text: list[str], caption: str) -> dict:
    p = _provider()
    if p is None:
        return fallback(inner_text, caption)
    prompt = PROMPT.format(caption=caption or "(없음)", inner=" / ".join(inner_text) or "(없음)", **ctx)
    try:
        raw = _ask_claude(png, prompt) if p == "claude" else _ask_gemini(png, prompt)
        d = _parse_json(raw)
    except Exception as e:  # 네트워크·키 오류·JSON 오류 모두 기본 안내로 대체
        d = fallback(inner_text, caption)
        d["note"] = f"AI 설명 생성에 실패해 기본 안내로 대신합니다. ({type(e).__name__})"
        return d
    d.setdefault("data", [])
    d.setdefault("evidence", [])
    d.setdefault("kind", "기타")
    return d
