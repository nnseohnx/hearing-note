#!/usr/bin/env bash
# SessionStart 훅: 세션을 열면 origin의 main 최신을 받아, 팀원이 최신 main에서 작업을 시작하게 한다.
# 이 훅이 출력한 글은 Claude에게 전달된다. Claude는 그 내용을 사용자에게 먼저 알리고 코딩을 시작한다.
#
# 받는 것은 main 하나뿐이다. 병합을 기다리는 다른 브랜치는 받지 않는다.
#   - 지금 main에 있으면: 앞으로 감기(fast-forward)로 main을 최신으로 맞춘다.
#     커밋하지 않은 변경과 겹치면 git이 스스로 멈추므로 작업이 지워지지 않는다.
#   - 작업 브랜치에 있으면: 그 브랜치는 건드리지 않고, 로컬 main만 최신으로 옮겨 둔다.
#     작업 브랜치에 main의 새 커밋이 없어도 알리지 않는다(나중에 병합할 때 해결한다).
#   - 로컬 main에만 있는 커밋이 있으면(갈라짐) 덮어쓰지 않고 알리기만 한다.
# 접속하는 곳은 이 저장소의 origin 하나뿐이다.
. "$(dirname "$0")/lib.sh"
cd "$(dirname "$0")/../.." || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0

# 비밀번호 창이 떠서 세션이 멈추지 않게 한다(로그인이 필요하면 실패로 처리)
export GIT_TERMINAL_PROMPT=0 GCM_INTERACTIVE=never

say() { echo "[main 최신 확인] $*"; }

if ! git remote get-url origin >/dev/null 2>&1; then
  say "origin 원격이 없어 main 최신을 확인하지 못했습니다."
  exit 0
fi

# main만 받는다
if command -v timeout >/dev/null 2>&1; then
  timeout 40 git fetch --quiet origin main 2>/dev/null; ok=$?
else
  git fetch --quiet origin main 2>/dev/null; ok=$?
fi
if [ $ok -ne 0 ] || ! git rev-parse --verify --quiet origin/main >/dev/null; then
  say "origin에서 main을 받지 못했습니다(인터넷 연결·GitHub 로그인 확인 필요). 코딩 전에 사용자에게 알리고, 사용자가 자기 터미널에서 'git pull'을 해 보게 하세요."
  exit 0
fi

branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null)

# 로컬 main이 없으면 origin/main을 따라가는 main을 만든다
if ! git rev-parse --verify --quiet refs/heads/main >/dev/null; then
  git branch --quiet --track main origin/main && say "로컬 main이 없어 origin/main에서 새로 만들었습니다."
  exit 0
fi

behind=$(git rev-list --count main..origin/main)
ahead=$(git rev-list --count origin/main..main)

if [ "$behind" -eq 0 ]; then
  say "main은 이미 최신입니다."
elif [ "$ahead" -gt 0 ]; then
  say "로컬 main에만 있는 커밋 ${ahead}개가 있어 origin/main(새 커밋 ${behind}개)으로 맞추지 않았습니다. 코딩 전에 사용자에게 알리고 어떻게 할지 물어보세요."
elif [ "$branch" = "main" ]; then
  if out=$(git merge --ff-only --quiet origin/main 2>&1); then
    say "main에 새 커밋 ${behind}개를 받았습니다. 사용자에게 무엇이 들어왔는지 짧게 알려 주세요:"
    git log --oneline -n "$behind" HEAD | sed 's/^/    /'
  else
    say "main의 새 커밋 ${behind}개를 받지 못했습니다(커밋하지 않은 변경과 겹치는 것 같음). 코딩 전에 사용자에게 알리세요: $(echo "$out" | tail -2)"
  fi
else
  # 작업 브랜치에 있다: 그 브랜치는 그대로 두고 로컬 main만 앞으로 옮긴다
  git branch --quiet -f main origin/main && say "작업 브랜치 '$branch'는 그대로 두고, 로컬 main만 최신으로 옮겼습니다(새 커밋 ${behind}개). 새 작업을 시작한다면 main에서 새 브랜치를 따세요."
fi
exit 0
