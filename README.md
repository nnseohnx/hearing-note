# 들리는 강의노트 (hearing-note)

강의자료 PDF 속 **표·그래프·수식을 말로 바꿔 주는 웹 서비스**입니다.
시각장애 학생이 평소 쓰는 스크린리더(NVDA, 센스리더, VoiceOver)로 바로 탐색할 수 있게 만들었습니다.

팀: 너의 목소리가 보이조

---

## 1. 도구 개요

- **목적:** 강의자료를 올리면 그림·표·수식을 스크린리더로 바로 탐색할 수 있는 접근성 HTML로 바꿔 줍니다.
- **주요 사용자:** 스크린리더를 쓰는 시각장애 대학생, 저시력 학생, 대체자료를 만드는 장애학생지원센터 담당자
- **제공 기능**

| 대상 | 하는 일 | AI 키 필요? |
|---|---|---|
| **표** | 크기, 머리글, 가장 큰 값과 작은 값을 먼저 요약하고 진짜 HTML 표(머리글 포함)로 보여 줍니다. 한 줄씩 문장으로 듣기도 됩니다. | 필요 없음 |
| **그래프·그림** | 그래프 종류, 축, 추세, 핵심 값을 설명하고 읽은 값을 표로 정리합니다. 원본에 없는 숫자는 **"확인 필요"**로 표시합니다. 같은 원본 그림에 화살표·강조 상자만 더한 그림은 앞 그림과 달라진 점부터 말하고, 처음 설명으로 가는 링크를 붙입니다. | 있으면 Claude가 설명, 없으면 그림 속 글자만 표시 |
| **수식** | 한국어로 읽어 주고, 구조를 탐색할 수 있는 MathML을 함께 줍니다. `\|A\|`처럼 뜻이 여러 가지인 기호는 그 쪽의 글을 보고 규칙이 만든 후보 중에서 고르고 **"맥락으로 고름"**으로 표시합니다. | 없어도 읽음. 있으면 Claude가 후보 중에서 고르고, 없으면 기본 읽기 + **"확인 필요"** |
| **그래프 소리로 듣기** | 그래프 값 표의 숫자를 음 높이로 들려줍니다(큰 값은 높은 음, 왼쪽 귀에서 오른쪽 귀로). 누를 때만 소리가 나고, 시작 전과 끝난 뒤에 무엇을 들려주는지·가장 높은/낮은 음이 무엇인지 알려 줍니다. | 필요 없음 (이미 만든 값 표를 씀) |
| **용어 읽기 도우미** | 스크린리더가 잘못 읽기 쉬운 영어 약어·그리스 문자(RNN을 "런", σ를 건너뜀)를 모아 읽는 법과 뜻을 표로 보여 주고, 쪽마다 "이 쪽의 용어"를 적습니다. 자주 쓰는 약어·그리스 문자는 사전으로 붙입니다. | 없어도 사전·글자 읽기로 동작. 있으면 사전에 없는 약어만 강의 하나에 한 번 Claude가 뜻을 붙임 |
| **내려받기** | 결과를 파일 하나짜리 접근성 HTML로 내려받습니다. | 필요 없음 |

| 항목 | 내용 |
|---|---|
| 정식 이름 | 스크린리더 친화형 강의자료 변환 에이전트: 맥락 기반 그림 설명, 표 구조화, 수식 한국어 변환 |
| 기간 | 2026.11.05 ~ 12.04 (4일 단위 스프린트 8회) |
| 지도 / 멘토 | 김도헌 교수님 / ㈜플랜아이 |
| 중요 날짜 | 11.20 MVP(필수 기능 통합) · 12.01 기능 동결 · 12.04 최종 발표 |

**목표 수치:** 그림 요약 일치율 80% · 표 구조 일치율 90% · MathML 변환 90% · 접근성 검사 치명 오류 0건 · 사용자 과제 성공률 80%

👉 배경, 시스템 구성, 일정, WBS, 위험 대응은 **[프로젝트 수행 계획](docs/PROJECT_PLAN.md)** 에 정리했습니다.

## 2. 축 구성

- [x] **Frontend** (`frontend/`): 화면. React + TypeScript + Vite
- [x] **Backend** (`backend/`): 화면과 Core를 이어 주는 서버. Java + Spring Boot
- [x] **Core** (`core/`): PDF 분석과 설명 만들기. Python + FastAPI

```
브라우저(Frontend) ──/api/tools/hearing-note/...──▶ Backend ──/v1/...──▶ Core
```

화면은 항상 Backend만 부르고, Core를 직접 부르지 않습니다. 주소와 응답 모양은 [API_SPEC.md](API_SPEC.md)에 있습니다.

## 3. 빌드·실행

### 한 번에 실행하기 (Windows)

1. 아래 세 가지를 설치합니다.
   - **Python 3.11.x** (3.12는 안 됩니다)
   - **Node.js 22.x LTS**
   - **JDK 17** (예: `winget install EclipseAdoptium.Temurin.17.JDK`)
2. 이 폴더에서 **`실행.bat`을 더블클릭**합니다.
   - 처음 실행할 때 필요한 라이브러리를 자동으로 설치합니다(몇 분 걸립니다).
   - 창이 3개 열리고(Core, Backend, Frontend), 30초 뒤 브라우저에서 http://localhost:5173/ 이 열립니다.
   - 창을 닫으면 그 서버가 꺼집니다.
3. `samples` 폴더의 예시 PDF를 올려 봅니다. `samples/강의예시/`에 연습용 강의자료가 있습니다.

필요한 프로그램이 다 있는지만 확인하려면 터미널에서 `실행.bat check`를 실행합니다.

### Frontend

- Node.js: 22.x LTS, npm
- 명령 (`frontend` 폴더에서)

```bash
npm ci
```

```bash
npm run build
```

```bash
npm run lint
```

```bash
npm run dev
```

### Backend

- Java 17, Spring Boot 3.3.10, Gradle(저장소에 들어 있는 `gradlew` 사용)
- `JAVA_HOME`이 JDK 17을 가리켜야 합니다.
- 명령 (`backend` 폴더에서. Mac/Linux는 `./gradlew`)

```bash
.\gradlew.bat clean build
```

```bash
.\gradlew.bat bootRun
```

### Core

- Python 3.11.x, Poetry
- 명령 (`core` 폴더에서. Mac/Linux는 `py -3.11 -m poetry` 대신 `poetry`)

```bash
py -3.11 -m poetry install
```

```bash
py -3.11 -m poetry run pytest
```

```bash
py -3.11 -m poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

축마다 더 자세한 설명은 [frontend/README.md](frontend/README.md), [backend/README.md](backend/README.md), [core/README.md](core/README.md)에 있습니다.
실제로 돌려 본 결과는 [TEST_RESULT.md](TEST_RESULT.md)에 적습니다.

## 4. 환경 변수

모두 **선택**입니다. 하나도 넣지 않아도 실행됩니다. 실제 값은 저장소에 올리지 않습니다.
전체 목록과 예시 형식은 [ENV.template.md](ENV.template.md)에 있습니다.

| 변수명 | 설명 | 예시 형식 |
|--------|------|-----------|
| `ANTHROPIC_API_KEY` | (Core) Claude로 그림 설명을 만들고, 수식에서 뜻이 여러 가지인 기호의 뜻을 고를 때 쓰는 키 | `sk-ant-` 로 시작하는 글자 |
| `CLAUDE_MODEL` | (Core) 사용할 Claude 모델 이름. 없으면 `claude-haiku-5-5` | 모델 이름 |
| `HEARING_NOTE_CORE_URL` | (Backend) Core 서버 주소 | `http://호스트:포트` |
| `HEARING_NOTE_CORE_TIMEOUT_SECONDS` | (Backend, Core) Backend가 Core를 기다리는 시간(초, 기본 600). Core는 이 값 − 250초까지만 AI를 부르므로 두 곳에 같은 값을 넣기 | 숫자 |
| `HEARING_NOTE_REQUIRE_AUTH` | (Backend) `true`이면 Bearer 토큰이 없는 요청을 막음 | `true` 또는 `false` |
| `VITE_API_BASE_PATH` | (Frontend) 화면이 부르는 Backend 주소의 앞부분 | `/api/...` |

### AI 그래프 설명 켜기 (선택)

1. `.env.example`을 복사해서 이름을 `.env`로 바꿉니다.
2. `ANTHROPIC_API_KEY`에 Claude API 키를 넣습니다. (console.anthropic.com 에서 발급, 사용한 만큼 요금이 나옵니다)
3. Core 서버를 다시 켭니다.

> `.env`는 `.gitignore`에 들어 있어서 깃허브에 올라가지 않습니다. 키를 코드에 직접 쓰지 마세요.

## 5. 외부 의존성

- **DB:** 없음. 변환 결과 HTML만 `core/output/` 폴더에 파일로 저장하고, 하루가 지난 결과는 다음 변환 때 지웁니다. 올린 원본 PDF는 변환이 끝나면 바로 지웁니다.
- **Core/API:** 그림 설명을 만들 때와, 수식에서 뜻이 여러 가지인 기호의 뜻을 고를 때만 외부 AI API를 부릅니다(Anthropic의 Claude API, 선택).
  그림은 서로 다른 그림마다 한 번(그림, 캡션, 그 쪽과 앞뒤 쪽의 글. 같은 원본 그림을 다시 쓴 그림이면 처음 그림의 설명도) 보내고,
  똑같은 그림이 다시 나오면 부르지 않습니다. 수식은 그런 기호가 있는 쪽마다 한 번(그 쪽의 글) 보냅니다. 키가 없으면 부르지 않습니다.
- **기타:** PDF를 읽는 데 PyMuPDF를 씁니다. PyMuPDF는 AGPL 라이선스이므로 서비스에 넣어도 되는지 **확인 필요**입니다.

---

## 시각장애 사용자를 위해 지킨 것

- **제목 구조:** 쪽은 제목2, 표·그림·수식은 제목3입니다. 스크린리더 사용자는 제목 이동(H 키)으로 가장 많이 탐색합니다.
- **표 구조:** `caption`, `th scope`를 넣어서 칸을 이동할 때 머리글을 함께 읽어 줍니다.
- **요약 먼저, 자세히는 펼쳐서:** 상세 설명은 `details`(펼치기) 안에 넣었습니다.
- **앱이 스스로 말하지 않습니다:** 스크린리더와 소리가 겹치지 않게 했습니다. '읽어주기'는 저시력 사용자를 위한 선택 기능이고 기본은 꺼져 있습니다.
- **저시력 사용자 지원:** 고대비(검정 바탕에 노란 글자), 글자 크기 최대 2배, 큰 버튼(44px), 잘 보이는 키보드 초점을 넣었습니다. 설정은 다음에도 유지됩니다.
- **키보드만으로 모두 사용 가능:** "본문 바로가기" 링크가 있습니다.
- **화면이 바뀔 때:** 새 화면의 제목으로 초점을 옮겨서 스크린리더가 바로 읽기 시작합니다.
- **진행 상태 알림:** "처리 중", "변환이 끝났습니다. 표 1개, 그림 3개…" 같은 안내는 알림 영역 하나로만 조용히(`aria-live="polite"`) 알립니다. 읽던 내용을 끊지 않습니다.

## 폴더 구조

```
tool-manifest.json          도구 정보 (이름, 축 구성, 희망 주소, 환경변수 이름)
API_SPEC.md                 주소와 응답 모양
ENV.template.md             환경변수 이름과 예시 형식
TEST_RESULT.md              빌드·테스트를 실제로 돌린 결과
실행.bat                    서버 3개를 한 번에 켜기 (Windows)
frontend/                   화면 (React)
  src/pages, components, api, types, routes, styles
backend/                    화면과 Core를 이어 주는 서버 (Spring Boot)
  src/main/java, src/test/java
core/                       PDF 분석과 설명 (FastAPI)
  app/main.py, routers/, schemas/, services/, tools/
  tests/                    자동 테스트
data/                       테스트 강의자료·정답표·평가 결과 (data/README.md 참고)
docs/                       수행 계획, 주차별 체크리스트, 수식 읽기 규칙
samples/                    예시 PDF (강의예시/: 연습용 강의자료 + 정답 목록표)
```

## 할 일과 일정

주차별 체크리스트는 [`docs/`](docs/) 폴더에 있습니다.

- [1주차 체크리스트 (11/5 ~ 11/11)](docs/1주차_체크리스트.md)
- [프로젝트 수행 계획](docs/PROJECT_PLAN.md)
