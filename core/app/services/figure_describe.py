"""그래프·그림을 말로 설명한다. (Claude API 사용)

- .env 에 ANTHROPIC_API_KEY 가 있으면 Claude가 그림을 보고 설명한다.
- 키가 없으면 '그림 안에 적힌 글자(축 이름, 숫자, 범례)'만으로 기본 안내를 만든다.
Claude에게는 그림과 함께 '같은 쪽의 글, 앞뒤 쪽의 글, 캡션'을 맥락으로 준다. (맥락 기반 설명)
"""
import base64, json, os, re

import anthropic

DEFAULT_MODEL = "claude-sonnet-5"   # 환경변수 CLAUDE_MODEL 로 바꿀 수 있다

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

# Claude가 반드시 이 모양의 JSON으로 답하게 한다. (구조화 출력)
# 그래서 답에 설명 글이 섞이거나 JSON이 깨져서 읽지 못하는 일이 없다.
_TEXT = {"type": "string"}
FIGURE_SCHEMA = {
    "type": "object",
    "properties": {
        "decorative": {"type": "boolean"},
        "kind": _TEXT,
        "summary": _TEXT,
        "detail": _TEXT,
        "data": {"type": "array", "items": {"type": "array", "items": _TEXT}},
        "evidence": {"type": "array", "items": _TEXT},
    },
    "required": ["decorative", "kind", "summary", "detail", "data", "evidence"],
    "additionalProperties": False,
}


def _provider():
    return "claude" if os.getenv("ANTHROPIC_API_KEY") else None


def provider_name() -> str:
    return "Claude" if _provider() else "AI 없음(기본 안내)"


def _first_text_block(content_blocks: list) -> str:
    """Claude 응답 content 는 블록 배열인데, 모델이 '생각(thinking)'을 먼저 보내면
    content[0]이 text가 아닐 수 있다. 그래서 type 이 "text" 인 첫 블록을 찾아서 쓴다."""
    for block in content_blocks:
        if block.type == "text":
            return block.text
    raise ValueError("Claude 응답에 text 블록이 없습니다.")


def _ask_claude(png: bytes, prompt: str) -> str:
    # 키는 환경변수 ANTHROPIC_API_KEY 에서 자동으로 읽는다. (코드에 키를 쓰지 않는다)
    # 일시적인 오류(429, 5xx, 연결 끊김)는 SDK가 알아서 두 번까지 다시 시도한다.
    client = anthropic.Anthropic(timeout=120.0)
    response = client.messages.create(
        model=os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL,
        max_tokens=16000,   # 모델의 '생각'도 이 한도에 들어가므로 넉넉히 준다
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                         "data": base64.standard_b64encode(png).decode("utf-8")}},
            {"type": "text", "text": prompt}]}],
        output_config={"format": {"type": "json_schema", "schema": FIGURE_SCHEMA}},
    )
    if response.stop_reason == "refusal":
        raise ValueError("Claude가 이 그림의 설명을 거절했습니다.")
    if response.stop_reason == "max_tokens":
        raise ValueError("Claude의 답이 중간에 잘렸습니다.")
    return _first_text_block(response.content)


def _parse_json(raw: str) -> dict:
    raw = raw[raw.find("{"): raw.rfind("}") + 1]
    return json.loads(raw)


def _why_failed(e: Exception) -> str:
    """오류 종류를 사람이 알아볼 수 있는 한국어로 바꾼다. (가장 구체적인 것부터 확인)"""
    if isinstance(e, anthropic.AuthenticationError):
        return "API 키가 올바르지 않습니다. .env 의 ANTHROPIC_API_KEY 를 확인해 주세요."
    if isinstance(e, anthropic.PermissionDeniedError):
        return "이 API 키로는 사용할 수 없는 기능입니다."
    if isinstance(e, anthropic.NotFoundError):
        return "모델 이름이 올바르지 않습니다. .env 의 CLAUDE_MODEL 을 확인해 주세요."
    if isinstance(e, anthropic.RateLimitError):
        return "요청이 너무 많습니다. 잠시 뒤 다시 시도해 주세요."
    if isinstance(e, anthropic.BadRequestError):
        return "Claude가 요청을 받아들이지 않았습니다."
    if isinstance(e, anthropic.APIStatusError):
        return "Claude 서버에 문제가 있습니다. 잠시 뒤 다시 시도해 주세요."
    if isinstance(e, anthropic.APIConnectionError):
        return "Claude 서버에 연결하지 못했습니다. 인터넷 연결을 확인해 주세요."
    if isinstance(e, ValueError):   # 거절, 잘림, 읽을 수 없는 답 (JSON 오류 포함)
        return str(e) if "Claude" in str(e) else "Claude의 답을 읽지 못했습니다."
    return type(e).__name__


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
    if _provider() is None:
        return fallback(inner_text, caption)
    prompt = PROMPT.format(caption=caption or "(없음)", inner=" / ".join(inner_text) or "(없음)", **ctx)
    try:
        d = _parse_json(_ask_claude(png, prompt))
    except Exception as e:  # 어떤 오류든 변환 전체를 멈추지 않고 기본 안내로 대신한다
        d = fallback(inner_text, caption)
        d["note"] = f"AI 설명을 만들지 못해 기본 안내로 대신합니다. ({_why_failed(e)})"
        return d
    d.setdefault("data", [])
    d.setdefault("evidence", [])
    d.setdefault("kind", "기타")
    return d
