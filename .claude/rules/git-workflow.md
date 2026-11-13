# git 작업 규칙

Claude Code가 이 저장소에서 git을 다룰 때 지킨다. 아래 중 일부는 훅(`.claude/hooks/`)이 기계적으로도 막지만,
훅에 기대지 말고 먼저 이 규칙을 따른다. 훅은 **Claude Code가 실행하는 명령만** 본다. 사람이 자기 터미널에서 치는 명령은 막지 않는다.

## 1. 작업을 시작할 때: main 최신을 받는다

- 세션이 열리면 `session-sync.sh` 훅이 `origin`에서 **main만** 받아 로컬 main을 최신으로 맞춘다(앞으로 감기만).
  - main에 있으면 main을 최신으로 맞춘다. 작업 브랜치에 있으면 그 브랜치는 그대로 두고 로컬 main만 옮겨 둔다.
  - 병합을 기다리는 다른 브랜치는 받지 않는다.
  - 작업 브랜치에 main의 새 커밋이 없어도 신경 쓰지 않는다. 나중에 병합할 때 해결한다.
- 훅이 남긴 `[main 최신 확인]` 내용 중 **받지 못했다**는 내용이 있으면, 코딩 전에 사용자에게 알리고 어떻게 할지 정한다.
- 새 작업(새 주제)은 최신 main에서 새 브랜치를 따서 시작한다.

## 2. 사람이 직접 말하지 않으면 올리지 않는다 (훅 `confirm-git-actions.sh`가 확인 창을 띄움)

- 커밋 · 푸시 · 병합 · 리베이스 · pull · 브랜치 삭제 · PR 열기/병합/닫기는 **사람이 "커밋해 줘", "PR 열어 줘", "병합해 줘"처럼
  직접 말했을 때만** 한다. 작업을 끝냈다고 알아서 커밋하거나 올리지 않는다.
- 요청받지 않았는데 필요해 보이면, 실행하지 말고 먼저 물어본다. 예: "고친 내용을 커밋할까요?"
- 한 번 허락받은 것은 그 한 번에만 해당한다. "커밋해 줘"는 푸시나 PR까지 허락한 것이 아니다.
- 훅이 이런 명령마다 Claude Code의 확인 창을 띄운다. 사람이 허락해야 실행된다.

## 3. 병합한 뒤에는 브랜치를 지운다

- PR을 병합하면 그 브랜치는 **원격(GitHub)과 로컬 모두 지우는 것이 원칙**이다. 병합된 브랜치에 커밋을 더 올리지 않는다.
  - 원격: PR 화면의 "Delete branch" 단추, 또는 `git push origin --delete <브랜치>`
  - 로컬: `git switch main`으로 옮기고 main 최신을 받은 뒤 `git branch -d <브랜치>`
    (Squash로 병합하면 `-d`가 거절할 수 있다. PR이 병합된 것을 확인한 뒤에만 `-D`)
- Claude가 병합을 도왔으면 끝난 뒤 "이 브랜치를 지울까요?"라고 묻고, 허락받으면 지운다.
- 이미 병합되어 원격에서 지워진 브랜치에 있으면, 사용자에게 알리고 최신 main에서 새 브랜치를 딸지 묻는다.

## 4. 절대 하지 않는 것 (훅 `block-dangerous-git.sh`가 막음)

- `git push --force`(`-f`, `--force-with-lease`, `+브랜치` 포함): 팀원의 커밋이 사라진다.
- `git reset --hard`, `git clean -f`: 커밋하지 않은 작업이 되살릴 수 없게 지워진다.
- 꼭 필요하면 Claude가 하지 않고, 사용자가 이유를 알고 자기 터미널에서 직접 한다.
- 훅이 막으면 우회하지 말고(다른 명령으로 같은 일 하기 등) 이유를 사용자에게 알린다.

## 5. 커밋하기 전 (훅이 막음)

- `check-secrets.sh`: `.env`·`*.pem` 같은 파일이나 API 키·토큰처럼 보이는 줄이 있으면 커밋을 막는다.
  키는 `.env`에만 두고 코드에는 환경변수 이름만 쓴다(`ENV.template.md`). 일부러 남기는 예시 줄은 같은 줄에 `secret-check: allow`.
- `require-tests-before-commit.sh`: 바뀐 축의 검증 명령(README "빌드·실행"과 같음)을 돌려 실패하면 커밋을 막는다.

  | 바뀐 폴더 | 돌리는 명령 |
  |---|---|
  | `core/` | `py -3.11 -m poetry run pytest` (Mac/Linux: `poetry run pytest`) |
  | `frontend/` | `npm run build`, `npm run lint` |
  | `backend/` | `gradlew.bat build` (Mac/Linux: `./gradlew build`), JDK 17로 |

  문서만 고쳤으면 아무것도 돌리지 않는다. backend 빌드는 처음에 몇 분 걸릴 수 있다.
- 커밋 메시지는 CLAUDE.md대로 한국어 `[영역] 한 일`. 작성자 이메일은 각자 쓰는 주소 그대로 둔다.

## 6. 훅이 돌아가려면 (팀원 컴퓨터)

- README "빌드·실행"의 개발 환경이 갖춰져 있으면 된다: Python 3.11(Windows는 `py -3.11`), Poetry, Node.js 22·npm, JDK 17.
- Windows는 Git for Windows(Git Bash)가 있어야 한다. Claude Code를 Windows에서 쓰려면 원래 필요한 것이다.
- 훅 파일은 줄 끝이 LF여야 한다(`.gitattributes`가 맞춰 준다). 훅이 이상하게 실패하면 이것부터 본다.
