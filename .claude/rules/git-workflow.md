# git 작업 규칙

Claude Code가 이 저장소에서 git을 다룰 때 지킨다. 아래 중 일부는 훅(`.claude/hooks/`)이 기계적으로도 막지만,
훅에 기대지 말고 먼저 이 규칙을 따른다. 훅은 **Claude Code가 실행하는 명령만** 본다(Bash · PowerShell 도구 모두).
사람이 자기 터미널에서 치는 명령은 막지 않는다. 훅 판정은 `.claude/hooks/guard.py`가 하고, 훅을 고쳤으면
`python .claude/hooks/test_guard.py`(Windows: `py -3.11 .claude/hooks/test_guard.py`)로 확인한다.

## 1. 작업을 시작할 때: main 최신을 받는다

- 세션이 열리면 `session-sync.sh` 훅이 `origin`에서 **main만** 받아 로컬 main을 최신으로 맞춘다(앞으로 감기만).
  - main에 있으면 main을 최신으로 맞춘다. 작업 브랜치에 있으면 그 브랜치는 그대로 두고 로컬 main만 옮겨 둔다.
  - 병합을 기다리는 다른 브랜치는 받지 않는다.
  - 작업 브랜치에 main의 새 커밋이 없어도 신경 쓰지 않는다. 나중에 병합할 때 해결한다.
- 훅이 남긴 `[main 최신 확인]` 내용 중 **받지 못했다**는 내용이 있으면, 코딩 전에 사용자에게 알리고 어떻게 할지 정한다.
- 새 작업(새 주제)은 최신 main에서 새 브랜치를 따서 시작한다.

## 2. 작업이 끝나도 알아서 커밋·푸시하지 않는다

- 커밋 · 푸시 · 병합 · PR 열기는 **사람이 "커밋해 줘", "PR 열어 줘", "병합해 줘"처럼 직접 말했을 때만** 한다.
  작업을 끝냈다고 Claude가 알아서 커밋하거나 푸시하지 않는다.
- 사람이 직접 말했으면 다시 묻지 않고 바로 한다.
- 요청받지 않았는데 필요해 보이면 실행하지 말고 대화로 먼저 물어본다. 예: "고친 내용을 커밋할까요?"
- 요청받은 것까지만 한다. "커밋해 줘"는 푸시나 PR까지 해 달라는 뜻이 아니다.

## 3. 병합한 뒤에는 브랜치를 지우는 것을 권한다

- 병합이 끝난 브랜치는 원격(GitHub)과 로컬 모두 지우는 것을 **권한다**(필수는 아니다). 병합된 브랜치에 커밋을 더 올리지는 않는다.
  - 원격: PR 화면의 "Delete branch" 단추, 또는 `git push origin --delete <브랜치>`
  - 로컬: `git switch main`으로 옮기고 main 최신을 받은 뒤 `git branch -d <브랜치>`
    (Squash로 병합하면 `-d`가 거절할 수 있다. PR이 병합된 것을 확인한 뒤에만 `-D`)
- Claude가 병합을 도왔으면 끝난 뒤 브랜치를 지울지 권해 볼 수 있다. 지우는 것은 사람이 원할 때만 한다.
- 이미 병합되어 원격에서 지워진 브랜치에 있으면, 사용자에게 알리고 최신 main에서 새 브랜치를 딸지 묻는다.
- 푸시하기 전에 Claude는 지금 브랜치의 PR 상태를 본다(`gh pr view --json state`). 이미 병합된 PR의 브랜치면 푸시하지 않고
  사용자에게 알린 뒤, 최신 main에서 새 브랜치를 따서 커밋을 옮긴다(`git cherry-pick`).
  병합이 끝난 PR에는 나중에 올린 커밋이 들어가지 않아서, 그대로 올리면 main에서 조용히 빠지기 때문이다.
- 저장소 설정의 "Automatically delete head branches"를 켜 두면 병합된 브랜치가 원격에서 바로 지워져 이런 실수가 줄어든다.
  이 설정은 저장소 주인이 GitHub 화면에서 켠다(Claude가 바꾸지 않는다).

## 4. 절대 하지 않는 것 (훅 `block-dangerous-git.sh`가 막음)

- `git push --force`(`-f`, `--force-with-lease`, `+브랜치` 포함): 팀원의 커밋이 사라진다.
- `git reset --hard`, `git clean -f`: 커밋하지 않은 작업이 되살릴 수 없게 지워진다.
- 꼭 필요하면 Claude가 하지 않고, 사용자가 이유를 알고 자기 터미널에서 직접 한다.
- 훅이 막으면 우회하지 말고(다른 명령으로 같은 일 하기 등) 이유를 사용자에게 알린다.

## 5. 커밋하기 전 (훅이 막음)

- `check-secrets.sh`: `.env`·`*.pem` 같은 파일이나 API 키·토큰처럼 보이는 줄이 있으면 커밋을 막는다.
  키는 `.env`에만 두고 코드에는 환경변수 이름만 쓴다(`ENV.template.md`).
  - 찾는 규칙은 `.claude/hooks/secret_rules.py`에 있다(공개 도구 gitleaks의 규칙을 옮긴 것, `.claude/skills/THIRD_PARTY.md`).
    찾은 값은 화면에 찍지 않고 파일 · 줄 번호 · 규칙 이름만 알린다.
  - 담긴 것(`git add` 한 것)은 언제나 본다. `git add`와 커밋을 한 번에 치는 명령이면 아직 담지 않은 변경과 새 파일도 본다.
  - 비밀값이 아닌데 걸린 줄, 일부러 남기는 예시 줄은 같은 줄 끝에 `gitleaks:allow`.
  - 낱말이나 반복으로 된 약한 비밀번호까지 잡지는 못한다. 이 훅을 믿고 값을 코드에 적지 않는다.
  - 사람이 자기 터미널에서 커밋하기 전에 직접 확인하려면 `git add` 뒤에 `bash .claude/hooks/check-secrets.sh --staged`.
- `require-tests-before-commit.sh`: 바뀐 축의 검증 명령(README "빌드·실행"과 같음)을 돌려 실패하면 커밋을 막는다.

  | 바뀐 폴더 | 돌리는 명령 |
  |---|---|
  | `core/` | `py -3.11 -m poetry run pytest` (Mac/Linux: `poetry run pytest`) |
  | `frontend/` | `npm run build`, `npm run lint` |
  | `backend/` | `gradlew.bat build` (Mac/Linux: `./gradlew build`), JDK 17로 |

  문서만 고쳤으면 아무것도 돌리지 않는다. backend 빌드는 처음에 몇 분 걸릴 수 있다.
  "바뀐 폴더"는 이렇게 정한다: 이미 `git add` 해 둔 것만 커밋하는 명령(`git commit -m "…"`)이면 **담긴 파일만** 본다.
  `git add`와 커밋을 한 번에 치거나 `git commit -a`를 쓰면 무엇이 담길지 미리 알 수 없어 **바뀐 파일 전체**를 본다.
  그래서 손대던 다른 축이 있을 때는 `git add`를 먼저 따로 하고 커밋하면, 담은 것만 검증한다.
  세 축을 모두 돌려 보려면 `bash .claude/hooks/require-tests-before-commit.sh --all`(verify 에이전트도 이것을 쓴다).
- **`git add`는 파일을 골라서 한다.** `git add -A`, `git add .`처럼 전부 담지 않는다.
  - 왜: 전부 담으면 실수로 만든 `.env`, 시험용 파일, 큰 PDF, 다른 주제의 변경까지 같이 커밋된다.
  - 이번 커밋 주제에 맞는 파일만 `git add <파일>`로 담는다. 주제가 둘이면 커밋도 둘로 나눈다.
  - 담은 뒤 `git status`로 무엇이 담겼는지 확인하고 커밋한다.
- 커밋 메시지는 아래 7절 형식을 따른다. 작성자 이메일은 각자 쓰는 주소 그대로 둔다.

## 6. 훅이 돌아가려면 (팀원 컴퓨터)

- README "빌드·실행"의 개발 환경이 갖춰져 있으면 된다: Python 3.11(Windows는 `py -3.11`), Poetry, Node.js 22·npm, JDK 17.
- Windows는 Git for Windows(Git Bash)가 있어야 한다. Claude Code를 Windows에서 쓰려면 원래 필요한 것이다.
- Claude가 PR 상태를 보거나 PR을 열려면 GitHub CLI(`gh`)에 로그인되어 있어야 한다(`gh auth login`). 훅 자체는 `gh` 없이도 돈다.
- 파이썬을 찾지 못하면 위험 명령 · 비밀값 훅은 글자만 보고 넓게 막는다(놓치는 것보다 잘못 막는 쪽을 택함).
- 훅 파일은 줄 끝이 LF여야 한다(`.gitattributes`가 맞춰 준다). 훅이 이상하게 실패하면 이것부터 본다.

## 7. 커밋 · 브랜치 · PR 형식

형식을 맞추면 제목 첫 줄만 보고도 기능 추가인지, 버그 수정인지, 문서인지 알 수 있다(Conventional Commits 방식).

### 타입 (영어 소문자, 이 중 하나)

| 타입 | 언제 |
|---|---|
| `feat` | 기능을 새로 넣거나 바꿈 |
| `fix` | 버그 수정 |
| `docs` | 문서만 고침 (README, docs/, API_SPEC.md 등) |
| `refactor` | 동작은 그대로 두고 코드 구조만 정리 |
| `test` | 테스트만 더하거나 고침 |
| `chore` | 설정·도구·의존성·데이터 정리 같은 잡일 (`.claude/`, `.gitignore` 등) |

### 커밋 제목: `타입(범위): 설명`

- **범위**는 고친 영역이다. 기능이면 `표` · `그림` · `수식`, 축 전체면 `core` · `frontend` · `backend`,
  그 밖에 `화면` · `데이터` · `설정` 등. 여러 영역이면 가장 중심인 것 하나.
- **설명**은 한국어로 짧게, 무엇을 했는지. 끝에 마침표를 찍지 않는다. 관련 GitHub 이슈가 있으면 끝에 `#번호`.
- 예:
  - `feat(표): 합계 행 인식 추가`
  - `fix(그림): Claude 비전 호출 실패 2건 수정 #12`
  - `docs(core): README 설치 명령 보강`
  - `chore(설정): git 안전 훅 추가`

### 커밋 메시지 본문

제목 아래 한 줄을 비우고 적는다. 한 줄로 충분한 작은 변경이면 본문은 없어도 된다.

```
fix(그림): Claude 비전 호출 실패 2건 수정

- 무엇을 왜 바꿨는지 (쉬운 말로)
- 어디서 나온 변경인지 (이슈 #번호, 주차 체크리스트 항목, 사용자 요청 등)

Co-Authored-By: ...   ← Claude가 같이 쓴 커밋이면 세션이 정해 준 줄로 끝낸다
```

### 브랜치 이름: `타입/짧은-주제`

- 최신 main에서 딴다. 주제는 영어 소문자와 `-`로 짧게 (한글 브랜치 이름은 일부 도구에서 깨진다).
- 예: `feat/table-total-row`, `fix/vision-call`, `docs/week2-checklist`, `chore/git-hooks`
- Claude가 만드는 브랜치도 같은 규칙을 따른다.

### PR

- **제목**은 커밋 제목과 같은 형식 `타입(범위): 설명`. 커밋이 여럿이면 PR 전체를 한 줄로.
- **본문**은 `.github/pull_request_template.md`의 순서대로 쓴다(GitHub에서 PR을 열면 자동으로 채워진다).
  1. 관련 이슈가 있으면 맨 위에 `Refs #번호`
  2. 무엇을 왜 바꿨나: 한두 줄
  3. 건드린 곳: 고친 폴더 (`core/`, `frontend/` …)
  4. 확인한 것: 실제로 돌린 검증 명령과 결과, 같이 고친 문서, 화면이면 고대비·글자 200% 확인. 돌리지 않은 것은 확인했다고 쓰지 않는다.
- Claude가 쓴 PR 본문은 세션이 정해 준 줄로 끝낸다.
