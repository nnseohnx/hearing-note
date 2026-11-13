#!/usr/bin/env bash
# 커밋 전 비밀값 검사. 찾는 것은 두 가지다:
#   1) 올리면 안 되는 파일: .env(예시 파일 .env.example 등은 제외), *.pem, *.key, id_rsa …  (.gitignore 맨 위 목록과 같음)
#   2) 새로 들어간 줄의 키 모양: Anthropic · OpenAI · GitHub · AWS 키, JWT, password = "…" 같은 줄
# 찾은 값은 앞 네 글자만 보여 준다. 판정은 guard.py가 한다.
#
# 쓰는 법
#   - Claude 훅(PreToolUse, 인자 없음): Claude의 명령이 git commit이면 검사하고, 찾으면 커밋을 막는다.
#   - 손으로: bash .claude/hooks/check-secrets.sh --staged   (git add 한 변경만 본다. 사람이 커밋 전에 돌려 볼 때)
# 일부러 남기는 예시 줄은 그 줄 끝에 `secret-check: allow`를 적으면 넘어간다.
. "$(dirname "$0")/common.sh"

if [ "${1:-}" = "--staged" ]; then
  guard secrets --staged
  result=$?
  [ $result -eq 3 ] && { echo "파이썬을 찾지 못해 비밀값 검사를 하지 못했습니다. 파이썬 3.11을 설치하세요." >&2; exit 1; }
  exit $result
fi

mentions commit || exit 0
guard secrets
result=$?
if [ $result -eq 3 ]; then
  # 파이썬이 없으면 검사를 못 한다. 커밋으로 보이면 막는다(비밀값이 올라가면 되돌리기 어렵다)
  if printf '%s' "$HOOK_INPUT" | grep -qiE 'git.*commit'; then
    echo "🚫 차단됨: 파이썬을 찾지 못해 커밋 전 비밀값 검사를 할 수 없습니다. 파이썬 3.11을 설치한 뒤 다시 하세요." >&2
    exit 2
  fi
  exit 0
fi
[ $result -eq 0 ] || exit 2
exit 0
