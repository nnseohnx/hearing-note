---
name: impeccable-review
description: 들리는 강의노트의 화면(업로드 화면, 결과 화면, 표·그림·수식 설명, 내려받기용 HTML)을 접근성 · 사용성 · 디자인 기준으로 점검할 때 쓴다. "화면 점검해줘", "접근성 확인해줘", "디자인 리뷰", "마무리 다듬기", "audit", "critique", "polish" 같은 요청에 반응한다. 무엇이 문제인지, 왜인지, 어떻게 고칠지를 근거와 함께 보고하고, 고치는 것은 사용자가 요청할 때만 한다.
license: Apache 2.0. pbakaus/impeccable 의 SKILL.md(v4.8.0)를 이 프로젝트에 맞게 줄이고 고친 파일이다. 바꾼 곳은 맨 아래에 적었다(LICENSE, NOTICE.md).
---

# 화면 점검 (Impeccable)

[Impeccable](https://github.com/pbakaus/impeccable) 스킬에서 **만든 화면을 점검하는 부분만** 남긴 것이다.
원본은 새 화면을 디자인하고 만드는 일까지 맡지만, 이 프로젝트에서는 점검에만 쓴다.

## Setup

원본의 Setup 1단계는 `scripts/impeccable context`를 실행한다. 그 실행 파일은 이 저장소에 두지 않았으므로,
원본의 **Launcher unavailable** 절이 정한 길로 간다.

1. 다음 도구를 쓰기 전에 한 번 말한다: "실행 도구 없이 코드와 화면을 직접 읽고 판단합니다."
2. 원본이 읽으라고 하는 `PRODUCT.md` · `DESIGN.md`는 이 저장소에 없다. 대신 `CLAUDE.md`의 "프로젝트"와 "접근성 규칙"을
   제품 맥락으로 읽는다. 없는 맥락을 지어내지 않는다.
3. 아래 Commands 표에서 요청에 맞는 reference 하나를 읽고 따른다.
4. reference가 `impeccable` 명령(`detect`, `live`, `hooks` …), 탐지기(detector), `npx impeccable`,
   앱을 `--remote-debugging-port`로 띄우기를 요구하는 단계는 건너뛴다.

## Modes

원본은 화면을 네 가지 Mode로 나눈다. 이 서비스의 화면은 그중 둘이다.

- **Operate** (방문자가 일을 끝낸다): 업로드 화면. 훑어보기 쉬움, 일관성, 익숙한 조작이 꾸밈보다 앞선다.
- **Read** (방문자가 내용을 이해한다): 결과 화면과 내려받기용 HTML. 이해하기 쉬운 구조가 먼저다.

Persuade(홍보 화면)와 Experience(작품 전시)에 해당하는 화면은 없다. reference가 그 Mode의 과감한 표현을 권해도 따르지 않는다.

## Commands

원본 표에서 이 폴더에 reference가 있는 행만 남겼다. Command · Category · Description은 원본 그대로다.

| Command | Category | Description | Reference | 이 프로젝트에서 주로 볼 것 |
|---|---|---|---|---|
| `critique [target]` | Evaluate | UX design review with heuristic scoring | [reference/critique.md](reference/critique.md) | 화면 전체의 정보 순서와 사용성. 길어서 필요한 절만 읽는다 |
| `audit [target]` | Evaluate | Technical quality checks (a11y, perf, responsive) | [reference/audit.md](reference/audit.md) | 접근성. 가장 자주 쓴다 |
| `polish [target]` | Refine | Final quality pass before shipping | [reference/polish.md](reference/polish.md) | 발표 · 제출 전 마무리 |
| `harden [target]` | Refine | Production-ready: errors, i18n, edge cases | [reference/harden.md](reference/harden.md) | 실패한 업로드, 빈 결과, 아주 긴 표 |
| `colorize [target]` | Enhance | Add strategic color to monochromatic UIs | [reference/colorize.md](reference/colorize.md) | 색을 더하려는 것이 아니라 대비와 고대비 모드를 볼 때만 |
| `typeset [target]` | Enhance | Improve typography hierarchy and fonts | [reference/typeset.md](reference/typeset.md) | 글자 크기, 줄 간격, 글자 200% |
| `layout [target]` | Enhance | Fix spacing, rhythm, and visual hierarchy | [reference/layout.md](reference/layout.md) | 여백, 정렬, 읽는 순서 |
| `clarify [target]` | Fix | Improve UX copy, labels, and error messages | [reference/clarify.md](reference/clarify.md) | 안내 문구, 오류 문장, 버튼 이름 |
| `adapt [target]` | Fix | Adapt for different devices and screen sizes | [reference/adapt.md](reference/adapt.md) | 화면 폭과 확대에 따른 배치 |

Routing:

- **요청이 한 Command에 맞으면** 그 reference를 읽고 따른다. 둘이 맞으면 한 번 묻는다.
- **무엇을 볼지 정해지지 않았으면** `audit`부터 한다. 원본의 `routing.md` 메뉴는 가져오지 않았다.
- **reference가 이 폴더에 없는 파일을 가리키면**(`craft-floor.md`, `new-work.md`, `routing.md`, `live.md`, `heuristics-scoring.md` 등)
  읽지 않고 넘어간다. `/impeccable …` 명령을 권하라는 안내는 위 표의 Command 이름으로 바꿔 말한다.

## 이 프로젝트의 규칙

원본에 더한 것이다. reference와 다르면 이쪽을 따르고, 달랐다는 것을 보고에 적는다.

1. **`CLAUDE.md`의 "접근성 규칙"이 앞선다.** 제목 순서 h1 → h2 → h3, 표의 caption과 `th scope`, 요약 먼저 · 상세는 `<details>`,
   자동으로 소리 내지 않기, 버튼 최소 44px, 초점 표시 유지, 고대비 모드에서도 대비 4.5:1 이상, 글자 200%에서도 깨지지 않기.
2. **점검 대상은 두 곳이다.** React 화면(`frontend/src/`)과 내려받기용 HTML(`core/app/templates/`, `core/app/static/style.css`).
   스타일이 두 곳에 같은 내용으로 있으니, 한쪽에서 찾은 문제는 다른 쪽에도 있는지 본다.
3. **움직임과 장식을 늘리자고 하지 않는다.** 이 서비스의 사용자는 스크린리더로 듣는다. 구조 · 순서 · 대비가 먼저다.
4. **점검해서 알리는 것까지가 기본이다.** 원본은 일을 끝까지 직접 고치는 것을 원칙으로 하지만, 여기서는 사용자가 "고쳐 줘"라고 할 때만 코드를 고친다.
5. **보고에는 지적마다 네 가지를 적는다.**
   - 어디: 파일과 줄, 또는 화면과 요소
   - 누구에게 무슨 일이 생기나: 스크린리더 · 키보드 · 고대비 · 확대 사용자 중 누구인지
   - 근거: `CLAUDE.md` 접근성 규칙의 항목, 또는 읽은 reference의 절
   - 고칠 방향: 한두 줄

   근거를 댈 수 없는 취향은 지적이 아니라 선택 사항으로 따로 적는다.
   끝에는 직접 확인하지 못한 것(실제 스크린리더로 듣기, 고대비 모드 화면 등)을 적는다. 돌려 보지 않은 것을 확인했다고 쓰지 않는다.

## 원본에서 바꾼 곳

Apache License 2.0의 4조에 따라 적는다. 원본은 pbakaus/impeccable `plugin/skills/impeccable/SKILL.md`, 커밋 `4f956490f0056ae1ff5ea80372cf56e83c001d3c`(v4.8.0)이고, 2026-11-14에 고쳤다.

- 이름을 `impeccable`에서 `impeccable-review`로 바꾸고, description을 이 프로젝트의 화면과 한국어 요청에 맞게 다시 썼다.
- 뺀 것: 머리말과 Core principles, Setup의 실행 단계(1~3), "How to design", Modes의 Persuade · Experience 설명,
  Commands 표 24행 중 15행(craft, shape, init, document, extract, bolder, quieter, distill, onboard, animate, delight, overdrive, optimize, live, generate)과
  native 변형, Routing의 init · new-work 경로, Pin / Unpin · Hooks · Doctor 절.
- 고친 것: Setup을 "Launcher unavailable" 절의 방식으로 바꿨다. Modes와 Routing을 한국어로 줄여 썼다.
- 더한 것: Commands 표의 마지막 열, "이 프로젝트의 규칙" 절, 이 절.
- `reference/`의 9개 파일은 고치지 않은 원문이다.
