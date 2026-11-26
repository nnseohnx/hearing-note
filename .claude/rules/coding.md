---
paths:
  - "core/**"
  - "frontend/**"
  - "backend/**"
---

# 코드 작업 규칙

`core/`, `frontend/`, `backend/`의 코드를 새로 쓰거나 고칠 때 Claude Code가 따른다.
CLAUDE.md의 작업 규칙 · 접근성 규칙에 **더해서** 지킨다.

## 1. 구조 규칙은 시험으로 지킨다

"이 폴더에서는 이걸 부르지 않는다" 같은 규칙은 바쁠 때 잊힌다. 그래서 규칙을 시험 · lint로 만들어 두고, 어기면 검증 명령이 실패하게 한다.
커밋 전 훅(`require-tests-before-commit.sh`)이 이 시험들을 돌리므로, 어긴 채로는 Claude가 커밋할 수 없다.

| 규칙 | 지키는 곳 |
|---|---|
| `core/app/services/`는 `fastapi`·`starlette`를 불러오지 않는다(웹 프레임워크와 무관한 순수 함수) | `core/tests/test_architecture.py` |
| `services/`가 `routers/`를 부르지 않는다(의존은 routers → services 한쪽) | 같은 파일 |
| HTTP는 `httpx`, AI 호출은 `anthropic`만 쓴다. `requests` · Flask · 다른 AI SDK 금지 | 같은 파일 |
| 파이썬에서 글 파일은 `encoding="utf-8"`로 연다 | 같은 파일 |
| 화면은 상대 주소 `/api...`로 Backend만 부른다. 서버 주소(`http://…`)를 코드에 쓰지 않는다 | `frontend/eslint.config.js` (`no-restricted-syntax`) |
| 서버 요청은 `frontend/src/api/`에서만 한다(`axios` 직접 import · `fetch` 금지) | 같은 파일 (`no-restricted-imports`, `no-restricted-globals`) |

- 규칙을 바꾸거나 새로 정하면 시험 · lint 규칙도 같은 변경에서 고친다. 시험만 지우고 넘어가지 않는다.
- 시험이 막는데 꼭 예외가 필요하면 시험을 끄지 말고 사용자에게 먼저 말한다.

## 2. PR을 열기 전에 코드 리뷰를 맡긴다

Claude가 코드를 썼으면 PR을 열기 전에 `requesting-code-review` 스킬(`.claude/skills/requesting-code-review/`)의 절차대로
리뷰 서브에이전트에게 맡긴다. 방법은 스킬에 있고, 여기에는 이 프로젝트에서 스킬의 빈칸을 무엇으로 채우는지만 적는다.

| 스킬의 빈칸 | 이 프로젝트에서 넣는 것 |
|---|---|
| `PLAN_OR_REQUIREMENTS` | 사용자 요청, `docs/` 주차 체크리스트의 해당 항목, 이슈의 해당 줄 |
| `BASE_SHA` · `HEAD_SHA` | `git merge-base origin/main HEAD` 와 `HEAD`. PR 전체가 리뷰 범위다 |
| 점검할 것(템플릿에 더해 적는다) | CLAUDE.md의 접근성 규칙, `.claude/rules/`의 규칙들, 같이 고쳐야 하는 문서(`API_SPEC.md` 등)를 고쳤는지 |

- 복사해 온 외부 파일(`.claude/skills/THIRD_PARTY.md`에 적힌 것)은 리뷰 범위에서 뺀다고 리뷰어에게 알려 준다.
- 리뷰어의 답은 영어 템플릿 모양으로 온다. 사용자에게는 한국어로 쉽게 옮겨 전한다.
- 받은 지적, 그중 고친 것, 고치지 않은 것과 그 이유를 PR 본문 "확인한 것"에 적는다.
- 스킬은 간단해 보여도 리뷰를 건너뛰지 말라고 한다. 이 프로젝트에서는 오타, 문서 한 줄, 설정 값 하나 같은 변경만 건너뛸 수 있고,
  건너뛰었으면 PR 본문에 그렇다고 적는다.

## 3. 실패를 숨기지 않는다

이 서비스를 쓰는 사람은 화면을 눈으로 훑어서 "뭔가 빠졌다"고 알아채기 어렵다. 그래서 자동 처리(PDF 뽑기, 표 요약, 그림 설명 등)가
실패하면 **조용히 넘어가지 않고 결과에 말로 남긴다.**

- **일부만 실패해도 나머지 결과는 만든다.** 그리고 실패한 항목 자리에 무엇이 왜 빠졌는지 적는다.
  지금 예: 그림 설명이 실패하면 `figure_describe.py`가 기본 안내로 바꾸고
  "AI 설명을 만들지 못해 기본 안내로 대신합니다. (이유)"를 남긴다. 새 기능도 이 방식을 따른다.
- **오류 문장은 사용자가 할 수 있는 일을 말한다.** "오류 발생"이 아니라 "API 키가 올바르지 않습니다. .env의 ANTHROPIC_API_KEY를 확인해 주세요."처럼.
- **다시 시도는 횟수를 정해 둔다.** 끝없이 다시 시도하지 않는다. Anthropic SDK는 기본으로 2번 다시 시도한다.
  지금 그림 설명은 변환 시간 한도를 맞추려고 1번(`figure_describe.FIGURE_CALL_RETRIES`)으로 줄였고, 수식 뜻 고르기는 기본값 2번을 쓴다.
  직접 반복문으로 다시 시도하게 만들면 횟수 상한과 간격을 코드에 적고, 상한을 넘으면 멈추고 알린다.
- **기록(로그)에 비밀값과 강의자료 원문을 쓰지 않는다.** 남기는 것은 언제 · 무엇을 · 성공/실패 · 실패 이유 정도로 한다.
- **"확인했다"는 실제로 돌려 본 것만 쓴다.** 자동 시험이 통과한 것과 사람이 화면을 직접 써 본 것은 따로 적는다(TEST_RESULT.md, PR 본문).

## 4. 꺼내 쓸 도구

| 언제 | 쓸 것 |
|---|---|
| 세 축 검증을 한 번에 돌리고 요약만 받고 싶을 때 | `verify` 에이전트 (`.claude/agents/verify.md`) |
| 화면을 만들었거나 고친 뒤 접근성 · 디자인 점검 | `impeccable-review` 스킬 |
| 표 · 목록 화면이 긴 글, 빈 값, 큰 숫자에서 깨지는지 시험 | `break-ui` 스킬 |
| 파일 업로드 · 인증 · AI 호출(프롬프트 주입) 코드를 쓰거나 리뷰할 때 | `owasp-security` 스킬 |
| core에 새 기능을 시험부터 쓰며 만들 때 | `tdd` 스킬 |
| PR을 열기 전 코드 리뷰를 맡길 때 (2절) | `requesting-code-review` 스킬 |

외부에서 가져온 스킬의 출처와 라이선스는 `.claude/skills/THIRD_PARTY.md`에 있다.
