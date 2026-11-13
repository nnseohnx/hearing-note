# 환경 변수 목록

실제 값(키, 주소)은 이 문서와 저장소에 **절대 적지 않습니다.** 이름과 용도, 예시 형식만 적습니다.
모든 변수는 **선택**입니다. 하나도 넣지 않아도 내 컴퓨터에서 실행됩니다.

## Core (파이썬)

저장소 맨 위 또는 `core/` 폴더의 `.env` 파일에 넣습니다. (`.env.example`을 복사해서 사용)

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `ANTHROPIC_API_KEY` | Claude로 그림 설명을 만들 때 쓰는 키. 둘 다 있으면 Claude를 먼저 씀 | `sk-ant-` 로 시작하는 글자 |
| `CLAUDE_MODEL` | 사용할 Claude 모델 이름 | `claude-sonnet-4-5` |
| `GEMINI_API_KEY` | Gemini로 그림 설명을 만들 때 쓰는 키 | 영문·숫자로 된 긴 글자 |
| `GEMINI_MODEL` | 사용할 Gemini 모델 이름 | `gemini-2.5-flash` |
| `HEARING_NOTE_OUTPUT_DIR` | 내려받기용 결과 HTML을 저장할 폴더. 없으면 `core/output` | 폴더 경로 |
| `HEARING_NOTE_MAX_UPLOAD_MB` | 올릴 수 있는 PDF 최대 크기(MB). 없으면 250 | 숫자 |
| `HEARING_NOTE_AIHUB_DIR` | AI Hub 차트 데이터(`목록.csv`)가 있는 폴더. 없으면 `data/aihub`, `data/charts` 순서로 찾음 | 폴더 경로 |

## Backend (Spring Boot)

실행하는 터미널의 환경 변수로 넣습니다.

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `HEARING_NOTE_CORE_URL` | Core 서버 주소. 없으면 내 컴퓨터의 8000번 | `http://호스트:포트` |
| `HEARING_NOTE_CORE_TIMEOUT_SECONDS` | Core 응답을 기다리는 시간(초). 없으면 600 | 숫자 |
| `HEARING_NOTE_REQUIRE_AUTH` | `true`이면 Bearer 토큰이 없는 요청을 막음. 없으면 `false` | `true` 또는 `false` |
| `SERVER_PORT` | Backend가 쓰는 포트. 없으면 8080 | 숫자 |

## Frontend (React)

`frontend/.env` 파일에 넣습니다. (`frontend/.env.example`을 복사해서 사용)

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `VITE_API_BASE_PATH` | 화면이 부르는 Backend 주소의 앞부분. 없으면 `/api/tools/hearing-note` | `/api/...` |
| `VITE_ROUTE_BASE_PATH` | 화면 주소의 앞부분. 없으면 `/tools/hearing-note` | `/tools/...` |
| `VITE_DEV_BACKEND_URL` | 개발 서버가 `/api` 요청을 넘겨줄 Backend 주소. 없으면 내 컴퓨터의 8080번 | `http://호스트:포트` |
| `VITE_TOKEN_STORAGE_KEY` | 브라우저 저장소에서 로그인 토큰을 찾을 때 쓰는 이름 (**확인 필요**) | 영문 글자 |
