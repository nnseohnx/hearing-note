# Backend (들리는 강의노트)

브라우저(Frontend)와 분석 서버(Core) 사이에 있는 **얇은 통로**입니다.

```
브라우저(Frontend)  →  Backend (이 폴더, /api/tools/hearing-note/...)  →  Core (파이썬, /v1/...)
```

## 1. 이 축이 하는 일

- 브라우저의 요청을 `/api/tools/hearing-note/...` 주소로 받습니다. (주소 7개, 자세한 내용은 맨 위 폴더의 `API_SPEC.md`)
- 요청이 올바른지 먼저 확인합니다. (PDF 파일인지, 작업 번호·차트 번호의 형식이 맞는지)
- Core에 그대로 전달하고, Core가 준 JSON을 **바꾸지 않고** 공통 응답의 `data`에 담아 돌려줍니다.
- 실패하면 항상 같은 모양의 JSON(`success`, `code`, `message`, `payload`)으로 알려 줍니다.
- 계산(PDF 분석, AI 설명)은 여기서 하지 않습니다. 그 일은 Core가 합니다.
- 데이터베이스는 쓰지 않습니다.

## 2. 필요한 버전

| 항목 | 버전 |
|---|---|
| Java | 17 |
| Spring Boot | 3.3.10 |
| Gradle | 8.14.3 (이 폴더의 `gradlew`가 알아서 내려받습니다. 따로 설치하지 않아도 됩니다) |

> **꼭 확인:** 환경변수 `JAVA_HOME`이 **JDK 17** 폴더를 가리켜야 합니다.
> 다른 버전(예: 25)을 가리키면 Gradle이 실행되지 않습니다.
> `java -version`을 입력했을 때 17이 나오면 됩니다.

## 3. 빌드 · 테스트 · 실행

이 폴더(`backend`)에서 입력합니다.

| 하는 일 | Mac · Linux · Git Bash | Windows 명령 프롬프트 · PowerShell |
|---|---|---|
| 빌드(컴파일 + 테스트) | `./gradlew clean build` | `.\gradlew.bat clean build` |
| 테스트만 | `./gradlew test` | `.\gradlew.bat test` |
| 서버 실행 | `./gradlew bootRun` | `.\gradlew.bat bootRun` |

- 테스트는 Core가 꺼져 있어도 돕니다. (가짜 Core 서버를 테스트 안에서 띄웁니다)
- 테스트가 끝나면 `TEST RESULT: SUCCESS (... tests, ... passed, ...)` 한 줄이 보입니다.
- 서버를 실행하면 기본으로 8080번 포트에서 기다립니다. 실제로 쓰려면 **Core를 먼저 켜야** 합니다.
- 서버를 끄려면 실행한 창에서 `Ctrl + C`를 누릅니다.

## 4. 환경 변수

모든 설정은 환경변수로 넣습니다. 값을 넣지 않으면 기본값으로 동작합니다.
비밀값(키, 토큰)은 이 축에 없습니다. 코드나 문서에 실제 주소·토큰을 적지 마세요.

| 변수명 | 설명 | 예시 형식 |
|---|---|---|
| `HEARING_NOTE_CORE_URL` | Core 서버 주소. 넣지 않으면 내 컴퓨터의 8000번 포트 | `http://<호스트>:<포트>` |
| `HEARING_NOTE_CORE_TIMEOUT_SECONDS` | Core의 응답을 기다리는 최대 시간(초). 넣지 않으면 600 | 숫자 (예: `600`) |
| `HEARING_NOTE_REQUIRE_AUTH` | `true`이면 Bearer 토큰이 없는 요청을 401로 막음. 넣지 않으면 `false` | `true` 또는 `false` |
| `SERVER_PORT` | Backend가 쓰는 포트. 넣지 않으면 8080 | 숫자 (예: `8080`) |

설정을 읽는 곳은 `src/main/resources/application.yml` 한 곳입니다.

## 5. Core를 부르는 방법

- **WebClient**로 부릅니다. PDF 변환은 몇 분씩 걸릴 수 있어서, 오래 기다릴 수 있는 방식을 골랐습니다.
- 부르는 주소는 Backend 주소의 앞부분(`/api/tools/hearing-note`)을 `/v1`로 바꾼 것과 같습니다.
  예: `POST /api/tools/hearing-note/convert` → Core의 `POST /v1/convert`
- 올린 PDF는 파일 이름과 함께 `pdf`라는 이름으로, 강의 이름은 `lecture`라는 이름으로 그대로 전달합니다.
- 업로드 한도는 파일당·요청당 250MB입니다.
- Backend → Core 호출에는 인증을 붙이지 않습니다. (내부망 호출이라고 가정, **확인 필요**)

Core에 문제가 있을 때 Backend가 답하는 방식:

| 상황 | HTTP 상태 | code |
|---|---|---|
| Core가 `{"code", "message"}` 모양으로 오류를 알려 줌 | Core와 같은 상태 | Core와 같은 code |
| Core의 오류를 읽을 수 없음, Core가 꺼져 있음 | 502 | `CORE_ERROR` |
| Core가 제한 시간 안에 답하지 않음 | 504 | `CORE_TIMEOUT` |

## 6. 폴더 구성

```
src/main/java/com/hearingnote/backend/
  HearingNoteBackendApplication.java   서버를 시작하는 곳
  tool/HearingNoteController.java      주소 7개 (요청 확인 → Core 전달)
  core/CoreClient.java                 Core를 부르는 일, Core 오류를 바꾸는 일
  core/CoreClientConfig.java           WebClient 설정 (Core 주소, 제한 시간)
  core/CoreFile.java                   Core에서 받은 파일(HTML, 이미지)
  common/CommonResponse.java           공통 응답의 모양 (여기 한 곳에서만 정함)
  common/ErrorCode.java                오류 종류와 HTTP 상태
  common/ApiException.java             "이 상태와 code로 실패를 알려 달라"는 예외
  common/GlobalExceptionHandler.java   모든 실패를 공통 응답(JSON)으로 바꾸는 곳
  common/FallbackErrorController.java  위에서 못 잡은 오류를 위한 마지막 안전망
  security/BearerTokenFilter.java      Bearer 토큰이 있는지 확인
src/main/resources/application.yml     설정 (환경변수에서 읽음)
src/test/java/...                      테스트
```

## 7. 확인 필요 (아직 정해지지 않은 것)

1. **공통 응답(CommonResponse)의 정확한 필드**
   지금은 임시로 성공 `{"success", "code", "message", "data"}`, 실패 `{"success", "code", "message", "payload"}` 모양을 씁니다.
   정확한 형식을 받으면 `common/CommonResponse.java` **한 파일만** 고치면 됩니다.
2. **JWT(토큰) 검증을 누가 하는지**
   이 Backend는 `HEARING_NOTE_REQUIRE_AUTH=true`일 때 `Authorization: Bearer <토큰>` 헤더가 **있는지만** 봅니다.
   토큰이 진짜인지(서명 검증)는 서비스 공통 보안 설정이 맡는다고 가정했습니다.
   Backend가 직접 검증해야 한다면 `security/BearerTokenFilter.java`를 고쳐야 합니다.
