"""설정 모음: 폴더 위치와 환경변수.

비밀값(API 키)과 주소는 코드에 직접 쓰지 않고 환경변수(.env)에서 읽는다.
값을 쓸 때마다 읽도록 함수로 만들었다. (테스트에서 환경변수를 바꿔 볼 수 있게)
"""
import logging
import os
import pathlib
import re

from dotenv import load_dotenv

CORE_DIR = pathlib.Path(__file__).resolve().parent.parent   # core/
REPO_ROOT = CORE_DIR.parent                                 # 저장소 맨 위 폴더
APP_DIR = CORE_DIR / "app"

# .env 는 저장소 맨 위 또는 core/ 어디에 두어도 된다. (먼저 읽은 값이 우선)
load_dotenv(REPO_ROOT / ".env")
load_dotenv(CORE_DIR / ".env")


def output_dir() -> pathlib.Path:
    """내려받기용 결과 HTML을 저장하는 폴더."""
    path = pathlib.Path(os.getenv("HEARING_NOTE_OUTPUT_DIR") or CORE_DIR / "output")
    path.mkdir(parents=True, exist_ok=True)
    return path


def max_upload_bytes() -> int:
    """올릴 수 있는 PDF의 최대 크기(바이트). 기본 250MB."""
    return int(os.getenv("HEARING_NOTE_MAX_UPLOAD_MB") or 250) * 1024 * 1024


# 오류 신고 받는 주소로 쓸 수 있는 모양: 이름@도메인.끝. 메일 링크(mailto:)를 깨뜨리는 글자(공백, ?, &, #, %, 따옴표, <>, 쉼표 등)는 받지 않는다.
_REPORT_EMAIL = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")


def report_email() -> str:
    """오류 신고 메일을 받을 주소. 환경변수 HEARING_NOTE_REPORT_EMAIL 에서 읽는다.
    비어 있으면 빈 글자: 신고 링크는 받는 사람 없이 열려 사용자가 직접 정한다.
    모양이 틀리면 쓰지 않고 기록에 경고를 남긴다. (주소 값은 기록하지 않는다)"""
    value = (os.getenv("HEARING_NOTE_REPORT_EMAIL") or "").strip()
    if value and not _REPORT_EMAIL.fullmatch(value):
        logging.getLogger("hearing_note").warning(
            "HEARING_NOTE_REPORT_EMAIL 의 모양이 메일 주소가 아니라서 쓰지 않습니다. (예: help@example.ac.kr)")
        return ""
    return value


def core_timeout_seconds() -> int:
    """Backend가 Core의 응답을 기다리는 시간(초). Backend와 같은 환경변수를 읽는다. 기본 600초.
    Core는 이 시간 안에 끝나도록 AI를 부를 시간 한도를 정한다(pipeline.ai_time_budget)."""
    try:
        return int(os.getenv("HEARING_NOTE_CORE_TIMEOUT_SECONDS") or 600)
    except ValueError:   # 숫자가 아니면 Backend처럼 기본값으로
        return 600


def aihub_candidates() -> list[pathlib.Path]:
    """AI Hub 차트 데이터(목록.csv)가 있을 수 있는 폴더. 앞에서부터 찾는다."""
    found = []
    if os.getenv("HEARING_NOTE_AIHUB_DIR"):
        found.append(pathlib.Path(os.environ["HEARING_NOTE_AIHUB_DIR"]))
    return found + [REPO_ROOT / "data" / "charts", REPO_ROOT / "data" / "aihub", REPO_ROOT]
