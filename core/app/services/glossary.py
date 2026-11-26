"""용어 읽기 도우미: 스크린리더가 잘못 읽기 쉬운 약어·그리스 문자의 읽는 법과 뜻.

스크린리더는 모르는 영어 약어를 낱말처럼 읽어 버리고(RNN → "런"), 그리스 문자는 건너뛰기도 한다.
그래서 강의자료에 나온 이런 글자를 모아 "RNN: 알엔엔, 순환 신경망"처럼 읽는 법과 뜻을 알려 준다.

순서
  1) 사전: 자주 나오는 약어와 그리스 문자는 아래 사전으로 바로 붙인다. (AI 없음, 비용 없음)
  2) 사전에 없는 대문자 약어는 글자를 하나씩 읽는 법(에이, 비, 씨…)을 먼저 붙여 둔다.
     4글자 이상은 낱말일 수 있어(NIKE, SCAN) AI가 약어라고 확인한 것만 남긴다.
  3) AI 키가 있으면 사전에 없는 것만 모아 강의 하나에 Claude를 한 번만 불러, 강의 맥락에 맞는 읽는 법과 뜻을 받는다.
     실패하면 2)의 글자 읽기를 그대로 두고, 왜 뜻을 못 붙였는지 notice 로 알린다. (조용히 넘어가지 않기)
"""
import json
import os
import re

import anthropic

from .figure_describe import DEFAULT_MODEL, _first_text_block

MAX_TERMS = 60        # 한 강의에서 보여 줄 용어 수 상한 (너무 길면 목록을 훑는 것만으로 지친다)
MAX_ASK = 30          # AI에게 한 번에 물어볼 용어 수 상한 (요청이 커지지 않게)
MAX_CONTEXT = 150     # 용어마다 AI에게 보여 줄 앞뒤 글 길이

GREEK = {
    "α": "알파", "β": "베타", "γ": "감마", "δ": "델타", "ε": "엡실론", "ϵ": "엡실론", "ζ": "제타", "η": "에타",
    "θ": "세타", "ι": "요타", "κ": "카파", "λ": "람다", "μ": "뮤", "ν": "뉴", "ξ": "크사이", "π": "파이",
    "ρ": "로", "σ": "시그마", "τ": "타우", "υ": "입실론", "φ": "파이", "ϕ": "파이", "χ": "카이", "ψ": "프사이",
    "ω": "오메가", "Γ": "대문자 감마", "Δ": "대문자 델타", "Θ": "대문자 세타", "Λ": "대문자 람다",
    "Ξ": "대문자 크사이", "Π": "대문자 파이", "Σ": "대문자 시그마", "Φ": "대문자 파이", "Ψ": "대문자 프사이",
    "Ω": "대문자 오메가",
}

# 약어: (읽는 법, 뜻). 뜻은 이공계 강의에서 가장 흔한 뜻. 강의마다 다를 수 있어 화면에 "사전"이라고 밝힌다.
TERMS = {
    "AI": ("에이아이", "인공지능"), "ML": ("엠엘", "머신러닝"), "DL": ("디엘", "딥러닝"),
    "NLP": ("엔엘피", "자연어 처리"), "CV": ("씨브이", "컴퓨터 비전"), "LLM": ("엘엘엠", "대규모 언어 모델"),
    "CNN": ("씨엔엔", "합성곱 신경망"), "RNN": ("알엔엔", "순환 신경망"), "LSTM": ("엘에스티엠", "장단기 메모리 신경망"),
    "GRU": ("지알유", "게이트 순환 유닛"), "GAN": ("갠", "생성적 적대 신경망"), "VAE": ("브이에이이", "변분 오토인코더"),
    "MLP": ("엠엘피", "다층 퍼셉트론"), "ReLU": ("렐루", "활성화 함수의 하나"), "SGD": ("에스지디", "확률적 경사 하강법"),
    "BERT": ("버트", "언어 모델의 하나"), "GPT": ("지피티", "언어 모델의 하나"), "RL": ("알엘", "강화학습"),
    "SVM": ("에스브이엠", "서포트 벡터 머신"), "KNN": ("케이엔엔", "k-최근접 이웃"), "PCA": ("피씨에이", "주성분 분석"),
    "MSE": ("엠에스이", "평균 제곱 오차"), "RMSE": ("알엠에스이", "평균 제곱근 오차"), "MAE": ("엠에이이", "평균 절대 오차"),
    "ROC": ("록", "수신자 조작 특성 곡선"), "AUC": ("에이유씨", "곡선 아래 면적"), "IoU": ("아이오유", "겹침 비율"),
    "CPU": ("씨피유", "중앙 처리 장치"), "GPU": ("지피유", "그래픽 처리 장치"), "RAM": ("램", "주기억 장치"),
    "ROM": ("롬", "읽기 전용 메모리"), "SSD": ("에스에스디", "저장 장치의 하나"), "HDD": ("에이치디디", "하드 디스크"),
    "OS": ("오에스", "운영체제"), "API": ("에이피아이", "프로그램끼리 기능을 주고받는 약속"),
    "SDK": ("에스디케이", "개발 도구 모음"), "IDE": ("아이디이", "통합 개발 환경"), "GUI": ("지유아이", "그래픽 사용자 화면"),
    "CLI": ("씨엘아이", "명령어 화면"), "UI": ("유아이", "사용자 화면"), "UX": ("유엑스", "사용자 경험"),
    "DB": ("디비", "데이터베이스"), "DBMS": ("디비엠에스", "데이터베이스 관리 시스템"), "SQL": ("에스큐엘", "데이터베이스 질의 언어"),
    "ERD": ("이알디", "개체 관계 다이어그램"), "UML": ("유엠엘", "설계 그림 표기법"), "CRUD": ("크러드", "만들기·읽기·고치기·지우기"),
    "OOP": ("오오피", "객체 지향 프로그래밍"), "HTTP": ("에이치티티피", "웹 통신 규약"), "HTTPS": ("에이치티티피에스", "암호화한 웹 통신 규약"),
    "HTML": ("에이치티엠엘", "웹 문서 언어"), "CSS": ("씨에스에스", "웹 화면 꾸밈 언어"), "URL": ("유알엘", "웹 주소"),
    "JSON": ("제이슨", "데이터 표기 형식"), "XML": ("엑스엠엘", "데이터 표기 언어"), "CSV": ("씨에스브이", "쉼표로 나눈 표 파일"),
    "REST": ("레스트", "웹 API 설계 방식"), "IP": ("아이피", "인터넷 주소 규약"), "TCP": ("티씨피", "연결형 통신 규약"),
    "UDP": ("유디피", "비연결형 통신 규약"), "DNS": ("디엔에스", "도메인 이름 시스템"), "LAN": ("랜", "근거리 통신망"),
    "WAN": ("왠", "광역 통신망"), "IoT": ("아이오티", "사물 인터넷"), "USB": ("유에스비", "기기 연결 규격"),
    "ASCII": ("아스키", "문자 부호 체계"), "UTF": ("유티에프", "유니코드 부호화 방식"), "FIFO": ("파이포", "먼저 들어온 것이 먼저 나감"),
    "LIFO": ("라이포", "나중에 들어온 것이 먼저 나감"), "BFS": ("비에프에스", "너비 우선 탐색"), "DFS": ("디에프에스", "깊이 우선 탐색"),
    "BST": ("비에스티", "이진 탐색 트리"), "DAG": ("대그", "방향 비순환 그래프"), "MST": ("엠에스티", "최소 신장 트리"),
    "FFT": ("에프에프티", "고속 푸리에 변환"), "DFT": ("디에프티", "이산 푸리에 변환"), "ADC": ("에이디씨", "아날로그-디지털 변환기"),
    "DAC": ("디에이씨", "디지털-아날로그 변환기"), "PID": ("피아이디", "비례·적분·미분 제어"), "PWM": ("피더블유엠", "펄스 폭 변조"),
    "LED": ("엘이디", "발광 다이오드"), "FPGA": ("에프피지에이", "프로그래밍 가능한 반도체"), "PDF": ("피디에프", "문서 파일 형식"),
}
_TERM_INDEX = {k.upper(): k for k in TERMS}

LETTER = {c: r for c, r in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
          ["에이", "비", "씨", "디", "이", "에프", "지", "에이치", "아이", "제이", "케이", "엘", "엠", "엔", "오",
           "피", "큐", "알", "에스", "티", "유", "브이", "더블유", "엑스", "와이", "지"])}
DIGIT = dict(zip("0123456789", ["영", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]))

# 대문자로 이어진 글자 덩어리. 사전에 있으면 대소문자가 섞여도(ReLU, IoT) 잡는다.
TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]{1,7}(?![A-Za-z0-9])")
ROMAN_RE = re.compile(r"^[IVXLCDM]+$")
# 대문자로 써도 약어가 아닌 흔한 낱말 (사전에 없는 것을 글자 하나씩 읽지 않게)
NOT_TERMS = {"OK", "NO", "YES", "AND", "OR", "NOT", "THE", "FOR", "TIP", "NOTE", "STEP", "GOAL", "QUIZ", "TODO",
             "TRUE", "FALSE", "NULL", "NONE", "END", "IF", "THEN", "ELSE", "AM", "PM", "VS", "ETC", "EX", "Q", "A",
             "DATA", "INTRO", "MODEL", "TEST", "CODE", "PART", "CASE", "TYPE", "LIST", "TREE", "NODE", "KEY",
             "VALUE", "INPUT", "TIME", "SIZE", "BEST", "WORST", "MAX", "MIN", "SUM", "AVG", "LOG", "EXP"}

AI_FAILED = "사전에 없는 약어의 뜻을 AI로 찾지 못해, 글자를 하나씩 읽는 법만 적었습니다."

SYSTEM = """당신은 시각장애 대학생이 스크린리더로 강의자료를 들을 때 도와주는 조교입니다.
강의자료에 나온 영어 약어를 한국어로 어떻게 읽는지와 짧은 뜻을 알려 주세요.
- reading: 한국 이공계 수업에서 실제로 부르는 발음을 한글로 (예: RNN → 알엔엔, GAN → 갠, SQL → 에스큐엘)
- meaning: 이 강의의 맥락에 맞는 뜻을 20자 안팎의 한국어로. 확실하지 않으면 빈 글자
- is_term: 약어나 전문용어가 아니라 그냥 대문자로 쓴 영어 낱말이면 false
주어진 용어 목록에 있는 것만 답하세요."""

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"terms": {"type": "array", "items": {
        "type": "object",
        "properties": {"term": {"type": "string"}, "reading": {"type": "string"},
                       "meaning": {"type": "string"}, "is_term": {"type": "boolean"}},
        "required": ["term", "reading", "meaning", "is_term"], "additionalProperties": False}}},
    "required": ["terms"], "additionalProperties": False,
}


def spell(term: str) -> str:
    """글자를 하나씩 읽는 법: RNN → 알엔엔, MP3 → 엠피삼"""
    return "".join(LETTER.get(ch.upper(), DIGIT.get(ch, ch)) for ch in term)


def _is_unknown_acronym(token: str) -> bool:
    """사전에 없는 것 중 글자 하나씩 읽을 약어로 볼 것: 대문자(숫자 섞임 가능) 2~5자"""
    if not re.fullmatch(r"[A-Z][A-Z0-9]{1,4}", token) or sum(c.isalpha() for c in token) < 2:
        return False
    return not ROMAN_RE.match(token) and token not in NOT_TERMS


def find_terms(pages: list[tuple[int, str]]) -> list[dict]:
    """쪽마다의 글에서 용어를 찾는다 → 처음 나온 순서대로 [{term, reading, meaning, source, pages}]
    source: dict=사전, spell=글자 하나씩 읽기(뜻 없음)"""
    found: dict[str, dict] = {}
    for number, text in pages:
        for ch in text:
            if ch in GREEK:
                item = found.setdefault(ch, {"term": ch, "reading": GREEK[ch], "meaning": "그리스 문자",
                                             "source": "dict", "pages": []})
                if number not in item["pages"]:
                    item["pages"].append(number)
        for token in TOKEN_RE.findall(text):
            key = _TERM_INDEX.get(token.upper())
            if key and (token == key or token.isupper()):
                reading, meaning = TERMS[key]
                item = found.setdefault(key, {"term": key, "reading": reading, "meaning": meaning,
                                              "source": "dict", "pages": []})
            elif not key and _is_unknown_acronym(token):
                item = found.setdefault(token, {"term": token, "reading": spell(token), "meaning": "",
                                                "source": "spell", "pages": []})
            else:
                continue
            if number not in item["pages"]:
                item["pages"].append(number)
    return list(found.values())[:MAX_TERMS]


def _contexts(term: str, pages: list[tuple[int, str]]) -> str:
    """AI에게 보여 줄, 그 용어가 나온 줄 (최대 두 줄)"""
    lines = []
    for _, text in pages:
        for line in text.splitlines():
            if re.search(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", line):
                lines.append(" ".join(line.split())[:MAX_CONTEXT])
                if len(lines) == 2:
                    return " / ".join(lines)
    return " / ".join(lines)


def _ask_claude(prompt: str) -> str:
    # 키는 환경변수 ANTHROPIC_API_KEY 에서 읽는다. 일시적인 오류는 SDK가 두 번까지 다시 시도한다.
    client = anthropic.Anthropic(timeout=60.0)
    response = client.messages.create(
        model=os.getenv("CLAUDE_MODEL") or DEFAULT_MODEL,
        max_tokens=8000,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"format": {"type": "json_schema", "schema": ANSWER_SCHEMA}, "effort": "low"},
    )
    if response.stop_reason in ("refusal", "max_tokens"):
        raise ValueError("Claude의 답을 끝까지 받지 못했습니다.")
    return _first_text_block(response.content)


def _good_reading(text: str) -> bool:
    return bool(re.fullmatch(r"[가-힣 ·\-]{1,30}", text.strip()))


def _fill_with_ai(terms: list[dict], pages: list[tuple[int, str]], lecture: str) -> str | None:
    """사전에 없는 약어를 AI로 채운다. 실패하면 이유 문장을, 성공하면 None 을 돌려준다."""
    unknown = [t for t in terms if t["source"] == "spell"][:MAX_ASK]
    if not unknown or not os.getenv("ANTHROPIC_API_KEY"):
        return None
    lines = "\n".join(f"- {t['term']}: {_contexts(t['term'], pages)}" for t in unknown)
    prompt = f"[강의 제목] {lecture}\n[용어와 나온 문장]\n{lines}"
    try:
        answers = json.loads(_ask_claude(prompt)).get("terms", [])
    except Exception as e:   # 키·네트워크·답 모양 오류 모두: 글자 읽기를 그대로 두고 알린다
        return f"{AI_FAILED} ({type(e).__name__})"
    by_term = {t["term"]: t for t in unknown}
    for a in answers if isinstance(answers, list) else []:
        item = by_term.get(a.get("term")) if isinstance(a, dict) else None
        if item is None:
            continue
        if a.get("is_term") is False:
            item["source"] = "drop"
            continue
        if _good_reading(str(a.get("reading", ""))):
            item["reading"] = str(a["reading"]).strip()
            item["meaning"] = str(a.get("meaning", "")).strip()[:40]
            item["source"] = "ai"
    return None


def build_glossary(pages: list[tuple[int, str]], lecture: str) -> dict:
    """강의 전체의 용어 목록, 쪽마다의 용어, 알림 → {"terms", "by_page", "notice"}"""
    terms = find_terms(pages)
    notice = _fill_with_ai(terms, pages, lecture)
    # 4글자 이상인데 AI가 확인하지 못한 것은 뺀다: NIKE, SCAN 같은 대문자 낱말을 "엔아이케이이"로 읽지 않게
    terms = [t for t in terms if t["source"] != "drop"
             and not (t["source"] == "spell" and sum(c.isalpha() for c in t["term"]) >= 4)]
    by_page: dict[int, list[str]] = {}
    for t in terms:
        for n in t["pages"]:
            by_page.setdefault(n, []).append(t["term"])
    return {"terms": terms, "by_page": by_page, "notice": notice}
