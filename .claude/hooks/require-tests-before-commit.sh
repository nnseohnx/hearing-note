#!/usr/bin/env bash
# 커밋 전 검증. 세 축의 검증 명령은 README "빌드·실행"과 같다.
#   core/     → pytest (Windows: py -3.11 -m poetry run pytest, Mac/Linux: poetry run pytest)
#   frontend/ → npm run build, npm run lint
#   backend/  → gradlew build (JDK 17로)
#
# 쓰는 법
#   - Claude 훅(PreToolUse, 인자 없음): Claude가 git commit을 하려 하면 "바뀐 축만" 돌리고, 실패하면 커밋을 막는다.
#     문서만 고쳤으면 아무것도 돌리지 않는다. 사람이 자기 터미널에서 하는 커밋은 막지 않는다.
#     "바뀐 축"은 이미 git add 해 둔 것만 커밋하는 명령이면 담긴 파일로, 그 밖에는 바뀐 파일 전체로 정한다.
#   - 손으로 · verify 에이전트: bash .claude/hooks/require-tests-before-commit.sh --all
#     세 축을 모두 돌리고 축마다 PASS/FAIL을 출력한다. (--only core,frontend 처럼 고를 수도 있다)
. "$(dirname "$0")/common.sh"
ROOT=$(cd "$HOOK_DIR/../.." && pwd -P)

# ── 어느 축을 돌릴지 정하기 ─────────────────────────────
axes=""
case "${1:-}" in
  --all)  axes="core frontend backend" ;;
  --only) axes=$(echo "${2:-}" | tr ',' ' ') ;;
  "")
    mentions commit || exit 0
    folder=$(guard commit-dir); result=$?
    if [ $result -ne 0 ]; then   # 파이썬이 없거나 판정 도구가 실패: 글자로 커밋인지 본다
      printf '%s' "$HOOK_INPUT" | grep -qiE 'git.*commit' && folder=.
    fi
    [ -n "$folder" ] || exit 0
    # 다른 저장소로 가는 커밋이면 이 저장소의 시험을 돌리지 않는다
    repo=$(cd "$folder" 2>/dev/null && git rev-parse --show-toplevel 2>/dev/null) || exit 0
    [ "$(cd "$repo" && pwd -P)" = "$ROOT" ] || exit 0
    # 커밋에 들어갈 파일을 고른다.
    #   staged: 이미 git add 해 둔 것만 커밋하는 명령이면 담긴 파일만 본다
    #           (손대던 다른 축의 변경 때문에 문서만 담은 커밋이 막히지 않게).
    #   wide:   `git add x && git commit`, `git commit -a`처럼 지금은 무엇이 담길지 알 수 없으면
    #           바뀐 파일과 새 파일을 넓게 본다. 파이썬이 없어 판정하지 못해도 넓게 본다.
    # core.quotepath=off: 기본값이면 한글 파일 이름이 "core/\355…"처럼 따옴표로 감싸져 아래 ^core/ 에 맞지 않는다.
    scope=$(guard commit-scope) || scope=wide
    if [ "$scope" = staged ]; then
      changed=$(cd "$ROOT" && git -c core.quotepath=off diff --cached --name-only)
    else
      changed=$(cd "$ROOT" && { git -c core.quotepath=off diff HEAD --name-only 2>/dev/null || git -c core.quotepath=off diff --cached --name-only; git -c core.quotepath=off ls-files --others --exclude-standard; })
    fi
    for axis in core frontend backend; do
      echo "$changed" | grep -q "^$axis/" && axes="$axes $axis"
    done
    ;;
  *) echo "사용법: $0 [--all | --only core,frontend,backend]" >&2; exit 1 ;;
esac
[ -n "${axes// /}" ] || exit 0
cd "$ROOT" || exit 0

# ── 축마다의 검증 ─────────────────────────────
# 각 함수는 성공하면 0, 실패하면 1을 내고, 실패 이유는 LAST_OUTPUT에 남긴다.
LAST_OUTPUT=""

check_core() {
  if command -v py >/dev/null 2>&1 && py -3.11 -m poetry --version >/dev/null 2>&1; then
    LAST_OUTPUT=$(cd core && py -3.11 -m poetry run pytest -q 2>&1)
  elif command -v poetry >/dev/null 2>&1; then
    LAST_OUTPUT=$(cd core && poetry run pytest -q 2>&1)
  else
    LAST_OUTPUT="Poetry를 찾지 못했습니다. core/README.md의 '필요한 것'대로 설치하세요.
  Windows: py -3.11 -m pip install --user poetry  → core 폴더에서 py -3.11 -m poetry install
  Mac/Linux: poetry 설치 → core 폴더에서 poetry install"
    return 1
  fi
}

check_frontend() {
  if ! command -v npm >/dev/null 2>&1; then
    LAST_OUTPUT="npm을 찾지 못했습니다. Node.js 22.x LTS를 설치하세요."; return 1
  fi
  if [ ! -d frontend/node_modules ]; then
    LAST_OUTPUT="frontend/node_modules가 없습니다. frontend 폴더에서 'npm ci'를 먼저 하세요."; return 1
  fi
  LAST_OUTPUT=$(cd frontend && npm run build 2>&1) || { LAST_OUTPUT="[npm run build]
$LAST_OUTPUT"; return 1; }
  LAST_OUTPUT=$(cd frontend && npm run lint 2>&1) || { LAST_OUTPUT="[npm run lint]
$LAST_OUTPUT"; return 1; }
}

find_jdk17() {
  # JAVA_HOME이 17이면 그것을, 아니면 흔한 설치 폴더에서 찾는다(실행.bat과 같은 순서 + Mac/Linux 위치)
  if [ -n "${JAVA_HOME:-}" ] && grep -q 'JAVA_VERSION="17\.' "$JAVA_HOME/release" 2>/dev/null; then
    echo "$JAVA_HOME"; return
  fi
  local dir found=""
  for dir in "/c/Program Files/Eclipse Adoptium/jdk-17"* "/c/Program Files/Java/jdk-17"* \
             "/c/Program Files/Microsoft/jdk-17"* /usr/lib/jvm/*17*; do
    [ -f "$dir/release" ] && found="$dir"
  done
  if [ -z "$found" ] && [ -x /usr/libexec/java_home ]; then found=$(/usr/libexec/java_home -v 17 2>/dev/null); fi
  echo "$found"
}

check_backend() {
  local jdk
  jdk=$(find_jdk17)
  if [ -z "$jdk" ]; then
    LAST_OUTPUT="JDK 17을 찾지 못했습니다. README '빌드·실행'대로 설치하세요 (Windows: winget install EclipseAdoptium.Temurin.17.JDK)."
    return 1
  fi
  if [ -n "$IS_WINDOWS" ]; then
    # cmd에 넘기는 JAVA_HOME은 Windows 경로(C:\...)여야 한다.
    # .\ 를 붙여야 한다: Claude Code는 cmd가 현재 폴더의 실행 파일을 찾지 않게 설정해 두고 돈다.
    LAST_OUTPUT=$(cd backend && JAVA_HOME="$(cygpath -w "$jdk")" cmd.exe //c ".\\gradlew.bat build --console=plain" 2>&1)
  else
    LAST_OUTPUT=$(cd backend && JAVA_HOME="$jdk" sh ./gradlew build --console=plain 2>&1)
  fi
}

# ── 돌리고 알리기 ─────────────────────────────
failed=""
for axis in $axes; do
  if "check_$axis"; then
    [ -n "${1:-}" ] && echo "$axis: PASS"
  else
    failed="$failed $axis"
    if [ -n "${1:-}" ]; then echo "$axis: FAIL"; fi
    echo "---- $axis 실패 (마지막 20줄) ----" >&2
    echo "$LAST_OUTPUT" | tail -20 >&2
  fi
done

if [ -z "$failed" ]; then exit 0; fi
if [ -n "${1:-}" ]; then exit 1; fi   # 손으로 돌린 경우: 실패를 알리기만 한다
echo "🚫 차단됨: 검증이 실패해서 커밋할 수 없습니다 →$failed" >&2
echo "실패를 고친 뒤 다시 커밋하세요. 테스트를 건너뛰려고 우회하지 마세요." >&2
exit 2
