"""hearing-note의 Claude Code 훅이 함께 쓰는 판정 도구.

각 훅(.sh)은 Claude Code가 넘겨준 JSON을 표준 입력으로 이 파일에 넘기고, 판정은 여기서 한다.

    python guard.py danger           강제 푸시 · reset --hard · clean -f 를 막는다
    python guard.py secrets          커밋 명령이면 커밋될 변경에서 비밀값을 찾는다
    python guard.py secrets --staged 훅 JSON 없이 staged 변경만 검사한다(사람이 손으로 돌릴 때)
    python guard.py merged-push      이미 병합된 PR의 브랜치로 푸시하면 막는다
    python guard.py commit-dir       커밋 명령이면 그 폴더를 출력한다(require-tests-before-commit.sh가 씀)

끝 코드: 0이면 통과, 2면 막음(이유는 stderr). Claude Code는 끝 코드 2를 "막음"으로 읽는다.
파이썬 표준 라이브러리만 쓴다(훅은 core의 가상환경 밖에서 돈다).
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

BLOCK = 2
HERE = Path(__file__).resolve()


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
_HEREDOC_START = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1")
_MAX_DEPTH = 3   # bash -c "bash -c '…'" 처럼 겹친 것은 세 겹까지만 푼다


def _program_name(word: str) -> str:
    """'/usr/bin/git', 'C:\\Program Files\\Git\\cmd\\git.exe', '`git' → 'git'"""
    name = word.strip("`").replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def _drop_heredoc_bodies(text: str) -> str:
    """<<EOF … EOF 사이의 줄은 명령이 아니라 글이므로 뺀다(커밋 메시지를 heredoc으로 넘길 때)."""
    kept, closing = [], None
    for line in text.splitlines():
        if closing is not None:
            if line.strip() == closing:
                closing = None
            continue
        kept.append(line)
        found = _HEREDOC_START.search(line)
        if found:
            closing = found.group(2)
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
        return "git clean -f"
    return ""


# git push 에서 값을 하나 받는 옵션 (그 값은 원격·브랜치 이름이 아니다)
_PUSH_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}


def push_branches(call: GitCall) -> list[str]:
    """git push 가 올리는 원격 브랜치 이름들. 지우는 푸시는 빈 목록, 브랜치를 안 적었으면 ['HEAD']."""
    if call.sub != "push":
        return []
    args = _options_part(call.args)
    if "--delete" in args or _short_flag(args, "d"):
        return []
    positional, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in _PUSH_WITH_VALUE:
            skip = True
        elif not a.startswith("-"):
            positional.append(a)
    refspecs = positional[1:]   # 첫 낱말은 원격(origin)
    if not refspecs:
        return ["HEAD"]
    branches = []
    for spec in refspecs:
        spec = spec.lstrip("+")
        if spec.startswith(":"):          # :브랜치 는 지우는 푸시
            continue
        target = spec.split(":", 1)[-1]
        branches.append(target.removeprefix("refs/heads/"))
    return branches


# ─────────────────────────────────────────────────────────────
# 3. 비밀값 찾기
# ─────────────────────────────────────────────────────────────

_SECRET_SHAPES = [
    ("Anthropic API 키", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("OpenAI API 키", re.compile(r"sk-(?!ant-)(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("AWS 액세스 키", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub 토큰", re.compile(r"\bgh[opsur]_[A-Za-z0-9]{36,}|\bgithub_pat_\w{22,}")),
    ("Slack 토큰", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("Slack 웹훅 주소", re.compile(r"hooks\.slack\.com/services/[A-Za-z0-9/]{20,}")),
    ("Google API 키", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("JWT 토큰", re.compile(r"\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}")),
    ("개인 키", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
]
# password = "…", api_key: '…' 처럼 이름이 비밀값인 변수에 따옴표로 값을 넣은 줄
_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b[\w.-]*?(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)"
    r"[\w-]*\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']")
# 이런 글자가 들어 있으면 진짜 값이 아니라 예시로 본다
_LOOKS_LIKE_EXAMPLE = re.compile(
    r"(?i)[<>{}$]|your|example|sample|changeme|placeholder|dummy|fake|insecure|do-not-use|development|xxxx|\*\*\*|여기에")
# 올리면 안 되는 파일(.gitignore 맨 위 목록과 같게 맞춘다). .env.example 같은 예시 파일은 된다
_FORBIDDEN_FILE = re.compile(
    r"(^|/)(\.env(?!\.(example|sample|template)$)(\.[^/]*)?|id_rsa|id_ed25519|credentials\.json)$"
    r"|\.(pem|key|p12|pfx)$")
_ALLOW_MARK = "secret-check: allow"
_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"   # 첫 커밋 전이라 HEAD가 없을 때 비교 대상


def _git(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def _hide(value: str) -> str:
    return f"{value[:4]}…({len(value)}자)"


def secrets_in_line(text: str) -> list[tuple[str, str]]:
    """한 줄에서 찾은 (종류, 가린 값) 목록"""
    if _ALLOW_MARK in text:
        return []
    hits = [(kind, _hide(m.group(0))) for kind, rx in _SECRET_SHAPES for m in rx.finditer(text)]
    for m in _SECRET_ASSIGNMENT.finditer(text):
        value = m.group(2)
        # 예시 글이거나, 값이 환경변수 이름(ANTHROPIC_API_KEY)일 뿐이면 넘어간다
        if not _LOOKS_LIKE_EXAMPLE.search(value) and not re.fullmatch(r"[A-Z][A-Z0-9_]+", value):
            hits.append((f"{m.group(1)} 값", _hide(value)))
    return hits


def _added_lines_from_diff(diff_text: str):
    """unified diff 에서 새로 들어간 줄만 (파일, 줄 번호, 글) 로 꺼낸다"""
    path, number = None, 0
    for line in diff_text.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None   # +++ /dev/null 은 지운 파일
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            number = int(m.group(1)) if m else 0
        elif line.startswith("+") and path:
            yield path, number, line[1:]
            number += 1


def find_secrets(staged_only: bool) -> list[str]:
    """커밋될 변경에서 비밀값 후보를 찾아 보고 줄 목록으로 돌려준다(저장소 맨 위 폴더에서 부른다).

    staged_only=False(훅): `git add x && git commit` 을 한 번에 치면 훅이 돌 때는 아직 add 전이라,
    추적 중인 파일의 모든 변경과 무시되지 않은 새 파일까지 넓게 본다."""
    base = "HEAD" if _git("rev-parse", "--verify", "-q", "HEAD").returncode == 0 else _EMPTY_TREE
    which = ["--cached"] if staged_only else [base]
    if staged_only and base == _EMPTY_TREE:
        which = ["--cached", _EMPTY_TREE]
    diff = _git("diff", *which, "-U0", "--no-color", "--no-ext-diff").stdout
    files = _git("diff", *which, "--name-only", "--diff-filter=ACMR").stdout.splitlines()
    added = list(_added_lines_from_diff(diff))

    if not staged_only:
        for path in _git("ls-files", "--others", "--exclude-standard").stdout.splitlines():
            files.append(path)
            try:
                data = Path(path).read_bytes()
            except OSError:
                continue
            if len(data) > 1_000_000 or b"\0" in data[:4096]:   # 큰 파일·바이너리는 건너뛴다
                continue
            for n, text in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
                added.append((path, n, text))

    report = [f"  {p}  ← 올리면 안 되는 파일(비밀값 파일)" for p in sorted(set(files)) if _FORBIDDEN_FILE.search(p)]
    me = HERE.relative_to(HERE.parents[2]).as_posix()   # .claude/hooks/guard.py: 찾는 모양을 담고 있어서 뺀다
    for path, n, text in added:
        if path == me:
            continue
        report += [f"  {path}:{n}  {kind}  {shown}" for kind, shown in secrets_in_line(text)]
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


def run_secrets(command: str | None) -> int:
    staged_only = command is None
    if not staged_only:
        folder = commit_folder(command)
        if not folder:
            return 0
        try:
            os.chdir(folder)
        except OSError:
            pass
    top = _git("rev-parse", "--show-toplevel")
    if top.returncode != 0:
        return 0
    os.chdir(top.stdout.strip())
    report = find_secrets(staged_only)
    if not report:
        return 0
    _say("🚫 차단됨: 커밋하려는 변경에 비밀값으로 보이는 것이 있습니다(값은 가려서 보여 줍니다).",
         *report,
         "→ 값은 .env 에만 두고 코드에는 환경변수 이름만 쓰세요(ENV.template.md).",
         f"  일부러 남기는 예시 줄이면 그 줄 끝에 `{_ALLOW_MARK}` 를 적으세요.")
    return BLOCK if not staged_only else 1


def run_merged_push(command: str) -> int:
    for call in git_calls(command):
        for branch in push_branches(call):
            stop = _check_merged_branch(branch, call.folder)
            if stop:
                return stop
    return 0


def _check_merged_branch(branch: str, folder: str | None) -> int:
    top = _git("rev-parse", "--show-toplevel", cwd=folder)
    if top.returncode != 0:
        return 0
    repo = top.stdout.strip()
    if branch == "HEAD":
        branch = _git("rev-parse", "--abbrev-ref", "HEAD", cwd=repo).stdout.strip()
    if branch in ("", "HEAD", "main", "master"):
        return 0

    def prs(state: str) -> list[int] | None:
        try:
            out = subprocess.run(["gh", "pr", "list", "--head", branch, "--state", state, "--json", "number"],
                                 cwd=repo, capture_output=True, text=True, encoding="utf-8", timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if out.returncode != 0:
            return None
        return [pr["number"] for pr in json.loads(out.stdout or "[]")]

    merged = prs("merged")
    if merged is None:
        _say("⚠️ 병합된 브랜치 확인: gh 로 PR 상태를 읽지 못해 확인 없이 푸시합니다(gh 설치·로그인 확인).")
        return 0
    if not merged or prs("open"):
        return 0   # 병합된 적이 없거나, 같은 브랜치에 새 PR이 열려 있으면 괜찮다

    _git("fetch", "-q", "origin", "main", cwd=repo)
    local = branch if _git("rev-parse", "--verify", "-q", branch, cwd=repo).returncode == 0 else "HEAD"
    remote_copy = f"refs/remotes/origin/{branch}"
    if _git("rev-parse", "--verify", "-q", remote_copy, cwd=repo).returncode == 0:
        # 원격에 브랜치가 아직 있으면: 이번에 새로 올라갈 커밋만 센다
        # (Squash로 병합하면 원래 커밋들은 main에 없는 것처럼 보여서, main과 비교하면 잘못 막는다)
        counted = _git("rev-list", "--count", f"{remote_copy}..{local}", cwd=repo).stdout.strip()
        not_in_main = int(counted or 0)
    else:
        # 원격 브랜치를 이미 지웠으면: main에 같은 변경이 없는 커밋을 센다
        cherry = _git("cherry", "origin/main", local, cwd=repo).stdout
        not_in_main = sum(1 for line in cherry.splitlines() if line.startswith("+"))
    if not_in_main == 0:
        return 0
    numbers = ", ".join(f"#{n}" for n in merged)
    _say(f"🚫 차단됨: '{branch}'는 이미 병합된 PR({numbers})의 브랜치인데, main에 없는 커밋 {not_in_main}개를 올리려 합니다.",
         "병합이 끝난 PR에는 나중에 올린 커밋이 따라가지 않아서 main에서 빠집니다.",
         "→ 최신 main에서 새 브랜치를 따서 커밋을 옮기거나(git cherry-pick), 이 브랜치로 새 PR을 먼저 여세요.",
         "  (.claude/rules/git-workflow.md 3절)")
    return BLOCK


def main(argv: list[str]) -> int:
    job = argv[1] if len(argv) > 1 else ""
    if job == "secrets" and "--staged" in argv[2:]:
        return run_secrets(None)
    command = _hook_command()
    if job == "danger":
        return run_danger(command)
    if job == "secrets":
        return run_secrets(command)
    if job == "merged-push":
        return run_merged_push(command)
    if job == "commit-dir":
        folder = commit_folder(command)
        if folder:
            print(folder)
        return 0
    _say(f"guard.py: 모르는 일 '{job}'. 사용법은 파일 맨 위 설명을 보세요.")
    return BLOCK


if __name__ == "__main__":
    sys.exit(main(sys.argv))
