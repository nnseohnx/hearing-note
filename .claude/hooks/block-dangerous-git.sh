#!/usr/bin/env bash
# PreToolUse 훅 (Bash · PowerShell): 되돌릴 수 없는 git 명령을 Claude가 실행하지 못하게 막는다.
#   막는 것: 강제 푸시(--force, -f, --force-with-lease, +브랜치), git reset --hard, git clean -f
#   왜: 강제 푸시는 팀원의 커밋을 지우고, reset --hard · clean -f는 커밋하지 않은 작업을 되살릴 수 없게 지운다.
#   판정은 guard.py가 한다(명령을 낱말로 풀어서 보므로 커밋 메시지 속 글자는 막지 않는다).
# Claude Code가 실행하는 명령만 본다. 사람이 자기 터미널에서 치는 명령은 막지 않는다.
. "$(dirname "$0")/common.sh"
mentions git || exit 0

guard danger
result=$?
if [ $result -eq 3 ]; then
  # 파이썬을 못 찾았다: 판정 도구 없이 글자로 넓게 본다(놓치는 것보다 잘못 막는 쪽이 낫다)
  if printf '%s' "$HOOK_INPUT" | grep -qiE 'git.*push.*(--force|[[:space:]]-[a-z]*f|[[:space:]]\+[^[:space:]])|git.*reset.*--hard|git.*clean.*(-[a-z]*f|--force)'; then
    echo "🚫 차단됨: 강제 푸시 · reset --hard · clean -f로 보이는 명령입니다(파이썬을 찾지 못해 글자로 확인함)." >&2
    echo "꼭 필요하면 사람이 자기 터미널에서 직접 하세요. 파이썬 3.11을 설치하면 더 정확하게 봅니다." >&2
    exit 2
  fi
  exit 0
fi
[ $result -eq 0 ] || exit 2
exit 0
