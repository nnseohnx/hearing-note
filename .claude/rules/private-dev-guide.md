# 비공개 개발 지침 (외부 반출 금지)

> **이 파일은 밖으로 나가면 안 됩니다.**
> 협력사에서 받은 "싱크인사이트 외부 도구 개발 및 SR 요청 가이드 v1.0"을 우리 프로젝트에 맞게 요약한 것입니다.
>
> - Claude Code는 `.claude/rules/` 안의 파일을 자동으로 읽습니다. 다른 파일은 이 파일을 가리키지 않으므로,
>   **저장소를 공개하기 전에 이 파일 하나만 지우면** 지침이 사라집니다.
> - 파일만 지우면 예전 커밋 기록에는 내용이 남습니다. 공개 방법은 맨 아래 "저장소를 공개할 때"를 따르세요.
> - 이 파일의 문장이나 가이드 문서 이름을 README, docs/, 코드 주석, 커밋 메시지, PR 설명에 옮겨 적지 마세요.
>   (가이드를 따른 **결과물**인 폴더 구조, tool-manifest.json, API_SPEC.md 등은 올려도 됩니다.)

## 1. 왜 필요한가

이 프로젝트의 결과물은 싱크인사이트 서비스의 "도구"로 SR(서비스 요청) 제출될 수 있다.
제출물은 **구조 → 보안 → 버전 → 빌드 → API** 순서로 검증받고, 기준에 맞지 않으면 반려된다.
그래서 코드를 쓸 때부터 아래 기준에 맞춘다. 이 지침은 CLAUDE.md의 작업 규칙·접근성 규칙에 **더해서** 적용한다.

## 2. 기술 기준 (버전을 바꾸지 말 것)

| 축 | 역할 | 기준 |
|---|---|---|
| Frontend | 화면, 컴포넌트 | React ^18.2.0, TypeScript ~5.7.2, Vite ^6.2.0, Tailwind CSS ^4.0.12(권장), Node.js 22.x LTS, **npm만** 사용 |
| Backend | API, 인증, Core 호출 | Java 17, Spring Boot 3.3.10, Gradle |
| Core | PDF 분석, AI 설명 | Python `>=3.11,<3.12`, FastAPI, Pydantic v2, Poetry(poetry-core), 대표 의존성은 fastapi·uvicorn·pydantic·httpx |

- 세 축 중 **하나 이상**에 실제로 돌아가는 소스가 있어야 한다. 우리 프로젝트의 핵심은 Core(파이썬)다.
- 모든 소스와 문서는 UTF-8. 파이썬에서 파일을 열 때는 `encoding="utf-8"`을 꼭 쓴다.
- Lock 파일: Frontend는 `package-lock.json`만(`yarn.lock`, `pnpm-lock.yaml` 금지), Core는 `poetry.lock`.
- 빌드·검증 명령
  - Frontend: `npm ci && npm run build && npm run lint`
  - Backend: `./gradlew clean build`, `./gradlew test`
  - Core: `poetry install` 뒤 README에 적은 실행·테스트 명령(`pytest`)
- 위 표에 없는 프레임워크나 큰 라이브러리를 새로 넣어야 하면 **먼저 사용자에게 말한다.** (사전 협의 대상)

## 3. 폴더 구조 (새로 만들 때 이 모양으로)

```
tool-manifest.json          필수. 맨 위 폴더에 둔다
README.md                   필수. 6번의 항목 순서대로
API_SPEC.md                 API가 있으면 필수
ENV.template.md             환경변수 이름·용도·예시 형식 (실제 값 금지)
TEST_RESULT.md              빌드·테스트 결과 기록
frontend/  README.md, package.json, package-lock.json, vite.config.ts, tsconfig.json
           src/ pages/ components/ api/ types/ routes/
backend/   README.md, build.gradle, settings.gradle
           src/main/java/...  src/test/java/...
core/      README.md, pyproject.toml, poetry.lock
           app/ main.py  routers/  schemas/  services/  tools/
```

Core 안에서의 역할 나누기:
- `routers/`: 주소(엔드포인트)만 정의. 계산은 하지 않고 services를 부른다.
- `schemas/`: 요청·응답 모양을 Pydantic v2 모델로 정의.
- `services/`: 실제 일(PDF 뽑기, 표 요약, 수식 읽기, 그림 설명, 숫자 검증).
- `tools/`: 평가·일괄 실행 같은 보조 도구.

## 4. 지금 코드의 구조 (세 축으로 옮김)

저장소는 세 축으로 나뉘어 있다: `frontend/`(React) → `backend/`(Spring Boot) → `core/`(FastAPI). Flask는 더 이상 쓰지 않는다.

- 기능 로직은 `core/app/services/` 안에 **웹 프레임워크와 무관한 순수 파이썬 함수**로 쓴다.
  `services/` 안에서 `fastapi`를 import하지 않는다. 주소는 `routers/`, 응답 모양은 `schemas/`에 둔다.
- Backend는 얇게 유지한다. 검사하고, Core를 부르고, 공통 응답으로 감싸는 일만 한다. 계산이나 설명 만들기를 Backend에 넣지 않는다.
- 응답 모양을 바꾸면 네 곳을 같이 고친다: `core/app/schemas/`, `API_SPEC.md`, `frontend/src/types/`, 내려받기용 `core/app/templates/result.html`.
- 화면 스타일은 두 곳에 같은 내용이 있다: `frontend/src/styles/`와 `core/app/static/style.css`(내려받기용 HTML). 한쪽을 바꾸면 다른 쪽도 바꾼다.
- 새 화면이나 새 주소를 추가하면 세 축 모두에 필요한지 먼저 확인하고, 한 번에 한 축씩 작게 고친다.
- 그림 설명, 수식 뜻 고르기(`math_context.py`), 용어 뜻 붙이기(`glossary.py`)는 Claude API만 쓰고, Anthropic 공식 SDK(`anthropic`)로 부른다. 그 밖의 HTTP 호출은 `httpx`를 쓴다(`requests` 금지). Python 3.12에서만 되는 문법은 쓰지 않는다(기준은 3.11).
- Flask, Jinja 화면, `requirements.txt`를 다시 들여오지 않는다. (Jinja는 내려받기용 HTML을 만드는 데만 쓴다)

## 5. API 규칙

- 브라우저(Frontend)는 항상 `/api`로 시작하는 주소로 **Backend만** 부른다. **Frontend가 Core를 직접 부르지 않는다.**
- 도구 실행 API의 희망 주소는 `/api/tools/hearing-note/...` 형태로 쓴다. 최종 주소는 싱크인사이트 팀이 정한다.
- 인증이 필요한 요청은 `Authorization: Bearer <access_token>`(JWT)을 전제로 한다. 토큰 값을 코드·문서·테스트에 적지 않는다.
- 응답은 싱크인사이트 팀이 지정한 **CommonResponse** 형식을 따른다. 응답 JSON 모양을 마음대로 새로 만들지 않는다.
  - 성공 데이터는 `data` 필드에 담는 것을 기본으로 하고(프론트에서는 `response.data.data`로 꺼낼 수 있음),
    예외 응답에는 `payload` 필드가 쓰일 수 있다.
  - API마다 성공·예외 응답에 어떤 필드를 쓰는지 `API_SPEC.md`에 적는다.
  - CommonResponse의 정확한 필드는 가이드에 없다. 모르면 지어내지 말고 "확인 필요"로 표시하고 사용자에게 알린다.
- 파일 업로드(`multipart/form-data`): `Content-Type` 헤더를 손으로 지정하지 않는다(브라우저·Axios가 boundary를 만든다).
  업로드 한도 기준은 파일당·요청당 250MB.
- Backend → Core 호출: Core 주소는 환경변수나 YAML 설정으로 넣는다(코드에 주소를 직접 쓰지 않기).
  일반 호출은 OpenFeign, 오래 걸리거나 스트리밍이면 WebClient. PDF 변환은 오래 걸리므로 WebClient가 맞다.

## 6. 꼭 있어야 하는 문서와, 같이 고쳐야 하는 것

**tool-manifest.json** (필수). 아래는 우리가 쓸 희망값이며 최종값은 싱크인사이트 팀이 정한다.
`axes`와 그 아래 항목은 **실제로 소스가 있는 축만** true로 쓴다. 실제 파일은 저장소 맨 위의 `tool-manifest.json`이며, 아래는 모양을 보여 주는 예시다.

```json
{
  "toolCode": "HEARING_NOTE",
  "toolName": "들리는 강의노트",
  "toolVersion": "1.0.0",
  "description": "강의자료 PDF의 표·그림·수식을 스크린리더용 설명과 접근성 HTML로 바꿔 주는 도구",
  "axes": { "frontend": true, "backend": true, "core": true },
  "frontend": { "routePath": "/tools/hearing-note", "menuName": "들리는 강의노트" },
  "backend": { "desiredBasePath": "/api/tools/hearing-note" },
  "environmentVariables": ["ANTHROPIC_API_KEY", "CLAUDE_MODEL"]
}
```

**README.md** 항목 순서: ① 도구 개요(목적, 주요 사용자, 제공 기능) ② 축 구성(Frontend/Backend/Core 체크)
③ 빌드·실행(축별 버전과 명령) ④ 환경 변수 표(변수명 | 설명 | 예시 형식) ⑤ 외부 의존성(DB, Core/API, 기타).
README에 적힌 명령만으로 설치·빌드가 되어야 한다.

**API_SPEC.md** 항목 순서: ① 개요(도구 이름, toolCode, 희망 Base URL) ② 인증(JWT Bearer)
③ 엔드포인트 표(메서드 | 경로 | 설명 | 요청 스키마 | 응답 스키마) ④ 응답 포맷(성공·예외 필드) ⑤ Core 연동(Core URL 설정 키, 호출 경로, 호출 방식).

**TEST_RESULT.md**: 표(단계 | 명령 | 결과 PASS/FAIL | 비고)로 실제로 돌린 결과만 적는다. 돌리지 않은 것을 PASS로 쓰지 않는다.

같이 고치기 규칙:
- 주소·요청·응답을 바꾸면 → `API_SPEC.md`도 같이.
- 환경변수를 추가·삭제하면 → `tool-manifest.json`, `ENV.template.md`, `.env.example`, README 환경 변수 표를 같이.
- 설치·실행 방법이나 의존성을 바꾸면 → README와 `TEST_RESULT.md`를 같이.

## 7. 보안과 올리면 안 되는 파일

- 비밀값(API 키, 토큰, 비밀번호, 운영 DB 접속 문자열, 키 파일, `.env`의 실제 값)은 코드·문서·테스트·예시 어디에도 쓰지 않는다.
  환경변수는 **이름과 용도, 예시 형식만** 문서에 쓴다.
- 제출물과 저장소에 넣지 않는 것: `node_modules/`, `dist/`, `build/`, `.gradle/`, `.venv/`, `__pycache__/`, `.pytest_cache/`,
  `output/`, `uploads/`, `.env`. 새 폴더를 만들면 `.gitignore`에 해당 줄이 있는지 확인한다.
- 개인정보가 들어 있는 샘플 데이터 금지. 저작권이 있는 실제 강의자료나 재배포가 금지된 데이터는 제출 묶음에 넣지 않는다.
- 운영용 코드에 디버그 모드를 켜 두지 않는다(예: `debug=True`). 디버그는 환경변수로 켜고 끄게 한다.
- 싱크인사이트 쪽 저장소에는 직접 push하지 않는다. 우리 저장소에서 개발한 뒤 SR로 제출한다.

## 8. 작업을 마칠 때 Claude가 확인할 것

1. 새로 쓴 버전·의존성이 2번 표와 맞는가? (특히 Python 3.11, Node 22, npm)
2. 비밀값이나 실제 접속 주소가 들어가지 않았는가?
3. 주소·환경변수·실행 방법을 바꿨다면 6번의 문서를 같이 고쳤는가?
4. 금지 파일이 커밋 대상에 들어 있지 않은가? (`git status`로 확인)
5. 고친 축의 검증 명령이 통과하는가? Core: `core`에서 `poetry run pytest` / Frontend: `npm run build`와 `npm run lint` / Backend: `.\gradlew.bat build`
6. 가이드에 없는 내용을 추측해서 쓰지 않았는가? 추측한 곳은 "확인 필요"로 표시했는가?

가이드에 없어서 **싱크인사이트 팀에 확인이 필요한 것**(지어내지 말 것):
CommonResponse의 정확한 필드, 최종 메뉴·주소, JWT를 누가 검증하는지, 가이드 기준에 없는 라이브러리(예: PyMuPDF) 사용 가능 여부,
외부 AI API(Anthropic Claude) 호출 허용 여부.

## 저장소를 공개할 때

1. 이 파일(`.claude/rules/private-dev-guide.md`)을 지운다.
2. 깃 기록에는 내용이 남아 있으므로 **지금 저장소를 그대로 공개로 바꾸지 않는다.**
   가장 안전한 방법은 최신 파일만 복사해 **기록이 없는 새 저장소**를 만들어 공개하는 것이다.
   (기록을 지우는 도구로 고쳐 써도, 깃허브의 PR 화면에는 예전 내용이 남을 수 있다.)
3. 공개 전에 `git grep -n "싱크인사이트"`로 다른 파일에 흔적이 없는지 확인한다.
