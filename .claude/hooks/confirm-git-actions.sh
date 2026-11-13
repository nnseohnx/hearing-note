#!/usr/bin/env bash
# PreToolUse 훅(Bash): 커밋 · 푸시 · 병합 · 리베이스 · pull · 브랜치 삭제 · PR 열기/병합/닫기를 Claude가 실행하려 하면
# Claude Code가 사용자에게 "실행해도 되나요?" 확인 창을 띄우게 한다(사람이 허락해야 실행됨).
# 왜: 이런 명령은 팀원 모두가 보는 GitHub에 남거나 되돌리기 어렵다. 사람이 직접 하라고 했을 때만 진행한다.
# 이 훅은 Claude Code가 실행하는 명령만 본다. 사람이 자기 터미널에서 치는 명령은 묻지 않는다.
. "$(dirname "$0")/lib.sh"
cmd=$(json_field tool_input.command)
[ -n "$cmd" ] || exit 0

what=$(gitcmd ask "$cmd"); rc=$?
if [ $rc -ne 0 ]; then
  # 파이썬이 없거나 도우미가 죽으면 글자로 넓게 본다(묻는 쪽이 안전)
  echo "$cmd" | grep -qE '(git|gh)\s.*(commit|push|merge|rebase|pull|branch\s.*-[dD]|pr\s)' && what="git·gh 작업(파이썬이 없어 글자로 봄)"
fi
[ -n "$what" ] || exit 0

reason="Claude가 ${what}을(를) 하려고 합니다. 직접 요청한 작업이 맞으면 허락하세요. (.claude/rules/git-workflow.md)"
if [ -n "$PY" ]; then
  REASON="$reason" "$PY" -X utf8 -c 'import json, os
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                  "permissionDecisionReason": os.environ["REASON"]}}, ensure_ascii=False))'
else
  node -e 'console.log(JSON.stringify({hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"ask",permissionDecisionReason:process.argv[1]}}))' "$reason"
fi
exit 0
