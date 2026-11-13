#!/usr/bin/env bash
# PreToolUse 훅(Bash): 위험한 git 명령을 기계적으로 막는다. (Final-Proj에서 가져옴)
# 막는 것: git push --force(-f, --force-with-lease, +브랜치 포함), git reset --hard, git clean -f
# 왜: 강제 푸시는 팀원의 커밋을 지우고, reset --hard · clean -f는 아직 커밋하지 않은 작업을 되살릴 수 없게 지운다.
# 이 훅은 Claude Code가 실행하는 명령만 본다. 사람이 자기 터미널에서 치는 명령은 막지 않는다.
. "$(dirname "$0")/lib.sh"
cmd=$(json_field tool_input.command)
[ -n "$cmd" ] || exit 0

why=$(gitcmd danger "$cmd"); rc=$?
# 도우미가 죽으면(0·3이 아닌 끝 코드) 막는 쪽을 택한다
[ $rc -ne 0 ] && [ $rc -ne 3 ] && why="판정 도우미(gitcmd.py)가 실패해 확인할 수 없는 명령"
if [ $rc -eq 3 ]; then
  # 파이썬이 없으면 글자로 넓게 본다(막는 쪽이 안전)
  echo "$cmd" | grep -qE 'git\s.*push\s.*(--force|\s-[a-zA-Z]*f[a-zA-Z]*(\s|$)|\s\+[^ ])|git\s.*reset\s.*--hard|git\s.*clean\s.*(\s-[a-zA-Z]*f|--force)' && why="강제 푸시 · reset --hard · clean -f(파이썬이 없어 글자로 봄)"
fi
if [ -n "$why" ]; then
  echo "🚫 차단됨: ${why}는 Claude가 실행할 수 없습니다." >&2
  echo "꼭 필요하면 사용자가 자기 터미널에서 직접 실행하세요. (.claude/rules/git-workflow.md)" >&2
  echo "명령: $cmd" >&2
  exit 2
fi
exit 0
