# 훅 공용 도우미. 각 훅 맨 위에서 `. "$(dirname "$0")/common.sh"` 로 불러 쓴다.
#
#   HOOK_INPUT        Claude Code가 훅에 넘긴 JSON 원문(표준 입력을 한 번만 읽어 둔다)
#   mentions <낱말…>  HOOK_INPUT에 그 낱말이 하나라도 있으면 참. 없으면 볼 것이 없으니 훅을 바로 끝낸다.
#                     (모든 명령마다 파이썬을 띄우면 느리므로, 먼저 글자로 걸러 낸다)
#   guard <일> …      guard.py를 실행한다(HOOK_INPUT을 표준 입력으로). 파이썬이 없으면 끝 코드 3.
#   IS_WINDOWS        Git Bash(msys)·Cygwin이면 1

HOOK_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

# 훅으로 불릴 때는 인자가 없고 JSON이 표준 입력으로 온다. 사람이 인자를 주고 돌릴 때는 읽지 않는다
# (표준 입력이 열린 채로 있으면 cat이 끝나지 않고 기다리기 때문이다).
HOOK_INPUT=""
if [ $# -eq 0 ] && [ ! -t 0 ]; then HOOK_INPUT=$(cat); fi

mentions() {
  local word
  shopt -s nocasematch
  for word in "$@"; do
    if [[ "$HOOK_INPUT" == *"$word"* ]]; then shopt -u nocasematch; return 0; fi
  done
  shopt -u nocasematch
  return 1
}

# 돌아가는 파이썬 3을 찾는다. Mac/Linux는 python3, Windows는 README대로 깐 `py -3.11`.
# Windows의 python3는 스토어 설치 안내만 띄우는 가짜일 수 있어서 실제로 한 줄 돌려 보고 고른다.
PYTHON_CMD=""
find_python() {
  [ -n "$PYTHON_CMD" ] && return 0
  local candidate
  for candidate in "python3" "python" "py -3.11" "py -3"; do
    # shellcheck disable=SC2086  # "py -3.11"을 두 낱말로 나누려고 일부러 따옴표를 뺀다
    if $candidate -c "import sys; sys.exit(sys.version_info < (3, 9))" >/dev/null 2>&1; then
      PYTHON_CMD=$candidate
      return 0
    fi
  done
  return 1
}

guard() {
  find_python || return 3
  # -X utf8: Windows에서도 한글 입출력을 UTF-8로. -I: 사용자 환경변수·패키지 경로에 영향받지 않게.
  # shellcheck disable=SC2086
  printf '%s' "$HOOK_INPUT" | $PYTHON_CMD -X utf8 -I "$HOOK_DIR/guard.py" "$@"
}

case "${OSTYPE:-}" in msys*|cygwin*) IS_WINDOWS=1 ;; *) IS_WINDOWS="" ;; esac
