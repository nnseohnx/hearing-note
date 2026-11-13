# 제출 전 검증 결과

실제로 돌려 본 것만 적습니다. 돌리지 않은 것은 맨 아래 "아직 확인하지 못한 것"에 적습니다.

- 검증한 날: 2026-11-13
- 환경: Windows 11, Node.js v22.23.5 (npm 10.9.9), JDK 17.0.21 (Temurin), Python 3.11.9, Poetry 2.5.1

## 빌드·테스트

| 단계 | 명령 | 결과 | 비고 |
|------|------|------|------|
| FE install | `npm ci` | PASS | 깨끗한 폴더에서 실행. `npm audit`가 중간 등급 9건을 알려 줌(아래 참고) |
| FE build | `npm run build` | PASS | `tsc -b && vite build` |
| FE lint | `npm run lint` | PASS | 오류 0건 (접근성 규칙 `jsx-a11y` 포함) |
| BE build | `./gradlew clean build` | PASS | 테스트 42개 통과, 실패 0 |
| Core install | `poetry install` | PASS | Poetry 2가 "`[tool.poetry]` 표기는 옛 방식"이라는 경고를 보여 줌(동작에는 문제 없음) |
| Core test | `poetry run pytest` | PASS | 테스트 102개 통과 |
| API check | API_SPEC 확인 | PASS | 서버 3개를 켜고 아래 "이어서 돌려 본 것"대로 확인 |

## 이어서 돌려 본 것 (Frontend → Backend → Core)

서버 3개를 켜고 브라우저와 `curl`로 확인했습니다. AI 키는 넣지 않은 상태입니다.

| 확인한 것 | 결과 |
|---|---|
| `GET /provider` 가 공통 응답(`success`, `code`, `message`, `data`)으로 옴 | PASS |
| 예시 PDF(`samples/강의예시/자료구조_01.pdf`)를 화면에서 올려 결과 화면으로 이동 (표 1, 그림 3, 수식 3) | PASS |
| 결과 화면: h1 하나, 쪽은 h2, 표·그림·수식은 h3. 표에 `caption`, `th scope="col"`, `th scope="row"` | PASS |
| 처리 중 안내 문장(`role="status"`)과 단추 `aria-disabled`, 끝나면 결과 제목으로 초점 이동 | PASS |
| "결과를 HTML 파일로 내려받기" → `들리는강의노트_결과.html` | PASS |
| PDF가 아닌 파일 → 400 `INVALID_REQUEST`, 깨진 PDF → 422 `PDF_READ_FAILED`, 잘못된 결과 번호 → 400, 없는 차트 → 404 | PASS |
| 차트 목록 100개, 차트 화면의 값 표와 원본 이미지, AI 키가 없을 때의 안내(`role="alert"`) | PASS |
| 고대비 모드: 검은 바탕에 노란 글자, 단추 높이 44px 이상 | PASS |
| 글자 200%: 화면이 옆으로 넘치지 않음(표와 수식만 자기 칸 안에서 가로 스크롤) | PASS |
| '읽어주기'는 켜기 전에는 단추가 보이지 않고, 켜도 스스로 말하지 않음 | PASS |
| `실행.bat check` (필요한 프로그램 찾기) | PASS |

## 아직 확인하지 못한 것

- **자동 접근성 검사(axe-core):** 새 화면(React)에서는 아직 돌리지 못했습니다.
- **실제 스크린리더(NVDA, 센스리더, VoiceOver)로 듣기:** 사람이 직접 확인해야 합니다.
- **AI 설명 실제 호출:** 키 없이 확인했습니다. AI 응답은 가짜 응답을 넣은 자동 테스트로만 확인했습니다.
- **인증을 켠 상태(`HEARING_NOTE_REQUIRE_AUTH=true`):** 자동 테스트로만 확인했고, 서버 3개를 켠 상태에서는 해 보지 않았습니다.
- **250MB에 가까운 큰 파일 올리기:** 해 보지 않았습니다.
- **`실행.bat`으로 서버 3개를 한 번에 켜기:** 프로그램 찾기(`check`)까지만 확인했습니다. 서버는 하나씩 따로 켜서 확인했습니다.
- **Mac/Linux에서의 실행:** Windows에서만 확인했습니다.

## 참고

- `npm audit`의 9건(중간 등급)은 `react-router` 등 라이브러리에 대한 알림입니다. 한꺼번에 고치는 `npm audit fix --force`는
  버전을 크게 올려 화면이 깨질 수 있어 실행하지 않았습니다. 제출 전에 다시 확인이 필요합니다.
