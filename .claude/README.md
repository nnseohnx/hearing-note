# .claude: Claude Code 설정

이 폴더는 Claude Code가 이 저장소에서 일할 때 따르는 규칙, 자동 검사(훅), 꺼내 쓰는 도구를 담는다.
팀원이 평소에 열어 볼 필요는 없다. 훅이 무언가를 막으면 이유가 화면에 나오니, 그 이유를 고치고 다시 하면 된다.
Claude에게 주는 안내의 시작점은 저장소 맨 위의 `CLAUDE.md`다.

## 안에 있는 것

| 이름 | 무엇 |
|---|---|
| `settings.json` | 어떤 훅을 언제 돌릴지 정한다 |
| `rules/git-workflow.md` | git 규칙: main 최신 받기, 알아서 커밋하지 않기, 위험한 명령 금지, 커밋 · 브랜치 · PR 형식 |
| `rules/coding.md` | 코드 규칙: 구조 규칙은 시험으로, PR 전 새 맥락 리뷰, 실패를 숨기지 않기, 꺼내 쓸 도구 |
| `hooks/` | 자동 검사. 아래 표 |
| `agents/verify.md` | 세 축 검증을 돌리고 짧은 결과 표만 돌려주는 도우미 |
| `skills/` | 꺼내 쓰는 점검 절차. 외부에서 가져온 것의 출처 · 라이선스는 `skills/THIRD_PARTY.md` |

## 훅

훅은 **Claude Code가 실행하는 명령만** 본다. 사람이 자기 터미널에서 치는 명령은 막지 않는다.

| 훅 | 언제 | 하는 일 |
|---|---|---|
| `session-sync.sh` | 세션을 열 때 | origin의 main 최신을 받는다 |
| `block-dangerous-git.sh` | 명령 실행 전 | 강제 푸시 · `reset --hard` · `clean -f`를 막는다 |
| `block-merged-branch-push.sh` | 명령 실행 전 | 이미 병합된 PR의 브랜치에 새 커밋을 푸시하면 막는다 |
| `check-secrets.sh` | 커밋 전 | `.env` 같은 파일이나 API 키처럼 보이는 줄이 있으면 막는다 |
| `require-tests-before-commit.sh` | 커밋 전 | 바뀐 축의 검증 명령을 돌려 실패하면 막는다 |

- 판정은 `hooks/guard.py`가 하고, 셸 공용 부분은 `hooks/common.sh`에 있다.
- 훅을 고쳤으면 `python .claude/hooks/test_guard.py`(Windows: `py -3.11 .claude/hooks/test_guard.py`)로 확인한다.
- 사람이 손으로 돌릴 수 있는 것:
  - `bash .claude/hooks/check-secrets.sh --staged`: `git add` 한 변경에 비밀값이 없는지
  - `bash .claude/hooks/require-tests-before-commit.sh --all`: 세 축 검증을 한 번에

## 스킬

| 스킬 | 언제 | 출처 |
|---|---|---|
| `impeccable-review` | 화면의 접근성 · 사용성 · 디자인 점검 | 안내문은 우리 것, `reference/`는 Impeccable(Apache-2.0) |
| `break-ui` | 긴 글 · 빈 값 · 큰 숫자 같은 최악의 데이터로 화면이 깨지는지 | Emil Kowalski(MIT) |
| `owasp-security` | 업로드 · 인증 · AI 호출 코드의 보안 점검 | agamm(MIT) |
| `tdd` | 시험부터 쓰며 기능 만들기 | Matt Pocock(MIT) |

Claude에게 "화면 접근성 점검해줘"처럼 말하면 알맞은 스킬을 꺼내 쓴다. `/impeccable-review`처럼 이름으로 부를 수도 있다.
