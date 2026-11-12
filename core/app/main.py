"""들리는 강의노트 Core — 로컬 단독 실행용 FastAPI 진입점.

이 Core 는 새 로직을 만들지 않는다. 저장소 맨 위의 hearing_note/ 패키지를 그대로 불러와 쓴다
(계획 문서에서 말하는 "나중에 core/app/services/ 로 그대로 옮기기"의 중간 단계 — 지금은
새 패키지를 만드는 대신 가져다 쓰기만 해서, 로직이 두 곳으로 갈라지는 것을 막는다.)
그래서 저장소 맨 위 폴더를 sys.path 에 먼저 넣는다.
"""
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]  # core/app/main.py -> core/ -> 저장소 맨 위
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO_ROOT / ".env")  # 저장소 맨 위의 .env (ANTHROPIC_API_KEY 등) 재사용

from fastapi import FastAPI  # noqa: E402

from app.routers.convert import router as convert_router  # noqa: E402

app = FastAPI(title="Hearing Note Core")
app.include_router(convert_router)
