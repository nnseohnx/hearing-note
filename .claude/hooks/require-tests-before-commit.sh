#!/usr/bin/env bash
# PreToolUse 훅(Bash): Claude가 git commit을 하려 하면, 바뀐 축의 검증 명령을 먼저 돌려 실패하면 커밋을 막는다.
# CLAUDE.md "고친 뒤 반드시 테스트"를 사람이 매번 기억하지 않아도 되게 강제한다. (Final-Proj의 같은 이름 훅을 세 축에 맞게 고침)
#   core/ 를 고쳤으면      → pytest (poetry가 있으면 poetry run pytest, 없으면 core/.venv의 파이썬으로)
#   frontend/ 를 고쳤으면  → npm run build, npm run lint
#   backend/ 를 고쳤으면   → gradlew build (JDK 17로)
#   셋 다 안 고쳤으면(문서만 등) → 아무것도 돌리지 않는다
# 이 훅은 Claude Code가 실행하는 명령만 본다. 사람이 자기 터미널에서 하는 커밋은 막지 않는다.
. "$(dirname "$0")/lib.sh"
cmd=$(json_field tool_input.command)

# 커밋 명령인가 · 어느 폴더에서 하는가 (git -C 폴더 commit, git -c k=v commit 같은 꼴도 잡는다)
where=$(gitcmd commit-dir "$cmd"); rc=$?
if [ $rc -ne 0 ]; then echo "$cmd" | grep -qE 'git\s.*commit' && where=.; fi   # 파이썬이 없거나 도우미가 죽으면 글자로 본다
[ -n "$where" ] || exit 0
cd "$where" 2>/dev/null || cd .
root=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$root" || exit 0

# 다른 저장소로 가는 커밋이면 이 저장소의 시험을 돌리지 않는다
hook_root=$(cd "$(dirname "$0")/../.." && pwd -P)
[ "$(pwd -P)" = "$hook_root" ] || exit 0

# 커밋에 들어갈 수 있는 파일: 아직 git add 전일 수도 있어서(git add x && git commit) 바뀐 파일과 새 파일을 넓게 본다
changed=$( { git diff HEAD --name-only 2>/dev/null || git diff --cached --name-only; git ls-files --others --exclude-standard; } )
has() { echo "$changed" | grep -q "^$1/"; }

failed=""
report() {   # report <이름> <출력>
  failed="$failed $1"
  echo "---- $1 실패 (마지막 20줄) ----" >&2
  echo "$2" | tail -20 >&2
}

# ---- Core: README "Core"와 같은 명령. Windows는 py -3.11 -m poetry, Mac/Linux는 poetry ----
if has core; then
  if command -v py >/dev/null 2>&1 && py -3.11 -m poetry --version >/dev/null 2>&1; then
    out=$(cd core && py -3.11 -m poetry run pytest -q 2>&1) || report "core(pytest)" "$out"
  elif command -v poetry >/dev/null 2>&1; then
    out=$(cd core && poetry run pytest -q 2>&1) || report "core(pytest)" "$out"
  else
    report "core(pytest)" "Poetry를 찾지 못했습니다. core/README.md의 '필요한 것'대로 설치하세요.
  Windows: py -3.11 -m pip install --user poetry   그다음 core 폴더에서 py -3.11 -m poetry install
  Mac/Linux: poetry 설치 후 core 폴더에서 poetry install"
  fi
fi

# ---- Frontend: README "Frontend"와 같은 명령 (Node.js 22.x, npm) ----
if has frontend; then
  if ! command -v npm >/dev/null 2>&1; then
    report "frontend" "npm을 찾지 못했습니다. Node.js 22.x LTS를 설치하세요."
  elif [ ! -d frontend/node_modules ]; then
    report "frontend" "frontend/node_modules가 없습니다. frontend 폴더에서 'npm ci'를 먼저 하세요."
  else
    out=$(cd frontend && npm run build 2>&1) || report "frontend(npm run build)" "$out"
    out=$(cd frontend && npm run lint 2>&1) || report "frontend(npm run lint)" "$out"
  fi
fi

# ---- Backend: README "Backend"와 같은 명령. Gradle은 JDK 17로 돌린다 ----
if has backend; then
  # JAVA_HOME이 17이 아니면 기본 설치 폴더에서 찾는다(실행.bat과 같은 순서 + Mac/Linux 위치)
  jdk=""
  if [ -n "$JAVA_HOME" ] && grep -q 'JAVA_VERSION="17\.' "$JAVA_HOME/release" 2>/dev/null; then jdk="$JAVA_HOME"; fi
  if [ -z "$jdk" ]; then
    for d in "/c/Program Files/Eclipse Adoptium/jdk-17"* "/c/Program Files/Java/jdk-17"* "/c/Program Files/Microsoft/jdk-17"* \
             /usr/lib/jvm/*17*; do
      [ -f "$d/release" ] && jdk="$d"
    done
  fi
  if [ -z "$jdk" ] && [ -x /usr/libexec/java_home ]; then jdk=$(/usr/libexec/java_home -v 17 2>/dev/null); fi
  if [ -z "$jdk" ]; then
    report "backend(gradlew build)" "JDK 17을 찾지 못했습니다. README '빌드·실행'대로 설치하세요 (Windows: winget install EclipseAdoptium.Temurin.17.JDK)."
  elif [ -n "$IS_WINDOWS" ]; then
    # Windows는 README대로 .\gradlew.bat. cmd에 넘기는 JAVA_HOME은 Windows 경로(C:\...)여야 한다.
    # 앞의 .\ 를 빼면 안 된다: Claude Code는 NoDefaultCurrentDirectoryInExePath=1로 돌아서 cmd가 현재 폴더의 파일을 찾지 않는다.
    out=$(cd backend && JAVA_HOME="$(cygpath -w "$jdk")" cmd.exe //c ".\\gradlew.bat build --console=plain" 2>&1) || report "backend(gradlew.bat build)" "$out"
  else
    out=$(cd backend && JAVA_HOME="$jdk" sh ./gradlew build --console=plain 2>&1) || report "backend(./gradlew build)" "$out"
  fi
fi

if [ -n "$failed" ]; then
  echo "🚫 차단됨: 검증이 실패해서 커밋할 수 없습니다 →$failed" >&2
  echo "실패를 고친 뒤 다시 커밋하세요. 테스트를 건너뛰려고 우회하지 마세요." >&2
  exit 2
fi
exit 0
