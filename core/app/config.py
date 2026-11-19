"""설정 모음: 폴더 위치와 환경변수.

비밀값(API 키)과 주소는 코드에 직접 쓰지 않고 환경변수(.env)에서 읽는다.
값을 쓸 때마다 읽도록 함수로 만들었다. (테스트에서 환경변수를 바꿔 볼 수 있게)
"""
import os
import pathlib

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
