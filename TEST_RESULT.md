# 제출 전 검증 결과

실제로 돌려 본 것만 적습니다. 돌리지 않은 것은 맨 아래 "아직 확인하지 못한 것"에 적습니다.

- 검증한 날: 2026-11-13
- 환경: Windows 11, Node.js v22.23.5 (npm 10.9.9), JDK 17.0.21 (Temurin), Python 3.11.9, Poetry 2.5.1

## 빌드·테스트

| 단계 | 명령 | 결과 | 비고 |
|------|------|------|------|
| FE install | `npm ci` | PASS | 깨끗한 폴더에서 실행. `npm audit`가 중간 등급 9건을 알려 줌(아래 참고) |
| FE build | `npm run build` | PASS | `tsc -b && vite build`. 2026-11-16 결과 화면을 고친 뒤 다시 돌려 통과(Linux, Node.js v22.23.4) |
| FE lint | `npm run lint` | PASS | 오류 0건 (접근성 규칙 `jsx-a11y` 포함). 2026-11-14에 lint 규칙을 고친 뒤 build · lint를 다시 돌려 통과(이때는 Node.js v24.21.0. v22로는 다시 돌리지 않음) |
| BE build | `./gradlew clean build` | PASS | 테스트 42개 통과, 실패 0 |
| Core install | `poetry install` | PASS | Poetry 2가 "`[tool.poetry]` 표기는 옛 방식"이라는 경고를 보여 줌(동작에는 문제 없음) |
| Core test | `poetry run pytest` | PASS | 테스트 723개 통과 (2026-11-16 다시 돌림, Linux · Python 3.11. 구조 규칙 시험 4개, PDF 파싱 시험 21개, 빠진 것 알리기 시험 15개, 수식 읽기 시험 174건, 규칙 문서 대조 시험 1개 포함) |
| 훅 시험 | `py -3.11 .claude/hooks/test_guard.py` | PASS | 15개 통과 (2026-11-14. Claude Code 훅의 판정 도구 시험) |
| API check | API_SPEC 확인 | PASS | 서버 3개를 켜고 아래 "이어서 돌려 본 것"대로 확인 |

## 이어서 돌려 본 것 (Frontend → Backend → Core)

서버 3개를 켜고 브라우저와 `curl`로 확인했습니다. Claude API 키는 넣지 않은 상태입니다.

| 확인한 것 | 결과 |
|---|---|
| `GET /provider` 가 공통 응답(`success`, `code`, `message`, `data`)으로 옴 | PASS |
| 예시 PDF(`samples/강의예시/자료구조_01.pdf`)를 화면에서 올려 결과 화면으로 이동 (표 1, 그림 3, 수식 3) | PASS |
| 결과 화면: h1 하나, 쪽은 h2, 표·그림·수식은 h3. 표에 `caption`, `th scope="col"`, `th scope="row"` | PASS |
| 처리 중 단추 `aria-disabled`, 끝나면 결과 제목(h1)으로 초점 이동, 탭 제목 바뀜, `<html lang="ko">` | PASS |
| 알림 영역(`aria-live="polite"`)이 화면에 하나뿐이고 `assertive`는 없음. "처리 중입니다…" → "변환이 끝났습니다. 표 1개, 그림 3개, 수식 3개를 찾았습니다." 순서로 알림 | PASS |
| 그림의 자세한 설명은 `details` 안에 있고, 중요한 내용이 `hidden`·`aria-hidden` 속에 없음. `div`로 만든 표와 `role="application"` 없음 | PASS |
| "결과를 HTML 파일로 내려받기" → `들리는강의노트_결과.html` | PASS |
| PDF가 아닌 파일 → 400 `INVALID_REQUEST`, 깨진 PDF → 422 `PDF_READ_FAILED`, 잘못된 결과 번호 → 400, 없는 차트 → 404 | PASS |
| 차트 목록 100개, 차트 화면의 값 표와 원본 이미지, AI 키가 없을 때의 안내(`role="alert"`) | PASS |
| 고대비 모드: 검은 바탕에 노란 글자, 단추 높이 44px 이상 | PASS |
| 글자 200%: 화면이 옆으로 넘치지 않음(표와 수식만 자기 칸 안에서 가로 스크롤) | PASS |
| '읽어주기'는 켜기 전에는 단추가 보이지 않고, 켜도 스스로 말하지 않음 | PASS |
| `실행.bat check` (필요한 프로그램 찾기) | PASS |
| (2026-11-16) 결과 화면·내려받기 HTML의 새 안내: 처리하지 못한 쪽(맨 위 모음 + 쪽 맨 앞), 읽지 않은 수식 조각(확인 필요), 자동으로 거른 그림 수, 같은 그림 안내와 처음 설명으로 가는 링크, 장식 그림 목록(제목 h3 없음). 서버 없이 Core가 실제로 만든 결과를 가짜 API 응답으로 넣고 Playwright로 확인. 보통·고대비·글자 200%·640px 폭에서 가로 넘침 없음, 제목 순서 건너뜀 없음, 단추·펼침 44px 이상, 알림 글자 대비 최소 6.77:1(고대비 16.75:1), 끝났을 때 알림 "처리하지 못한 곳이 1쪽 있습니다" 포함 | PASS |

## 아직 확인하지 못한 것

- **자동 접근성 검사(axe-core):** 새 화면(React)에서는 아직 돌리지 못했습니다.
- **실제 스크린리더(NVDA, 센스리더, VoiceOver)로 듣기:** 사람이 직접 확인해야 합니다.
- **Claude API 실제 호출:** 키가 없어 해 보지 못했습니다. 보내는 요청의 모양과 실패했을 때의 처리는 가짜 응답을 넣은 자동 테스트로만 확인했습니다. 키를 넣고 그림이 있는 PDF를 한 번 변환해 봐야 합니다.
- **인증을 켠 상태(`HEARING_NOTE_REQUIRE_AUTH=true`):** 자동 테스트로만 확인했고, 서버 3개를 켠 상태에서는 해 보지 않았습니다.
- **250MB에 가까운 큰 파일 올리기:** 해 보지 않았습니다.
- **`실행.bat`으로 서버 3개를 한 번에 켜기:** 프로그램 찾기(`check`)까지만 확인했습니다. 서버는 하나씩 따로 켜서 확인했습니다.
- **Mac/Linux에서의 실행:** Windows에서만 확인했습니다.

## 참고

- `npm audit`의 9건(중간 등급)은 `react-router` 등 라이브러리에 대한 알림입니다. 한꺼번에 고치는 `npm audit fix --force`는
  버전을 크게 올려 화면이 깨질 수 있어 실행하지 않았습니다. 제출 전에 다시 확인이 필요합니다.

## 사람 판정 (O/X)

제출 전에 사람이 직접 보고 채웁니다.

|  |  |
|---|---|
| 구조 검증 (README/tool-manifest/축별 소스) |  |
| 보안 검증 (.env 실값·키 없음) |  |
| 버전 검증 (요구 스택과 호환) |  |
| 빌드 검증 (재현 가능) |  |
| API 검증 |  |
