# 환경 변수 목록

실제 값(키, 주소)은 이 문서와 저장소에 **절대 적지 않습니다.** 이름과 용도, 예시 형식만 적습니다.
모든 변수는 **선택**입니다. 하나도 넣지 않아도 내 컴퓨터에서 실행됩니다.

## Core (파이썬)

저장소 맨 위 또는 `core/` 폴더의 `.env` 파일에 넣습니다. (`.env.example`을 복사해서 사용)

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `ANTHROPIC_API_KEY` | Claude로 그림 설명을 만들고, 수식에서 뜻이 여러 가지인 기호의 뜻을 고르고, 용어 사전에 없는 약어의 뜻을 붙일 때 쓰는 키. 없으면 그림은 그림 속 글자만 보여 주고, 수식은 기본 읽기에 "확인 필요"를 붙이고, 사전에 없는 약어는 3글자 이하만 글자를 하나씩 읽어 보여 줌 | `sk-ant-` 로 시작하는 글자 |
| `CLAUDE_MODEL` | 사용할 Claude 모델 이름. 없으면 `claude-haiku-5-5` | `claude-haiku-5-5` |
| `HEARING_NOTE_OUTPUT_DIR` | 내려받기용 결과 HTML을 저장할 폴더. 없으면 `core/output`. 결과 번호 이름(16진수 10자.html)의 파일은 하루가 지나면 지움 | 폴더 경로 |
| `HEARING_NOTE_CORE_TIMEOUT_SECONDS` | Backend가 Core를 기다리는 시간(초, Backend와 같은 값). Core는 이 값에서 250초를 뺀 시간(최소 60초)까지만 AI를 부름. 없으면 600 | 숫자 |
| `HEARING_NOTE_MAX_UPLOAD_MB` | 올릴 수 있는 PDF 최대 크기(MB). 없으면 250 | 숫자 |
| `HEARING_NOTE_AIHUB_DIR` | AI Hub 차트 데이터(`목록.csv`)가 있는 폴더. 없으면 `data/charts`, `data/aihub`, 저장소 맨 위 폴더 순서로 찾음 | 폴더 경로 |
| `HEARING_NOTE_REPORT_EMAIL` | 결과 화면과 내려받기 HTML의 "오류 신고" 메일을 받을 주소(예: 장애학생지원센터 공용 주소). 없거나 메일 주소 모양이 아니면 받는 사람 없이 메일 창이 열림 | `이름@도메인` |

## Backend (Spring Boot)

실행하는 터미널의 환경 변수로 넣습니다.

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `HEARING_NOTE_CORE_URL` | Core 서버 주소. 없으면 내 컴퓨터의 8000번 | `http://호스트:포트` |
| `HEARING_NOTE_CORE_TIMEOUT_SECONDS` | Core 응답을 기다리는 시간(초). 없으면 600. **Core도 이 값을 읽어** AI를 부를 시간 한도(이 값 − 250초, 최소 60초)를 정하므로, 바꾸면 Core의 `.env`에도 같은 값을 넣기 | 숫자 |
| `HEARING_NOTE_REQUIRE_AUTH` | `true`이면 Bearer 토큰이 없는 요청을 막음. 없으면 `false` | `true` 또는 `false` |
| `SERVER_PORT` | Backend가 쓰는 포트. 없으면 8080 | 숫자 |

## Frontend (React)

`frontend/.env.local` 파일에 넣습니다. (`frontend/.env.example`을 복사해서 사용, `frontend/.env`도 읽음)

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `VITE_API_BASE_PATH` | 화면이 부르는 Backend 주소의 앞부분. 없으면 `/api/tools/hearing-note` | `/api/...` |
| `VITE_ROUTE_BASE_PATH` | 화면 주소의 앞부분. 없으면 `/tools/hearing-note` | `/tools/...` |
| `VITE_DEV_BACKEND_URL` | 개발 서버가 `/api` 요청을 넘겨줄 Backend 주소. 없으면 내 컴퓨터의 8080번 | `http://호스트:포트` |
| `VITE_TOKEN_STORAGE_KEY` | 브라우저 저장소에서 로그인 토큰을 찾을 때 쓰는 이름. 없으면 `accessToken` (**확인 필요**) | 영문 글자 |
