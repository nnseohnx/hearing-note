"""전체 연결: PDF → 표·그림·수식 설명이 담긴 결과 데이터.

빠진 것은 빠졌다고 알린다. (조용히 넘어가지 않는다)
  - 규칙으로 거른 그림은 이유별 개수를 result["filtered"] 에
  - 오류가 나서 찾지 못한 것, 읽지 않은 수식 조각, 글머리표인지 판단하지 못한 줄 앞 '-'·'√'는 그 쪽의 page["notices"] 에
  - AI가 장식으로 판단한 그림은 버리지 않고 page["decorations"] 에 한 줄 설명으로
같은 그림이 다시 나오면 AI를 다시 부르지 않고 앞 설명을 다시 쓰며, figure["same_as"] 로 처음 나온 곳을 알린다.
  (숫자 대조는 쪽마다 다시 한다. AI 설명이 실패한 결과는 다시 쓰지 않고, 실패는 그 쪽의 오류 알림으로 남긴다)
같은 원본 이미지 위에 표시(화살표, 강조 상자)만 더해 잘라 낸 그림이 달라졌으면, 처음 그림의 설명을 AI에게 함께 주고
  달라진 점(figure["changes"])을 먼저 말하게 하며, figure["based_on"] 으로 처음 그림을 알린다.
  (학생은 앞 설명을 기억하며 듣는다. 처음부터 다시 설명하면 같은 말이 되풀이되어 헷갈린다)
  달라진 점의 숫자도 그 쪽의 원본과 대조한다. AI 키가 없어도 based_on 은 남기고 changes 는 비운다.
수식의 뜻이 갈리는 기호는 그 쪽의 글을 보고 후보 중에서 고른다(math_context.py). 고르지 못하면 기본 읽기 그대로 두고
  수식 자리에 '확인 필요'와 이유를 남기며, AI 호출이 실패했으면 그 쪽의 오류 알림으로도 올린다.
AI는 그림 설명과 수식 뜻 고르기를 AI_WORKERS 개씩 한꺼번에 부른다(_prefetch_ai). 처음 그림 하나는 혼자 먼저 부른다.
AI를 그만 부르는 때 (그만 부른 뒤의 그림·수식은 AI 없이 처리한다)
  - 다시 해도 안 될 실패(틀린 키, 연결 안 됨 등)가 났을 때: 남은 그림·쪽마다 몇 분씩 기다리며 실패하지 않게.
    그 쪽의 오류 알림(level "error")에 이유를 남긴다
  - 변환을 시작하고 AI 시간 한도(ai_time_budget)가 지났을 때: Backend가 기다리다 끊은 뒤에도 Core가 계속 AI를 부르며
    요금을 쓰지 않게. 한도는 Backend 대기 시간에서 AI 호출 하나의 최악 시간을 뺀 값이다(ai_budget_for, 기본 350초).
    한도는 오류가 아니므로 쪽 알림은 짧게(level "limit"), 이유와 할 일(PDF 나누기)은 결과의 ai_time_limit 에 한 번만 남긴다
  같은 원본 이미지를 앞에서 설명했으면, 뒤 그림의 AI 설명이 실패해도 앞 설명을 옮기고 더해진 표시는 확인하지 못했다고 적는다.
AI가 든 그림 설명의 근거 문장은 AI에게 준 글에서 실제로 찾아보고, 찾지 못한 문장은 근거에서 빼서 evidence_unfound 로 따로 보여 준다
  (개수는 evidence_dropped). 근거를 뺀 것만으로는 '확인 필요'를 붙이지 않는다. '확인 필요'는 규칙으로 대조한 숫자(warn)와
  설명↔값 표의 어긋남(checks)에만 붙이고, 숫자가 나온 설명 문장(warn_sentences)을 함께 보여 준다. (NVDA 테스트 2026-11-26 문제 4)
그림 속 글자 중 AI 설명에 빠진 것(화살표로 시작하는 글, 다이어그램의 글)은 missed_text 에 원본 글자 그대로 담아 덧붙인다.
  AI 설명은 실행마다 달라도, 그림에 적힌 글은 언제나 결과에 들어가게 하려는 것이다. (문제 3)
"""
import base64
import hashlib
import re
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from .pdf_extract import extract
from .table_describe import josa, summarize
from . import figure_describe
from .figure_describe import describe
from .math_context import describe_formulas
from .glossary import build_glossary
from .verify import (DOUBT_CHECK, NUM, check_data_source, checked_evidence_detail, confirm_printed_values,
                     consistency_checks, item_count_matches, missed_inner_text, overused_numbers, sentences_with,
                     unsupported_numbers)

IMAGE_ONLY_NOTE = ("이 그림은 글자 정보가 없는 이미지라서, 설명과 값 표의 글자·숫자를 원본 글자와 대조하지 못했습니다. "
                   "AI가 이미지를 보고 읽은 것이니 중요한 값은 원본 이미지로 확인해 주세요.")

# AI 호출 하나가 최악으로 걸리는 시간(초): 그림 호출 120초 × (처음 1번 + 다시 시도 1번) + 다시 시도 전 기다림.
# (수식 뜻 고르기는 60초 × 3번이라 이보다 짧다) 시간 한도 직전에 보낸 호출도 이 안에 끝난다.
WORST_FIGURE_CALL_SECONDS = (figure_describe.FIGURE_CALL_TIMEOUT * (1 + figure_describe.FIGURE_CALL_RETRIES)) + 10
MIN_AI_TIME_BUDGET = 60
DEFAULT_LECTURE = "강의자료"
MAX_LECTURE_CHARS = 80


def lecture_title(lecture: str, filename: str) -> str:
    """결과의 강의 제목. 사용자가 적은 제목이 먼저이고, 비어 있으면 올린 파일 이름(확장자 뺌)을 쓴다.
    ('통계학_01.pdf' → '통계학 01'. 결과마다 '강의자료'로 똑같이 나오면 화면·탭·오류 신고 메일에서 구분이 안 된다)"""
    title = lecture.strip()
    if not title:
        name = re.split(r"[\\/]", filename or "")[-1]           # 브라우저가 경로째 보내도 이름만
        name = re.sub(r"\.pdf$", "", name, flags=re.I)
        # 파일 이름은 아주 길 수 있어 자른다. 사용자가 적은 제목은 그대로 둔다 (말없이 자르지 않기)
        title = re.sub(r"\s+", " ", name.replace("_", " ")).strip()[:MAX_LECTURE_CHARS].strip()
    return title or DEFAULT_LECTURE


def ai_budget_for(core_timeout: float) -> float:
    """Backend가 Core를 기다리는 시간(core_timeout)에 맞춘 AI 시간 한도(초).
    이 한도가 지나면 새 AI 호출을 보내지 않으므로, 마지막 호출이 최악으로 오래 걸려도 Backend가 끊기 전에 끝난다.
    예: 기본 600초 → 350초."""
    return max(MIN_AI_TIME_BUDGET, core_timeout - WORST_FIGURE_CALL_SECONDS)


AI_TIME_BUDGET_SECONDS = ai_budget_for(600)   # Backend 기본 대기 시간 600초일 때


def time_limit_message(budget: float) -> str:
    minutes, seconds = divmod(int(budget), 60)
    span = f"{minutes}분" + (f" {seconds}초" if seconds else "") if minutes else f"{seconds}초"
    return (f"변환 시간 한도({span})를 넘어 남은 그림과 수식은 AI 없이 처리했습니다. "
            "쪽 수가 적은 PDF로 나누어 올리면 모두 AI로 설명할 수 있습니다.")


# AI를 한꺼번에 몇 개까지 부를지. 하나씩 차례로 부르면 그림 하나에 10초쯤 걸려, 그림이 많은 PDF(곤충생태학 112개)는
# 시간 한도 안에 앞쪽 34개만 설명하고 뒤쪽 그래프는 모두 '그래프 또는 그림'으로 남았다.
AI_WORKERS = 4
# 시간 한도로 AI를 부르지 못한 그림·수식 자리에 남기는 짧은 말. 긴 이유(time_limit_message)는 결과 맨 위에 한 번만 알린다
# (예전에는 같은 긴 안내가 그림마다 쪽 알림과 그림 자리에 두 번씩, 곤충생태학에서 121번 되풀이되었다)
LIMIT_FIGURE_NOTE = "AI 설명 없음: 변환 시간 한도를 넘어 그림 속 글자만 보여 드립니다. 원본 그림을 확인해 주세요."


def _limit_notice(names: str, what: str) -> dict:
    return {"level": "limit", "items": [], "message": f"{names}: 변환 시간 한도를 넘어 {what}"}

FRAGMENT_MESSAGE = ("수식처럼 보이지만 잘린 조각이라 읽지 않은 줄이 있습니다. "
                    "수식편집기로 만든 수식이 조각나 뽑혔을 수 있으니 원본에서 확인해 주세요.")
BROKEN_GLYPH_MESSAGE = ("PDF 글꼴 문제로 글자가 깨져 뽑힌 곳이 있습니다. 서로 다른 글자가 같은 글자로 적혀 있어서 "
                        "(예: 'Var'가 'VVV'로) 수식 읽기와 설명에서 그 부분이 틀리게 들릴 수 있습니다. 원본에서 확인해 주세요.")
BULLET_MESSAGE = ("줄 앞의 '-'·'√'가 글머리표인지 수식 기호인지 판단하지 못해 마이너스·루트로 읽은 수식이 있습니다. "
                  "글머리표라면 그 기호는 빼고 들어 주세요. 원본에서 확인해 주세요.")


def _ctx(pages, i, lecture):
    get = lambda j: pages[j].text[:700] if 0 <= j < len(pages) else "(없음)"
    return {"lecture": lecture, "cur": get(i), "prev": get(i - 1), "next": get(i + 1)}


def _png_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


def strip_figure_number(summary: str) -> str:
    """"그림 1. 요약" → "요약". AI가 캡션의 번호를 따라 쓰는 일이 잦은데, 번호는 화면에서 따로 붙인다."""
    return re.sub(r"^\s*(그림|Figure|Fig\.)\s*\d+\s*[.:)]?\s*", "", summary or "", flags=re.I) or "설명 없음"


SAME_BASE_MIN_WORDS = 5      # 두 그림 모두 그림 속 낱말이 이만큼 있어야 글자로 가른다 (사진 위 짧은 이름표는 가르지 않는다)
SAME_BASE_MIN_SHARED = 0.8   # 적은 쪽 낱말 중 이만큼이 겹쳐야 '같은 원본에 표시만 더한 그림'으로 본다


def _words(lines: list[str]) -> frozenset[str]:
    return frozenset(w for w in re.split(r"[\s·]+", " ".join(lines)) if w)


def _base_group(f, groups: dict) -> str | None:
    """같은 원본 이미지 위에 표시만 더한 그림끼리 같은 묶음 이름을 준다. 원본 이미지가 없으면 None.

    원본 이미지가 같아도 그 위에 얹은 글자가 다르면 다른 그림이다. 예) 수치해석 6장은 MATLAB 창 테두리 이미지 하나를
    26·28·29·31·32·33쪽에서 같이 쓰고 명령창 내용은 글자로 얹었다. 이것을 한 묶음으로 보면 AI가 다른 예제(x^2-9)의
    설명을 받아 '앞 그림과 달라진 점'을 말하고, 그 숫자(9)가 이 쪽에 없다고 '확인 필요'가 붙었다.
    그래서 두 그림 모두 그림 속 낱말이 SAME_BASE_MIN_WORDS 개 이상인데 적은 쪽 낱말의 SAME_BASE_MIN_SHARED 미만만 겹치면 새 묶음으로 본다.
    groups 는 {원본 지문: [(묶음 이름, 첫 그림의 낱말)]}. 쪽 순서대로 부르면 _prefetch_ai 와 run 이 같은 묶음을 얻는다."""
    if not f.source_digest:
        return None
    words = _words(f.inner_text)
    known = groups.setdefault(f.source_digest, [])
    for name, first in known:
        small = min(len(first), len(words))
        if small < SAME_BASE_MIN_WORDS or len(first & words) >= SAME_BASE_MIN_SHARED * small:
            return name
    name = f"{f.source_digest}#{len(known)}"
    known.append((name, words))
    return name


def _ask_figure(f, ctx: dict, previous: dict | None = None, gave_up: list[str] | None = None) -> dict:
    """AI(또는 기본 안내)의 설명. 숫자는 원본 대조 전이라 같은 그림을 다시 쓸 때 쪽마다 대조할 수 있다.
    근거 문장은 AI에게 준 글(이 그림을 처음 설명할 때의 맥락)과 여기서 대조해 둔다.
    previous: 같은 원본 이미지에서 잘라 낸 처음 그림의 설명 {"summary", "detail"}"""
    d = describe(f.png, ctx, f.inner_text, f.caption, previous, gave_up)
    d["summary"] = strip_figure_number(d.get("summary", ""))
    d["changes"] = str(d.get("changes") or "") if previous else ""
    # 그림 속 글자는 AI에게 준 모양(' / '로 이음) 그대로도, 한 줄씩도 대조한다
    d["evidence"], d["evidence_unfound"] = checked_evidence_detail(
        d.get("evidence") or [], *ctx.values(), f.caption, " / ".join(f.inner_text), *f.inner_text)
    d["evidence_dropped"] = len(d["evidence_unfound"])
    return d


def _check_figure(raw: dict, f, p, ctx: dict) -> dict:
    """설명을 원본과 대조한다: 원본에 없는 숫자, 값 표의 출처, 설명과 값 표의 어긋남.
    원본은 그 쪽의 글, 그림 속 글자, 캡션, 그리고 AI에게 준 앞뒤 쪽 글이다. (앞뒤 쪽에서 가져온 맞는 숫자를 잘못 걸지 않게)
    달라진 점(changes)도 설명으로 보고 숫자를 대조한다.

    글자 정보가 없는 이미지(스캔·캡처한 표나 그래프)는 대조할 원본 글자가 없어서, 그대로 두면 맞게 읽은 숫자까지
    모두 '확인 필요'가 된다. 거짓 경고가 많으면 진짜 경고도 믿지 않게 되므로, 이때는
      - AI가 먼저 받아 적은 '보이는 글자'(seen)에 있는 숫자는 넘어가고, 받아 적지도 않은 숫자만 '확인 필요'로 알린다.
        설명 글뿐 아니라 값 표의 칸도 같이 본다. (이미지 표에서는 학생이 값 표를 한 칸씩 탐색한다)
      - 대신 원본 글자로 확인하지 못했다는 것을 data_source="image"(AI가 어림했으면 "estimate")와 note 로 알린다.
    한계: seen 은 설명과 같은 답에서 나온다. 그래서 이 대조가 잡는 것은 'AI가 받아 적지도 않은 숫자'(앞뒤가 안 맞는 숫자)뿐이고,
    잘못 읽은 숫자(152,183 을 152,188 로)는 seen 에도 똑같이 적혀 잡지 못한다. "image"는 '확인함'이 아니다.
    그림 영역 안에 글자가 하나라도 있으면(쪽 번호 등) 글자 없는 이미지로 보지 않고 예전처럼 원본 글자와만 대조한다."""
    d = {k: v for k, v in raw.items() if k != "seen"}   # seen 은 대조에만 쓰고 결과에는 넣지 않는다
    said = f"{d.get('summary', '')} {d.get('detail', '')} {d.get('changes', '')}"
    own = (p.text, " ".join(f.inner_text), f.caption)
    data = d.get("data", [])
    image_only = f.kind == "image" and not f.inner_text and "seen" in raw   # AI가 답한 글자 없는 이미지
    transcript = " ".join(raw.get("seen") or []) if image_only else ""
    d["warn"] = unsupported_numbers(said, *own, ctx["prev"], ctx["next"], transcript)
    # 값 표의 항목 수를 센 숫자('언어 5가지')는 원본에 적혀 있지 않아도 값 표와 맞으면 '확인 필요'로 보지 않는다
    d["warn"] = [n for n in d["warn"] if not item_count_matches(n, said, data)]
    if image_only:
        cells = " ".join(str(c) for row in data for c in row)
        d["warn"] += [n for n in unsupported_numbers(cells, *own, transcript) if n not in d["warn"]]
    doubted = False
    if image_only and len(data) > 1:
        d["data_source"] = "estimate" if raw.get("data_source") == "estimate" else "image"
    else:
        # 값 표가 '그림에 적힌 숫자를 옮긴 값'인지는 그 쪽과 그림 속 글자로만 판단한다 (앞뒤 쪽의 숫자는 그림의 값이 아니다)
        d["data_source"] = check_data_source(raw.get("data_source"), data, *own)
        # 그림에 적힌 숫자를 옮긴 표는 AI가 '어림'이라 했어도 확인한 값으로 보고 '약'을 뗀다 (verify.confirm_printed_values)
        # AI가 설명에서 스스로 '확인 필요'라고 했으면 값 표도 확인함으로 두지 않는다 (설명과 값 표가 서로 다른 말을 하지 않게)
        before = d["data_source"]
        d["data_source"], d["data"] = confirm_printed_values(d["data_source"], data, f.inner_text,
                                                             f"{d.get('summary', '')} {d.get('detail', '')}")
        doubted = before == "label" and d["data_source"] == "estimate"
    if image_only and (len(data) > 1 or NUM.search(said)):
        d["note"] = " ".join(filter(None, [d.get("note"), IMAGE_ONLY_NOTE]))
    # '확인 필요' 숫자가 나온 설명 문장을 함께 보여 준다 (학생이 어느 말을 의심해야 하는지 알게)
    d["warn_sentences"] = sentences_with(d["warn"], d.get("summary", ""), d.get("detail", ""), d.get("changes", ""))
    # 그림 속 글자 중 설명에 빠진 것(흐름도의 '← 다시 가운데 값 고르기')은 원본 글자 그대로 덧붙여 알린다
    d["missed_text"] = missed_inner_text(f.inner_text, d.get("kind", ""), said)
    d["checks"] = consistency_checks(d.get("kind", ""), said, data)
    if doubted:
        d["checks"].append(DOUBT_CHECK)
    # AI가 '그림에 적힌 숫자를 옮겼다'고 한 표만 본다. 어림값 표(눈금으로 어림)는 같은 값이 여럿 나오는 게 자연스럽고 이미 어림값으로 알린다.
    # 글자 없는 이미지는 대조할 원본 글자가 없어서 보지 않는다 (위에서 따로 알린다)
    overused = overused_numbers(data, *own) if raw.get("data_source") == "label" and not image_only else []
    if overused:   # 다른 칸(다른 선·축)의 숫자를 옮겼을 수 있다. 숫자마다 원본에는 있어서 '원본에 없는 숫자' 검사로는 안 잡힌다
        d["checks"].append(f"값 표에 원본 글자보다 많이 들어 있는 숫자가 있습니다: {', '.join(overused)}. "
                           "다른 선이나 축의 숫자를 옮겼을 수 있으니 원본 그림과 대조해 주세요.")
    return d


def _prefetch_ai(pages, lecture: str, check_time, figure_gave_up: list[str], math_gave_up: list[str]):
    """그림 설명과 수식 뜻 고르기를 AI_WORKERS 개씩 한꺼번에 미리 받아 둔다. → ({그림 지문: AI 답}, {쪽 순번: 수식 답})
    결과를 쪽 순서로 엮는 일(번호, same_as, 숫자 대조)은 run() 이 그대로 한다.
      - 서로 다른 그림(지문)마다 한 번만 부른다. 같은 원본 이미지에 표시만 더한 그림은 처음 그림의 답을 받은 뒤에
        앞 설명을 함께 주어 부른다. (처음 그림이 실패했거나 장식이면 앞 설명 없이)
      - 처음 그림 하나는 혼자 먼저 부른다. 키가 틀렸으면 그 한 번으로 알고, 나머지를 한꺼번에 보내지 않는다.
      - 부르기 직전마다 시간 한도를 본다. 한도가 지나면 남은 것은 AI 없이 기본 안내로 바로 끝난다.
      - 쪽 순서대로 맡긴다(그 쪽의 그림 → 그 쪽의 수식). 한도에 걸려도 앞쪽부터 AI로 처리되게.
      - 분당 요청 한도(RATE_LIMITED)에 걸려 실패한 것은 한꺼번에 부르기를 끝낸 뒤 하나씩 한 번 더 부른다.
        (API 키 등급에 따라 분당 한도가 낮으면, 한꺼번에 부를 때 예전보다 더 실패할 수 있어서)
      - 맡긴 일 하나가 예외로 끝나면 아직 시작하지 않은 AI 호출은 취소한다 (요금과 시간을 쓰지 않게).
    시간 한도·포기 이유(gave_up)는 여러 일이 동시에 채울 수 있다. 맨 앞 이유 하나만 읽으므로 어느 것이 먼저 들어가든
    결과는 깨지지 않지만, 먼저 들어간 이유가 시간 한도인지 연결 오류인지에 따라 쪽 알림이 limit 또는 error 가 된다."""
    figures, maths = {}, {}
    first, later, digest_first, seen, where, groups = [], [], {}, set(), {}, {}
    for i, p in enumerate(pages):
        ctx = _ctx(pages, i, lecture)
        for f in p.figures:
            key = hashlib.sha256(f.png).hexdigest()
            if key in seen:
                continue
            seen.add(key)
            group = _base_group(f, groups)
            if group and group in digest_first:
                later.append((key, f, ctx, group))
                where[key] = (f, ctx, group)
            else:
                if group:
                    digest_first[group] = key
                first.append((i, key, f, ctx))
                where[key] = (f, ctx, None)

    def ask(f, ctx, previous):
        check_time()
        return _ask_figure(f, ctx, previous, figure_gave_up)

    def ask_math(p):
        check_time()
        return describe_formulas([m.latex for m in p.formulas], p.text, lecture, math_gave_up)

    def base_of(raw):
        if not raw or raw.get("failed_reason") or raw.get("decorative"):
            return None
        return {"summary": raw.get("summary", ""), "detail": raw.get("detail", "")}

    def chain(base_job, items):
        """같은 원본 이미지의 뒤 그림들은 차례로 부른다. 처음 그림이 실패했거나 장식이면, 뒤 그림 중 처음 설명에 성공한
        그림이 기준이 된다. (run() 이 쪽 순서로 정하는 기준 그림과 같게)
        base_job 은 처음 그림의 일이다. 이 일보다 먼저 맡겼으므로 이미 돌고 있거나 끝나 있어, 기다려도 막히지 않는다."""
        base = base_of(base_job.result())
        out = {}
        for key, f, ctx in items:
            out[key] = ask(f, ctx, base)
            base = base or base_of(out[key])
        return out

    if first:
        _, key, f, ctx = first[0]
        figures[key] = ask(f, ctx, None)
    by_digest = defaultdict(list)
    for key, f, ctx, digest in later:
        by_digest[digest].append((key, f, ctx))
    pool = ThreadPoolExecutor(max_workers=AI_WORKERS)
    try:
        fig_jobs, math_jobs = {}, []
        rest = first[1:]
        for i, p in enumerate(pages):   # 쪽 순서: 그 쪽의 그림 → 그 쪽의 수식
            for _, key, f, ctx in (x for x in rest if x[0] == i):
                fig_jobs[key] = pool.submit(ask, f, ctx, None)
            if p.formulas:
                math_jobs.append((i, pool.submit(ask_math, p)))
        done_first = {key: _Done(raw) for key, raw in figures.items()}
        chain_jobs = [pool.submit(chain, fig_jobs.get(digest_first[digest]) or done_first[digest_first[digest]], items)
                      for digest, items in by_digest.items()]
        for key, job in fig_jobs.items():
            figures[key] = job.result()
        for job in chain_jobs:
            figures.update(job.result())
        for i, job in math_jobs:
            maths[i] = job.result()
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    pool.shutdown()

    # 분당 한도에 걸린 것은 하나씩 한 번 더 (한꺼번에 부르면 다시 걸리기 쉽다)
    for key, raw in list(figures.items()):
        if raw.get("failed_reason") == figure_describe.RATE_LIMITED:
            f, ctx, digest = where[key]
            previous = base_of(figures.get(digest_first[digest])) if digest else None
            figures[key] = ask(f, ctx, previous)
    for i, (described, failed) in list(maths.items()):
        if figure_describe.RATE_LIMITED in (failed or ""):
            maths[i] = ask_math(pages[i])
    return figures, maths


class _Done:
    """이미 받아 둔 답을 일(future)처럼 돌려준다. (처음 그림은 혼자 먼저 불러 일이 따로 없다)"""

    def __init__(self, value):
        self.value = value

    def result(self):
        return self.value


def run(pdf_path: str, lecture: str, ai_time_budget: float = AI_TIME_BUDGET_SECONDS) -> dict:
    """ai_time_budget: AI를 부를 수 있는 시간(초). 시험에서 0으로 주면 처음부터 AI를 부르지 않는다."""
    started = time.monotonic()
    time_message = time_limit_message(ai_time_budget)
    pages = extract(pdf_path)
    # 스크린리더가 잘못 읽기 쉬운 약어·그리스 문자: 사전 → (키가 있으면) 강의 하나에 AI 한 번
    glossary = build_glossary([(p.number, p.text) for p in pages], lecture)
    out_pages, n_tab, n_fig, n_math, n_deco = [], 0, 0, 0, 0
    filtered = defaultdict(set)          # 이유 → 서로 다른 그림 열쇠 (같은 로고가 50쪽에 나와도 1개)
    filtered_pages = defaultdict(set)    # 이유 → 쪽 번호
    # 그림 지문 → {"raw": AI 설명(대조 전), "fig": 그림으로 처음 나온 곳, "deco": 장식으로 처음 나온 곳}
    # AI 설명이 실패한 결과는 넣지 않는다 (같은 그림이 다시 나오면 다시 시도)
    cache: dict[str, dict] = {}
    # 원본 이미지 지문 → 그 원본으로 처음 설명한 (장식이 아닌) 그림 {"key": 잘라 낸 그림 지문, "page", "no", "summary", "detail"}
    # AI 설명이 실패한 그림은 넣지 않는다 (실패한 설명을 앞 설명으로 주지 않게)
    origins: dict[str, dict] = {}
    groups: dict = {}   # _base_group 의 묶음 기록 (_prefetch_ai 와 같은 순서로 불러 같은 묶음을 얻는다)
    # 다시 해도 안 될 실패(틀린 키, 연결 안 됨)가 나거나 시간 한도를 넘으면 이유가 담긴다. 담긴 뒤로는 AI를 부르지 않는다
    # (그림과 수식은 따로 센다: 그림 설명이 실패해도 수식 뜻 고르기는 될 수 있고, 그 반대도 그렇다)
    figure_gave_up: list[str] = []
    math_gave_up: list[str] = []

    lock = threading.Lock()

    def check_time():
        if time.monotonic() - started > ai_time_budget:
            with lock:   # AI를 한꺼번에 부르므로 여러 곳에서 동시에 볼 수 있다
                for gave_up in (figure_gave_up, math_gave_up):
                    if time_message not in gave_up:
                        gave_up.append(time_message)

    fetched, fetched_math = _prefetch_ai(pages, lecture, check_time, figure_gave_up, math_gave_up)
    limited_pages: set[int] = set()   # 시간 한도로 AI를 부르지 못한 그림·수식이 있는 쪽

    for i, p in enumerate(pages):
        ctx = _ctx(pages, i, lecture)
        for reason, keys in p.filtered.items():
            filtered[reason] |= keys
            filtered_pages[reason].add(p.number)
        tables = []
        for t in p.tables:
            n_tab += 1
            info = summarize(t.rows, t.caption, p.title)
            tables.append({"no": n_tab, "rows": t.rows, **info})

        figures, decorations, ai_failed = [], [], []
        for f in p.figures:
            key = hashlib.sha256(f.png).hexdigest()
            entry = cache.get(key)
            group = _base_group(f, groups)
            origin = origins.get(group) if group else None
            if origin is not None and origin["key"] == key:
                origin = None   # 처음 그림과 똑같은 그림: same_as 로 알린다
            previous = {k: origin[k] for k in ("summary", "detail")} if origin else None
            if entry:
                raw = entry["raw"]
            elif key in fetched:      # 미리 받아 둔 답은 한 번만 쓴다 (실패한 그림이 다시 나오면 아래에서 다시 부른다)
                raw = fetched.pop(key)
                if previous is None:
                    raw = {**raw, "changes": ""}
            else:
                check_time()
                raw = _ask_figure(f, ctx, previous, figure_gave_up)
            failed = raw.get("failed_reason")
            # 같은 원본 이미지를 앞에서 설명했으면, AI를 부르지 못했어도 그 설명을 옮겨 쓴다 ('그래프 또는 그림'으로만 두지 않는다)
            reused = bool(failed and origin)
            if reused:
                raw = {**raw, "summary": origin["summary"], "detail": origin["detail"], "kind": origin["kind"],
                       "decorative": False}
            d = _check_figure({k: v for k, v in raw.items() if k != "failed_reason"}, f, p, ctx)
            if reused:
                # 이 그림 자체의 AI 설명은 실패했으므로 이유를 남기고(시간 한도는 맨 위에 한 번 알리므로 빼고), 캐시에는 넣지 않는다
                # (같은 그림이 다시 나오면 그때는 다시 불러 볼 수 있게)
                why = "" if time_message in failed else f" ({failed})"
                d["note"] = (f"{origin['page']}쪽 {josa('그림 ' + str(origin['no']), '과와')} 같은 원본 그림이라 그 설명을 "
                             f"옮겼습니다. 이 그림에 더해진 표시(화살표·강조 상자 등)는 AI 없이 확인하지 못했으니 원본 그림을 "
                             f"확인해 주세요.{why}")
            elif failed and time_message in failed:
                d["note"] = LIMIT_FIGURE_NOTE
            if entry is None and not failed:
                entry = cache[key] = {"raw": raw, "fig": None, "deco": None}
            if reused:
                failed = None   # 설명을 옮겼으므로 쪽 알림(처리하지 못함)으로는 올리지 않는다
            if d.get("decorative"):
                n_deco += 1
                first = entry["deco"] if entry else None
                decorations.append({"no": n_deco, "kind": d.get("kind", "기타"), "summary": d.get("summary", ""),
                                    "detail": d.get("detail", ""), "warn": d["warn"], "same_as": first,
                                    # 앞에서 본 장식 그림이면 이미지를 다시 싣지 않는다 (내려받기 HTML이 커지지 않게)
                                    "img": "" if first else _png_url(f.png)})
                if entry is not None and first is None:
                    entry["deco"] = {"page": p.number, "no": n_deco}
                continue
            n_fig += 1
            first = entry["fig"] if entry else None
            if entry is not None and first is None:
                entry["fig"] = {"page": p.number, "no": n_fig}
            if failed:
                ai_failed.append((n_fig, failed))
            elif group and group not in origins and not reused:
                origins[group] = {"key": key, "page": p.number, "no": n_fig, "kind": d.get("kind", "기타"),
                                            "summary": d.get("summary", ""), "detail": d.get("detail", "")}
            based_on = {"page": origin["page"], "no": origin["no"]} if origin else None
            figures.append({"no": n_fig, "caption": f.caption, "inner_text": f.inner_text,
                            "img": _png_url(f.png), **d, "same_as": first, "based_on": based_on})

        # 뜻이 갈리는 기호(|A|, ≡ …)는 이 쪽의 글을 보고 후보 중에서 고른다. 쪽마다 AI를 한 번만 부른다.
        if i in fetched_math:
            described, math_failed = fetched_math[i]
        else:
            check_time()
            described, math_failed = describe_formulas([m.latex for m in p.formulas], p.text, lecture, math_gave_up)
        formulas = []
        for m, d in zip(p.formulas, described):
            n_math += 1
            # 글꼴 문제로 깨진 글자가 든 수식은 그 수식 옆에도 '확인 필요'로 알린다 (쪽 알림만으로는 어느 읽기가 틀렸는지 모른다)
            broken = [f"{b}(글꼴 문제로 깨진 글자)" for b in p.broken_glyphs if b in m.latex or b in m.source]
            if broken:
                d = {**d, "unknown": list(d.get("unknown", [])) + broken}
            # label: 수식 바로 위에 적힌 이름 ('버블 정렬의 비교 횟수'). 제목에 넣어 무엇의 식인지 먼저 듣게 한다
            formulas.append({"no": n_math, "source": m.source, "label": m.label, **d})

        notices = [{"level": "error", "message": e, "items": []} for e in p.errors]
        if math_failed:
            names = ", ".join(f"수식 {m['no']}" for m in formulas if m["chosen_by"] == "neutral")
            if time_message in math_failed:   # 시간 한도: 긴 이유는 결과 맨 위에 한 번만 (ai_time_limit)
                limited_pages.add(p.number)
                notices.append(_limit_notice(names, "뜻이 여러 가지인 기호를 AI로 고르지 못해 기본 읽기로 읽었습니다. "
                                                    "'다른 읽기 후보'를 함께 들어 주세요."))
            else:
                notices.append({"level": "error", "items": [],
                                "message": f"{names}에 뜻이 여러 가지인 기호가 있는데, AI로 뜻을 고르지 못해 "
                                           f"기본 읽기로 읽었습니다. ({math_failed}) "
                                           "각 수식의 '다른 읽기 후보'와 원본 PDF를 함께 확인해 주세요."})
        limited = [(no, why) for no, why in ai_failed if time_message in why]
        ai_failed = [(no, why) for no, why in ai_failed if time_message not in why]
        if limited:
            limited_pages.add(p.number)
            notices.append(_limit_notice(", ".join(f"그림 {no}" for no, _ in limited),
                                         "AI 설명 없이 그림 속 글자만 보여 드립니다. 원본 PDF의 그림을 확인해 주세요."))
        if ai_failed:
            names = ", ".join(f"그림 {no}" for no, _ in ai_failed)
            reasons = " / ".join(dict.fromkeys(why for _, why in ai_failed))
            notices.append({"level": "error", "items": [],
                            "message": f"{names}의 AI 설명을 만들지 못해 그림 속 글자만 보여 드립니다. ({reasons}) "
                                       "원본 PDF의 그림을 직접 확인해 주세요."})
        if p.fragments:
            notices.append({"level": "check", "message": FRAGMENT_MESSAGE, "items": p.fragments})
        if p.unsure_bullet:
            notices.append({"level": "check", "message": BULLET_MESSAGE, "items": p.unsure_bullet})
        if p.broken_glyphs:
            notices.append({"level": "check", "message": BROKEN_GLYPH_MESSAGE, "items": p.broken_glyphs})

        if tables or figures or formulas or decorations or notices:
            out_pages.append({"number": p.number, "title": p.title, "terms": glossary["by_page"].get(p.number, []),
                              "tables": tables,
                              "figures": figures, "formulas": formulas,
                              "decorations": decorations, "notices": notices})

    # 시간 한도로 AI 없이 처리한 것이 있으면 결과 맨 위에 이유와 할 일(PDF 나누기)을 한 번 알린다
    ai_time_limit = {"message": time_message, "pages": sorted(limited_pages)} if limited_pages else None
    return {"lecture": lecture, "pages": out_pages, "n_tables": n_tab, "n_figures": n_fig,
            "n_formulas": n_math, "n_decorations": n_deco, "n_pages": len(pages), "ai_time_limit": ai_time_limit,
            "glossary": glossary["terms"], "glossary_notice": glossary["notice"],
            "filtered": [{"reason": r, "count": len(k), "pages": sorted(filtered_pages[r])}
                         for r, k in sorted(filtered.items(), key=lambda x: -len(x[1]))]}
