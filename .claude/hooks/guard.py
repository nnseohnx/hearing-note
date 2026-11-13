"""hearing-note의 Claude Code 훅이 함께 쓰는 판정 도구.

각 훅(.sh)은 Claude Code가 넘겨준 JSON을 표준 입력으로 이 파일에 넘기고, 판정은 여기서 한다.

    python guard.py danger           강제 푸시 · reset --hard · clean -f 를 막는다
    python guard.py secrets          커밋 명령이면 커밋될 변경에서 비밀값을 찾는다
    python guard.py secrets --staged 훅 JSON 없이 staged 변경만 검사한다(사람이 손으로 돌릴 때)
    python guard.py commit-dir       커밋 명령이면 그 폴더를 출력한다(require-tests-before-commit.sh가 씀)
    python guard.py commit-scope     커밋에 무엇이 들어갈지: staged(이미 add 한 것만) 또는 wide(알 수 없음)

끝 코드: 0이면 통과, 2면 막음(이유는 stderr). Claude Code는 끝 코드 2를 "막음"으로 읽는다.
파이썬 표준 라이브러리만 쓴다(훅은 core의 가상환경 밖에서 돈다).

알고 있는 한계: 이 도구는 실수를 막는 장치이지, 일부러 숨겨 쓴 명령까지 다 잡지는 못한다.
    놓치는 모양  큰따옴표 안의 $( … ) 와 백틱, `)&&` 처럼 기호를 붙여 쓴 것, 셸에 먹이는 heredoc(bash <<EOF) 의 본문,
                 PowerShell 의 백틱 줄 잇기 · Invoke-Expression · 옵션 없는 `powershell "…"`
    잘못 막는 모양  따옴표가 닫히지 않은 명령(예: PowerShell here-string 안의 아포스트로피)은 글자로 거칠게 나눠 본다
"""

from __future__ import annotations

import fnmatch
import json
import math
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

BLOCK = 2
HERE = Path(__file__).resolve()

# -I 로 띄우면 이 파일이 있는 폴더가 모듈 검색 경로에 없으므로 직접 넣는다.
# 훅 폴더에 __pycache__ 가 생기지 않게 한다(훅은 명령마다 새로 뜨므로 캐시가 주는 이득도 작다).
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent))
import secret_rules  # noqa: E402  (gitleaks 규칙을 옮긴 파일)


# ─────────────────────────────────────────────────────────────
# 1. 셸 명령을 "실제로 실행되는 프로그램" 목록으로 풀기
#
# 글자만 찾으면 두 가지가 틀린다.
#   - 놓침: `bash -c "git reset --hard"`, `env git push -f`, `(git clean -fd)`
#   - 잘못 막음: 커밋 메시지나 heredoc 안에 적힌 "git push --force" 같은 글
# 그래서 셸처럼 따옴표를 지키며 낱말로 나누고, 앞에 붙은 감싸개(env, sudo …)를 벗겨서 본다.
# ─────────────────────────────────────────────────────────────

# 명령과 명령 사이를 나누는 기호. ( ) 를 넣어서 $( … ) 와 ( … ) 안의 명령도 따로 본다.
_SPLITTERS = {";", ";;", "&", "&&", "|", "||", "|&", "(", ")"}
# 명령 앞에 올 수 있는 셸 낱말: 이것들을 지나야 진짜 프로그램 이름이 나온다
_SHELL_WORDS = {"!", "{", "}", "if", "then", "else", "elif", "fi", "do", "done",
                "while", "until", "time"}
# 다른 프로그램을 대신 실행시키는 감싸개 → 값을 받는 옵션들
_WRAPPERS = {
    "env": {"-u", "--unset", "-C", "--chdir"},
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-U"},
    "nice": {"-n", "--adjustment"},
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "xargs": {"-I", "-n", "-L", "-P", "-d", "-E", "-s"},
    "command": set(), "builtin": set(), "exec": set(), "nohup": set(), "winpty": set(),
}
# 글 한 덩어리를 명령으로 다시 실행하는 프로그램 → 그 글을 꺼내는 옵션
_RUNNERS = {
    "bash": "-c", "sh": "-c", "zsh": "-c", "dash": "-c", "ksh": "-c",
    "cmd": "/c", "powershell": "-command", "pwsh": "-command",
}
# heredoc 시작: <<EOF, <<-EOF, <<'EOF', <<"END-MSG", <<\EOF.  <<< (here-string)은 heredoc이 아니다
_HEREDOC_START = re.compile(r"<<(?!<)-?\s*\\?(['\"]?)([A-Za-z_][\w-]*)\1")
_MAX_DEPTH = 3   # bash -c "bash -c '…'" 처럼 겹친 것은 세 겹까지만 푼다


def _program_name(word: str) -> str:
    """'/usr/bin/git', 'C:\\Program Files\\Git\\cmd\\git.exe', '`git' → 'git'"""
    name = word.strip("`").replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def _drop_heredoc_bodies(text: str) -> str:
    """<<EOF … EOF 사이의 줄은 명령이 아니라 글이므로 뺀다(커밋 메시지를 heredoc으로 넘길 때)."""
    kept, closing, quote = [], None, None
    for line in text.splitlines():
        if closing is not None:
            if line.strip() == closing:
                closing = None
            continue
        kept.append(line)
        # 따옴표 밖에 있는 << 만 heredoc으로 본다. 따옴표는 여러 줄에 걸칠 수 있어 상태를 줄 사이에 이어 간다.
        i = 0
        while i < len(line):
            ch = line[i]
            if quote:
                if ch == "\\" and quote == '"':
                    i += 1                       # \" 처럼 한 글자를 건너뛴다
                elif ch == quote:
                    quote = None
            elif ch in "'\"":
                quote = ch
            elif ch == "\\":
                i += 1
            elif ch == "<":
                found = _HEREDOC_START.match(line, i) if closing is None else None
                if found:
                    closing = found.group(2)
                    i = found.end()
                    continue
                while i + 1 < len(line) and line[i + 1] == "<":   # <<< 를 << 로 다시 읽지 않게 한 번에 지난다
                    i += 1
            i += 1
    return "\n".join(kept)


def _words_by_command(text: str) -> list[list[str]]:
    """명령 글 → 명령마다의 낱말 목록."""
    text = _drop_heredoc_bodies(text).replace("\\\n", " ")   # 줄 끝 \ 로 이어 쓴 줄은 한 줄로
    text = text.replace("\r", "").replace("\n", " ; ")        # 줄바꿈도 명령 사이 구분이다
    lexer = shlex.shlex(text, posix=True, punctuation_chars="();<>|&")
    lexer.whitespace_split = True
    # shlex는 낱말 가운데의 #부터 끝까지를 주석으로 지워 버린다(셸은 그러지 않는다).
    # 줄을 이미 한 줄로 합쳤으므로 그러면 뒤의 명령을 통째로 놓친다 → 주석 처리를 끈다(막는 쪽).
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        # 따옴표가 닫히지 않은 글: 셸처럼 읽을 수 없으니 기호와 빈칸으로 거칠게 나눈다(놓치는 것보다 낫다)
        return [part.split() for part in re.split(r"[;&|()\n]+", text)]

    commands, current, skip_target = [], [], False
    for tok in tokens:
        if skip_target:                  # > 파일, 2> 파일 의 '파일' 낱말
            skip_target = False
            continue
        if tok in _SPLITTERS:
            commands.append(current)
            current = []
        elif set(tok) <= set("<>&|") and ("<" in tok or ">" in tok):
            if current and current[-1].isdigit():   # 2> 의 2
                current.pop()
            skip_target = True
        else:
            current.append(tok)
    commands.append(current)
    return [c for c in commands if c]


def _unwrap(words: list[str]) -> list[str]:
    """명령 앞의 변수 지정(A=1), 셸 낱말(if, !), 감싸개(env, sudo, timeout 10 …)를 벗긴다."""
    words = list(words)
    while words:
        head = words[0]
        if head in _SHELL_WORDS or re.match(r"^[A-Za-z_]\w*=", head):
            words.pop(0)
            continue
        name = _program_name(head)
        if name not in _WRAPPERS:
            break
        words.pop(0)
        takes_value = _WRAPPERS[name]
        while words and words[0].startswith("-"):
            opt = words.pop(0)
            if opt in takes_value and words:
                words.pop(0)
        if name == "timeout" and words and re.match(r"^\d", words[0]):
            words.pop(0)   # timeout 의 시간 값
    return words


def programs(text: str, depth: int = 0) -> list[list[str]]:
    """명령 글에서 실제로 실행되는 프로그램마다 [이름, 인자…] 를 돌려준다.
    bash -c "…", cmd /c …, powershell -Command "…", eval "…" 안의 명령도 풀어서 같이 낸다."""
    found = []
    for words in _words_by_command(str(text or "")):
        words = _unwrap(words)
        if not words:
            continue
        name = _program_name(words[0])
        if depth < _MAX_DEPTH and name == "eval":
            found += programs(" ".join(words[1:]), depth + 1)
            continue
        if depth < _MAX_DEPTH and name in _RUNNERS:
            flag = _RUNNERS[name]
            for i, w in enumerate(words[1:], 1):
                low = w.lower()
                is_flag = low == flag or (flag == "-c" and re.match(r"^-[a-z]*c[a-z]*$", low)) \
                    or (flag == "-command" and low in ("-c", "-com", "-comm", "-comma", "-comman"))
                if is_flag:
                    rest = words[i + 1:]
                    script = rest[0] if flag == "-c" and rest else " ".join(rest)
                    found += programs(script, depth + 1)
                    break
            continue
        found.append([name] + words[1:])
    return found


# ─────────────────────────────────────────────────────────────
# 2. git 호출 읽기
# ─────────────────────────────────────────────────────────────

# git 과 하위 명령 사이에 올 수 있는, 값을 하나 받는 옵션
_GIT_GLOBAL_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}


@dataclass
class GitCall:
    sub: str                                   # push, commit, reset …
    args: list[str] = field(default_factory=list)
    folder: str | None = None                  # git -C <폴더> 로 정한 곳. 없거나 알 수 없으면 None


def _resolve_folder(base: str | None, value: str) -> str | None:
    if "$(" in value or "`" in value:
        return None
    path = os.path.expanduser(os.path.expandvars(value))
    return os.path.join(base, path) if base else path


def git_calls(text: str) -> list[GitCall]:
    calls = []
    for prog in programs(text):
        if prog[0] != "git":
            continue
        i, folder = 1, None
        while i < len(prog) and prog[i].startswith("-"):
            if prog[i] in _GIT_GLOBAL_WITH_VALUE and i + 1 < len(prog):
                if prog[i] == "-C":
                    folder = _resolve_folder(folder, prog[i + 1])
                i += 2
            else:
                i += 1
        if i < len(prog):
            if folder is not None and not os.path.isdir(folder):
                folder = None
            calls.append(GitCall(prog[i], prog[i + 1:], folder))
    return calls


def _short_flag(args: list[str], letter: str) -> bool:
    """-f, -fd, -xdf 처럼 짧은 옵션 묶음 안에 letter 가 있나"""
    return any(re.fullmatch(r"-[A-Za-z]+", a) and letter in a[1:] for a in args)


def _options_part(args: list[str]) -> list[str]:
    """'--' 뒤는 파일 이름이라 옵션으로 보지 않는다"""
    return args[: args.index("--")] if "--" in args else args


def why_dangerous(call: GitCall) -> str:
    args = _options_part(call.args)
    if call.sub == "push":
        if any(a == "--force" or a.startswith(("--force-with-lease", "--force-if-includes")) for a in args) \
                or _short_flag(args, "f"):
            return "git push --force(강제 푸시)"
        if any(a.startswith("+") and len(a) > 1 for a in args):
            return "git push +브랜치(강제 푸시와 같음)"
    if call.sub == "reset" and "--hard" in args:
        return "git reset --hard"
    if call.sub == "clean" and ("--force" in args or _short_flag(args, "f")):
        if "--dry-run" in args or _short_flag(args, "n"):
            return ""                     # -n 이 붙으면 지울 것을 보여 주기만 한다
        return "git clean -f"
    return ""


# ─────────────────────────────────────────────────────────────
# 3. 비밀값 찾기
#
# 찾는 규칙은 secret_rules.py 에 있다(gitleaks 의 규칙을 옮긴 것). 여기는 그 규칙을 줄마다 대 보는 부분이다.
# gitleaks 와 같은 순서로 본다: 낱말(keywords)로 먼저 거르고 → 정규식 → 무작위 정도(entropy) → 예외 목록.
# ─────────────────────────────────────────────────────────────

# gitleaks 와 같은 표식: 이 글자가 있는 줄은 검사하지 않는다(일부러 남기는 예시 줄)
_ALLOW_MARK = "gitleaks:allow"
_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"   # 첫 커밋 전이라 HEAD가 없을 때 비교 대상
_GENERIC = "generic-api-key"

# 올리면 안 되는 파일. .gitignore 맨 위 목록과 같게 맞춘다(.env.example 같은 예시 파일은 된다)
_FORBIDDEN_NAMES = ("*.pem", "*.key", "*.p12", "*.pfx", "id_rsa", "id_ed25519", "credentials.json")
_ENV_EXAMPLES = {".env.example", ".env.sample", ".env.template"}


def is_forbidden_file(path: str) -> bool:
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    if name.startswith(".env"):
        return name not in _ENV_EXAMPLES
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in _FORBIDDEN_NAMES)


def _compile(patterns) -> list[re.Pattern]:
    # re.ASCII: 원본 규칙이 쓰인 Go 정규식처럼 \w 를 영문 · 숫자 · _ 로만 읽는다
    return [re.compile(p, re.ASCII) for p in patterns]


@dataclass
class _Rule:
    id: str
    regex: re.Pattern
    entropy: float
    keywords: tuple
    allow_secret: list
    allow_match: list
    allow_line: list


_RULES = [
    _Rule(r["id"], re.compile(r["regex"], re.ASCII), r.get("entropy", 0), tuple(r.get("keywords", ())),
          _compile(r.get("allow_secret", ())), _compile(r.get("allow_match", ())), _compile(r.get("allow_line", ())))
    for r in secret_rules.RULES
]
_ALLOW_SECRET_ANYWHERE = _compile(secret_rules.GLOBAL_ALLOW_SECRET)
_SKIP_PATHS = _compile(secret_rules.GLOBAL_ALLOW_PATHS)
_RULES_FILE = HERE.parent.joinpath("secret_rules.py").relative_to(HERE.parents[2]).as_posix()


def _entropy(text: str) -> float:
    """글자가 얼마나 고르게 섞였는지(섀넌 엔트로피). 무작위로 만든 키는 높고, 낱말이나 반복되는 글은 낮다."""
    if not text:
        return 0.0
    counts: dict[str, int] = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    return -sum(n / len(text) * math.log2(n / len(text)) for n in counts.values())


def _is_allowed(rule: _Rule, secret: str, match: str, line: str) -> bool:
    if rule.entropy and _entropy(secret) < rule.entropy:
        return True
    if any(rx.search(secret) for rx in rule.allow_secret + _ALLOW_SECRET_ANYWHERE):
        return True
    if any(word in secret.lower() for word in secret_rules.GLOBAL_STOPWORDS):
        return True
    return any(rx.search(match) for rx in rule.allow_match) or any(rx.search(line) for rx in rule.allow_line)


def secrets_in_line(text: str) -> list[str]:
    """한 줄에서 걸린 규칙 이름들. 찾은 값은 돌려주지 않는다(화면과 기록에 비밀값을 다시 찍지 않으려고)."""
    if _ALLOW_MARK in text:
        return []
    low = text.lower()
    hits = []
    for rule in _RULES:
        if rule.keywords and not any(word in low for word in rule.keywords):
            continue
        for m in rule.regex.finditer(text):
            secret = next((g for g in m.groups() if g), m.group(0))
            if not _is_allowed(rule, secret, m.group(0), text):
                hits.append(rule.id)
                break
    if len(hits) > 1 and _GENERIC in hits:
        hits.remove(_GENERIC)        # 종류를 아는 규칙이 잡았으면 이름으로 찾는 일반 규칙은 겹쳐 알리지 않는다
    return hits


def _git(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess:
    # core.quotepath=off: 한글 파일 이름을 "\355…" 로 바꾸지 않고 그대로 받는다
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


_HUNK_START = re.compile(r"^@@ -\S+ \+(\d+)")


def _new_lines(*diff_args: str):
    """git diff 가 '새로 들어간 줄'이라고 한 것만 (파일, 줄 번호, 글) 로 낸다."""
    diff = _git("diff", *diff_args, "--unified=0", "--no-color", "--no-ext-diff").stdout
    path, number = None, 0
    for row in diff.splitlines():
        if row.startswith("+++ "):
            path = row[6:] if row.startswith("+++ b/") else None     # '+++ /dev/null' 은 지운 파일
        elif row.startswith("@@"):
            found = _HUNK_START.match(row)
            number = int(found.group(1)) if found else 0
        elif path and row.startswith("+"):
            yield path, number, row[1:]
            number += 1


def _changed_names(*diff_args: str) -> list[str]:
    return _git("diff", *diff_args, "--name-only", "--diff-filter=ACMR").stdout.splitlines()


def _untracked() -> tuple[list[str], list[tuple[str, int, str]]]:
    """git 이 아직 모르는 새 파일(.gitignore 에 걸린 것은 빼고)의 이름과 줄들. 큰 파일 · 바이너리는 이름만."""
    names = _git("ls-files", "--others", "--exclude-standard").stdout.splitlines()
    lines = []
    for path in names:
        try:
            data = Path(path).read_bytes()
        except OSError:
            continue
        if len(data) > 1_000_000 or b"\0" in data[:4096]:
            continue
        lines += [(path, n, text) for n, text in enumerate(data.decode("utf-8", "replace").splitlines(), 1)]
    return names, lines


def find_secrets(scope: str) -> list[str]:
    """커밋에 들어갈 변경에서 비밀값 후보를 찾아 보고 줄 목록으로 돌려준다(저장소 맨 위 폴더에서 부른다).

    scope 'staged': 담긴 것(index)만 본다. 이미 git add 한 것만 커밋하는 명령일 때.
    scope 'wide'  : 담긴 것에 더해, 아직 담지 않은 변경과 새 파일까지 본다.
                    `git add x && git commit` 을 한 번에 치면 훅이 돌 때는 아직 add 전이기 때문이다.
    두 경우 모두 담긴 것은 반드시 본다. 작업 폴더에서만 키를 지우고 다시 add 하지 않은 변경도 커밋되기 때문이다."""
    base = "HEAD" if _git("rev-parse", "--verify", "-q", "HEAD").returncode == 0 else _EMPTY_TREE
    names = set(_changed_names("--cached", base))
    lines = list(_new_lines("--cached", base))
    if scope != "staged":
        names.update(_changed_names(base))
        lines += _new_lines(base)
        new_names, new_lines = _untracked()
        names.update(new_names)
        lines += new_lines

    report = [f"  {p}  ← 올리면 안 되는 파일(비밀값 파일)" for p in sorted(names) if is_forbidden_file(p)]
    seen = set()
    for item in lines:
        path, number, text = item
        if item in seen or path == _RULES_FILE or any(rx.search(path) for rx in _SKIP_PATHS):
            continue
        seen.add(item)
        report += [f"  {path}:{number}  {rule_id}" for rule_id in secrets_in_line(text)]
    return report


# ─────────────────────────────────────────────────────────────
# 4. 훅으로 쓰는 일들
# ─────────────────────────────────────────────────────────────

def _say(*lines: str) -> None:
    print("\n".join(lines), file=sys.stderr)


def _hook_command() -> str:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return ""
    return str((data.get("tool_input") or {}).get("command") or "")


def run_danger(command: str) -> int:
    for call in git_calls(command):
        why = why_dangerous(call)
        if why:
            _say(f"🚫 차단됨: {why}는 Claude가 실행하지 않습니다.",
                 "강제 푸시는 팀원의 커밋을 지우고, reset --hard · clean -f 는 커밋하지 않은 작업을 되살릴 수 없게 지웁니다.",
                 "꼭 필요하면 사람이 이유를 알고 자기 터미널에서 직접 하세요. (.claude/rules/git-workflow.md 4절)",
                 f"명령: {command}")
            return BLOCK
    return 0


def commit_folder(command: str) -> str:
    for call in git_calls(command):
        if call.sub == "commit":
            return call.folder or "."
    return ""


# git commit 에서 값을 하나 받는 옵션 (그 값은 파일 이름이 아니다)
_COMMIT_WITH_VALUE = {"-m", "--message", "-F", "--file", "-C", "--reuse-message", "-c", "--reedit-message",
                      "--author", "--date", "-t", "--template", "--fixup", "--squash", "--cleanup", "--trailer"}
# 커밋 직전에 담긴 것(index)을 바꾸는 커밋 옵션: -a 는 추적 중인 변경 전부, -i · -o · -p 는 고른 파일
_COMMIT_PICKS_FILES = {"--all", "--include", "--only", "--patch", "--interactive"}
# 담긴 것을 바꾸지 않는 git 명령. 커밋 말고는 이것들만 있어야 "이미 add 한 것만" 커밋된다고 볼 수 있다
_LEAVES_INDEX_ALONE = {"status", "diff", "log", "show", "rev-parse", "branch", "fetch", "push"}


def _commits_staged_only(args: list[str]) -> bool:
    """git commit 의 인자가 '이미 add 해 둔 것만 커밋'하는 모양인가. 모르는 모양이면 False(넓게 보는 쪽)."""
    if "--" in args or any(a in _COMMIT_PICKS_FILES or a.startswith("--pathspec-from-file") for a in args):
        return False
    if any(_short_flag(args, letter) for letter in "aiop"):
        return False
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a in _COMMIT_WITH_VALUE or (re.fullmatch(r"-[A-Za-z]+", a) and a[-1] in "mFCct"):
            skip = True          # -m "메시지", -sm "메시지" 의 메시지
        elif not a.startswith("-"):
            return False         # 파일 이름을 준 커밋: git commit a.py -m "…"
    return True


def commit_scope(command: str) -> str:
    """커밋에 무엇이 들어갈지를 명령만 보고 가늠한다.

    'staged': 이미 git add 해 둔 것만 커밋된다. 훅은 담긴 파일만 보면 된다.
    'wide'  : `git add x && git commit`, `git commit -a` 처럼 훅이 도는 지금은 무엇이 담길지 알 수 없다.
              훅은 바뀐 파일과 새 파일을 넓게 본다."""
    for call in git_calls(command):
        if call.sub == "commit":
            if not _commits_staged_only(call.args):
                return "wide"
        elif call.sub not in _LEAVES_INDEX_ALONE:
            return "wide"
    return "staged"


def run_secrets(command: str | None) -> int:
    by_hand = command is None        # 사람이 `check-secrets.sh --staged` 로 돌린 경우
    scope = "staged"
    if not by_hand:
        folder = commit_folder(command)
        if not folder:
            return 0
        scope = commit_scope(command)
        try:
            os.chdir(folder)
        except OSError:
            pass
    top = _git("rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return 0
    os.chdir(top.stdout.strip())
    report = find_secrets(scope)
    if not report:
        return 0
    _say("🚫 차단됨: 커밋에 들어갈 변경에서 비밀값으로 보이는 것을 찾았습니다(찾은 값은 화면에 찍지 않습니다).",
         *report,
         "→ 값은 .env 에만 두고 코드에는 환경변수 이름만 쓰세요(ENV.template.md).",
         f"  비밀값이 아닌데 걸렸으면 그 줄 끝에 `{_ALLOW_MARK}` 를 적으세요. 오른쪽 이름은 걸린 규칙입니다(.claude/hooks/secret_rules.py).")
    return 1 if by_hand else BLOCK


def main(argv: list[str]) -> int:
    job = argv[1] if len(argv) > 1 else ""
    if job == "secrets" and "--staged" in argv[2:]:
        return run_secrets(None)
    command = _hook_command()
    if job == "danger":
        return run_danger(command)
    if job == "secrets":
        return run_secrets(command)
    if job == "commit-dir":
        folder = commit_folder(command)
        if folder:
            print(folder)
        return 0
    if job == "commit-scope":
        print(commit_scope(command))
        return 0
    _say(f"guard.py: 모르는 일 '{job}'. 사용법은 파일 맨 위 설명을 보세요.")
    return BLOCK


if __name__ == "__main__":
    sys.exit(main(sys.argv))
