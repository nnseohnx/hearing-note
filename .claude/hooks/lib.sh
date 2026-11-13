# 훅 공용 도우미: 각 훅이 `. "$(dirname "$0")/lib.sh"`로 불러 쓴다.
# jq나 python3가 없는 컴퓨터(Windows)에서도 훅이 돌게 한다. (Final-Proj의 같은 파일에서 가져옴)

# json_field <a.b.c>: 훅이 받은 JSON(stdin)에서 값 하나를 꺼낸다. jq → node → 파이썬 순서로 시도한다.
#   셋 다 없으면 원문 그대로 낸다. 빈 값을 내면 막아야 할 명령을 못 읽고 그냥 통과시키기 때문이다.
json_field() {
  if command -v jq >/dev/null 2>&1; then
    jq -r ".$1 // empty" 2>/dev/null
  elif command -v node >/dev/null 2>&1; then
    node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{try{let v=JSON.parse(s);for(const k of process.argv[1].split("."))v=v==null?v:v[k];if(v!=null)process.stdout.write(typeof v==="string"?v:JSON.stringify(v))}catch{}})' "$1" 2>/dev/null
  elif [ -n "$PY" ]; then
    "$PY" -X utf8 -c 'import json, sys
try:
    v = json.load(sys.stdin)
    for k in sys.argv[1].split("."):
        v = v.get(k) if isinstance(v, dict) else None
    if v is not None:
        sys.stdout.write(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
except Exception:
    pass' "$1" 2>/dev/null
  else
    cat
  fi
}

# gitcmd <danger|commit-dir> "<명령>": 셸 명령을 git 호출로 풀어서 판정한다(gitcmd.py). 파이썬이 없으면 끝 코드 3.
gitcmd() {
  [ -n "$PY" ] || return 3
  "$PY" -X utf8 -I "$(dirname "${BASH_SOURCE[0]}")/gitcmd.py" "$@" 2>/dev/null
}

# PY: 실제로 돌아가는 파이썬 실행 파일. 없으면 빈 값.
#   Mac/Linux는 python3, Windows는 README대로 설치한 `py -3.11`(파이썬 런처)을 찾는다.
#   Windows의 python3는 스토어 설치 안내 껍데기일 수 있어 `-c ""`로 실제로 돌려 본다.
PY=""
for _c in python3 python; do
  if "$_c" -c "" >/dev/null 2>&1; then PY="$_c"; break; fi
done
if [ -z "$PY" ] && command -v py >/dev/null 2>&1; then
  for _v in -3.11 -3; do
    _exe=$(py "$_v" -c "import sys; print(sys.executable)" 2>/dev/null | tr -d '\r')
    if [ -n "$_exe" ]; then
      command -v cygpath >/dev/null 2>&1 && _exe=$(cygpath -u "$_exe")
      PY="$_exe"; break
    fi
  done
fi

# IS_WINDOWS: Git Bash(msys)·Cygwin에서 돌고 있으면 1
case "${OSTYPE:-}" in msys*|cygwin*) IS_WINDOWS=1 ;; *) IS_WINDOWS="" ;; esac

# Windows 파이썬은 출력이 cp949라 한글이 깨진다. 훅이 부르는 파이썬은 UTF-8로.
export PYTHONIOENCODING=utf-8
