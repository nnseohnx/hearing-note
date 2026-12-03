# 들리는 강의노트: Frontend (화면)

강의자료 PDF를 올리고, 표·그림·수식 설명을 스크린리더로 듣기 좋은 화면으로 보여 주는 부분입니다.
React로 만들었고, **Backend API(`/api/...`)만** 부릅니다. Core(파이썬)를 직접 부르지 않습니다.

## 하는 일

| 화면 | 주소 (기본값 기준) | 내용 |
|---|---|---|
| PDF 올리기 | `/tools/hearing-note` | PDF와 강의 제목을 넣고 변환을 시작 |
| 변환 결과 | `/tools/hearing-note/result` | 쪽(제목2) → 표·그림·수식(제목3) 순서로 설명을 보여 주고, 처리하지 못한 곳·확인 필요 알림, 자동으로 거른 그림 수, 장식 그림 목록(쪽 끝, 제목 없음)도 알림. 맨 위에 "확인 필요"가 붙은 표·그림·수식으로 가는 링크 모음, "용어 읽기 도우미"(약어·그리스 문자의 읽는 법과 뜻 표)와 쪽마다 "이 쪽의 용어". 그래프 값 표는 "그래프 소리로 듣기" 단추, 표와 값 표는 "전체 듣기"(읽어주기를 켰을 때). 표·그림·수식마다 "오류 신고" 메일 링크. HTML 파일로 내려받기 |
| 차트 목록(시범) | `/tools/hearing-note/dataset` | AI Hub 차트 데이터 목록 |
| 차트 하나(시범) | `/tools/hearing-note/dataset/번호` | 정답 설명·값 표를 보고, AI 설명을 만들어 비교 |

- `/`로 들어오면 PDF 올리기 화면으로 보냅니다. 없는 주소는 안내 화면을 보여 줍니다.
- 변환 결과는 그 브라우저 탭의 `sessionStorage`에 보관하므로, 결과 화면에서 새로고침해도 남습니다.
  보통 탭을 닫거나 새 탭에서 주소를 열면 사라지고(브라우저의 '닫은 탭 다시 열기'로는 되살아날 수 있음), 업로드 화면이 "보여 줄 변환 결과가 없습니다"라고 알립니다.
  그림이 많아 보관 한도를 넘으면 결과 화면이 "새로고침하면 사라집니다"라고 알리니, "결과를 HTML 파일로 내려받기"로 받아 두세요.

## 필요한 버전

- Node.js **22.x** (LTS)
- npm (Node.js에 들어 있는 것). **yarn, pnpm은 쓰지 않습니다.** lock 파일은 `package-lock.json` 하나만 둡니다.
- 주요 라이브러리: React 18, TypeScript 5.7, Vite 6, Tailwind CSS 4 (정확한 범위는 `package.json` 참고)

## 설치 · 빌드 · 검사

모두 `frontend/` 폴더 안에서 실행합니다.

```bash
npm ci           # package-lock.json에 적힌 그대로 설치
npm run build    # 타입 검사 후 dist/ 폴더에 빌드
npm run lint     # 코드·접근성 규칙 검사 (오류 0개여야 함)
npm test         # 화면 규칙 회귀 시험 (tests/*.test.ts, Node.js 내장 시험 도구라 따로 설치할 것 없음. Node.js 22.6 이상)
```

한 줄로 확인할 때:

```bash
npm ci && npm run build && npm run lint
```

## 내 컴퓨터에서 띄워 보기

```bash
npm run dev      # 개발 서버 (포트 5173)
```

브라우저에서 `http://localhost:5173/tools/hearing-note` 를 엽니다.
화면만 띄우면 API 요청은 실패합니다. Backend와 Core도 함께 켜야 실제로 변환됩니다(각 폴더의 README 참고).

빌드한 결과를 확인하려면 `npm run build` 뒤에 `npm run preview`를 씁니다.

## Backend와 연결되는 방법

- 브라우저는 항상 `/api/tools/hearing-note/...` 처럼 **`/api`로 시작하는 주소**만 부릅니다.
- 개발 서버(`npm run dev`)가 `/api`로 시작하는 요청을 Backend로 대신 전달합니다(프록시).
  전달할 곳은 `VITE_DEV_BACKEND_URL`로 정합니다. 설정은 `vite.config.ts`에 있습니다.
- 실제 서비스에서는 화면과 Backend가 같은 주소 아래에 놓인다고 가정합니다. 그래서 코드에 서버 주소가 없습니다.
- 서버 요청은 `src/api/` 안에서만 합니다. `src/api/` 밖에서 `axios`를 불러오면 `npm run lint`가 오류를 냅니다.
  `fetch`를 쓰거나 `http://…`·`ws://…` 주소를 적는 것은 `src/api/` 안에서도 오류입니다(링크 `href`와 SVG `xmlns`는 괜찮음).
  규칙은 `eslint.config.js`에 있습니다.
- 응답은 공통 형식(`success`, `code`, `message`, `data`)으로 오고, 화면은 `data`만 꺼내 씁니다.
  오류가 나면 응답의 `message`를 그대로 보여 줍니다. 자세한 내용은 맨 위 폴더의 `API_SPEC.md`를 보세요.
- 로그인 토큰이 브라우저에 저장되어 있으면 모든 요청에 `Authorization: Bearer <토큰>`을 붙입니다. 없으면 붙이지 않습니다.
- 차트 이미지와 결과 HTML 파일도 토큰이 필요할 수 있어서, 링크 대신 같은 방식(axios)으로 받아서 보여 주거나 저장합니다.

## 환경 변수

값은 `.env.local` 파일에 적습니다(`.env.example`을 복사해서 시작). 비워 두면 기본값을 씁니다.
**비밀값(토큰, 키)은 적지 않습니다.** `.env.local`은 저장소에 올리지 않습니다.

| 변수명 | 설명 | 예시 형식 |
|---|---|---|
| `VITE_API_BASE_PATH` | Backend API 주소의 앞부분. 꼭 `/api`로 시작 | `/api/tools/hearing-note` (기본값) |
| `VITE_ROUTE_BASE_PATH` | 이 도구 화면 주소의 앞부분 | `/tools/hearing-note` (기본값) |
| `VITE_DEV_BACKEND_URL` | 개발 서버가 `/api` 요청을 전달할 Backend 주소. 개발할 때만 쓰임 | `http://127.0.0.1:8080` (기본값) |
| `VITE_TOKEN_STORAGE_KEY` | 로그인 토큰이 `localStorage`에 저장된 이름 | `accessToken` (기본값, **확인 필요**) |

"오류 신고" 메일을 받는 주소는 화면 변수가 아니라 Core 환경변수 `HEARING_NOTE_REPORT_EMAIL`로 정합니다.
변환 결과의 `report_to`로 오고, 비어 있으면 받는 사람 없이 메일 창이 열립니다.

## 확인 필요

- **토큰 저장 이름:** 서비스가 로그인 토큰을 브라우저 어디에, 어떤 이름으로 저장하는지 아직 모릅니다.
  지금은 `localStorage`의 `accessToken`이라고 가정했습니다. 다르면 `VITE_TOKEN_STORAGE_KEY`를 바꾸고,
  저장 위치 자체가 다르면(예: 쿠키) `src/api/client.ts`의 `readToken` 함수 한 곳만 고치면 됩니다.
- **공통 응답 형식:** 정확한 필드를 아직 받지 못해 `API_SPEC.md`의 임시 형식을 따랐습니다.
  바뀌면 `src/types/api.ts`의 `CommonResponse`와 `src/api/client.ts`의 `unwrap`을 고칩니다.
- **화면 주소와 파일 위치:** 최종 메뉴 주소와, 빌드한 파일(`dist/`)을 어느 주소 아래에 올리는지는 정해지지 않았습니다.

## 폴더 구조

```
src/
  main.tsx        시작 파일
  App.tsx         앱 전체를 감싸는 틀
  config.ts       환경 변수 읽기
  pages/          화면 하나씩 (올리기, 결과, 차트 목록, 차트 하나, 없는 주소)
  components/     화면을 이루는 작은 조각 (표, 그림, 수식, 설정 줄 등)
  api/            Backend를 부르는 함수 (axios)
  types/          API 응답 모양 (API_SPEC.md와 같게 유지)
  routes/         주소와 화면 짝짓기
  hooks/          화면 설정, 변환 결과 보관함, 처음 연 화면인지 기억(그 뒤 화면이 바뀔 때만 초점을 h1로)
  utils/          작은 도우미 함수 (결과 보관, 확인 필요 모음, 업로드 검사, 그래프 소리 만들기 등)
  styles/         스타일
```

## 접근성 (고칠 때 꼭 지킬 것)

- 제목 순서는 h1(문서) → h2(쪽) → h3(표·그림·수식). 건너뛰지 않고, 화면마다 h1은 하나만 둡니다.
- 표는 `components/DataTable.tsx`를 씁니다(caption, `th scope="col"`/`"row"`). 모양을 잡으려고 표를 쓰지 않습니다.
- 요약을 먼저 보여 주고, 자세한 내용은 `<details>`에 넣습니다.
- 앱이 스스로 소리 내지 않습니다. "소리로 듣기"·"전체 듣기" 단추는 사용자가 위쪽 설정에서 읽어주기를 켰을 때만 보입니다.
  "그래프 소리로 듣기"(`components/GraphSound.tsx`)는 늘 보이지만 누를 때만 소리를 내고, 시작·끝 안내는 알림 영역으로 합니다.
- 화면이 바뀌면 탭 제목을 바꾸고 초점을 새 화면의 h1로 옮깁니다(`components/PageHeading.tsx`).
- 진행 상태("처리 중", "변환이 끝났습니다…")는 화면에 하나뿐인 알림 영역(`Layout`의 `aria-live="polite"`)으로만 알립니다. 새 안내가 필요하면 `useAnnounce()`를 쓰고, 알림 영역을 더 만들지 않습니다. 오류만 `role="alert"`를 씁니다. 처리 중인 단추는 `disabled`가 아니라 `aria-disabled`를 씁니다(초점이 사라지지 않게).
- API가 준 숫자와 글만 보여 줍니다. 원본에서 찾지 못한 숫자는 "확인 필요"로 표시합니다.
- 화면을 고친 뒤에는 고대비 모드와 글자 200%에서 깨지지 않는지 확인합니다.

## 스타일을 고칠 때

- 화면 스타일은 `src/styles/app.css`에 있습니다. 접근성 점검을 마친 것이므로 색·크기·초점 표시는 함부로 바꾸지 않습니다.
- Tailwind 클래스도 쓸 수 있습니다. 다만 Tailwind의 기본 초기화(preflight)는 뺐습니다.
  목록의 점·번호와 여백을 지워서 스크린리더의 목록 읽기와 기존 화면 모양을 해치기 때문입니다(`src/styles/index.css` 주석 참고).
- **내려받는 결과 HTML에는 같은 스타일의 사본이 따로 들어 있습니다(Core가 만듭니다).**
  `app.css`를 고치면 Core 쪽 사본도 같이 고쳐야 두 화면이 같은 모양을 유지합니다.
