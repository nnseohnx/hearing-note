# 훅 공용 도우미: 셸 명령 한 줄을 git 호출 목록으로 푼다. (Final-Proj의 gitcmd.py에서 필요한 부분만 가져옴)
# block-dangerous-git.sh · check-secrets.sh · require-tests-before-commit.sh가 같이 쓴다.
# 글자로만 보면 `env git push origin x --force`, `bash -c "git reset --hard"`, `git -c k=v commit` 같은 꼴이 빠져나가서
# 따옴표를 지키며 낱말로 나눈 뒤 ; && || | 에서 조각을 나눠 본다. 따옴표·heredoc 안의 글은 명령으로 보지 않는다.
import os
import re
import shlex

WRAP = {"env", "sudo", "command", "exec", "nohup", "time", "timeout", "nice"}
WRAP_VALUE = {"env": {"-u", "--unset", "-C", "--chdir", "-S"}, "sudo": {"-u", "-g", "-h", "-p", "-C", "-U"}, "nice": {"-n"},
              "timeout": {"-s", "--signal", "-k", "--kill-after"}}
LEAD = {"!", "if", "then", "do", "else", "elif", "while", "until", "{", "}"}
SHELLS = {"bash", "sh", "zsh", "dash"}
GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
GH_VALUE = {"-R", "--repo", "--hostname"}
SEP = {";", ";;", "&&", "||", "|", "|&", "&", "\n"}


def _base(t):
    b = t.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return b[:-4] if b.endswith(".exe") else b


def _strip_heredocs(text):
    """heredoc의 본문 줄(<<EOF … EOF)을 뺀다 — 그 안의 글은 명령이 아니다"""
    out, delim = [], None
    for line in text.split("\n"):
        if delim is not None:
            if line.strip() == delim:
                delim = None
            continue
        out.append(line)
        m = re.search(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1", line)
        if m:
            delim = m.group(2)
    return "\n".join(out)


def _segments(cmd):
    text = _strip_heredocs(str(cmd or ""))
    try:
        lex = shlex.shlex(text, posix=True, punctuation_chars=";<>|&\n")
        lex.whitespace = " \t\r"
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:   # 따옴표가 안 닫힘 — 전처럼 글자로 나눈다(막는 쪽)
        return [seg.split() for seg in re.split(r"&&|\|\||;|\||&|\n", text)]
    segs, cur, skip = [], [], False
    for t in toks:
        if skip:
            skip = False
            continue
        if t in SEP:
            segs.append(cur)
            cur = []
        elif t and set(t) <= set("<>&|") and ("<" in t or ">" in t):   # 리다이렉션 — 앞의 fd 숫자와 대상 낱말을 뺀다
            if cur and cur[-1].isdigit():
                cur.pop()
            skip = True
        else:
            cur.append(t)
    segs.append(cur)
    return segs


def _dir(p):
    """-C 폴더 — $PWD · ~를 풀고, 풀 수 없거나 없는 폴더면 None(훅이 도는 폴더를 본다 — 막는 쪽)"""
    if not p or "$(" in p or "`" in p:
        return None
    q = os.path.expanduser(os.path.expandvars(p))
    return q if os.path.isdir(q) else None


def calls(cmd, depth=0):
    out = []
    for toks in _segments(cmd):
        toks = [t if "$(" in t else (t.rstrip(")") or t) for t in toks]   # (git reset --hard) — 닫는 괄호가 끝 낱말에 붙는다
        while toks:
            toks[0] = toks[0].lstrip("(") or toks[0]
            if toks[0] in LEAD or toks[0] == "(":
                toks.pop(0)
                continue
            if re.match(r"^\w+=", toks[0]):
                toks.pop(0)
                continue
            w = _base(toks[0])
            if w in WRAP:
                toks.pop(0)
                while toks and toks[0].startswith("-"):
                    opt = toks.pop(0)
                    if opt in WRAP_VALUE.get(w, ()) and toks:
                        toks.pop(0)
                if w == "timeout" and toks and re.match(r"^\d", toks[0]):
                    toks.pop(0)   # 시간
                continue
            break
        if not toks:
            continue
        base = _base(toks[0])
        if base in SHELLS:
            for i, t in enumerate(toks[1:], 1):
                if re.match(r"^-[a-z]*c[a-z]*$", t) and i + 1 < len(toks):
                    if depth < 3:
                        out += calls(toks[i + 1], depth + 1)
                    break
            continue
        if base == "git":
            i, cwd = 1, None
            while i < len(toks) and toks[i].startswith("-"):
                if toks[i] in GIT_VALUE:
                    if toks[i] == "-C" and i + 1 < len(toks):
                        cwd = _dir(toks[i + 1])
                    i += 2
                else:
                    i += 1
            sub = toks[i] if i < len(toks) else ""
            out.append({"tool": "git", "sub": sub, "args": toks[i + 1:], "cwd": cwd})
        elif base == "gh":
            words, i = [], 1
            while i < len(toks):
                t = toks[i]
                if t in GH_VALUE:
                    i += 2
                    continue
                if not t.startswith("-"):
                    words.append(t)
                i += 1
            out.append({"tool": "gh", "sub": " ".join(words[:2]), "args": toks[1:], "cwd": None})
    return out


def push_force(args):
    """git push의 인자에 강제 푸시가 있나 — --force · --force-with-lease · --force-if-includes · -f · -uf 같은 묶은 짧은 옵션 · +refspec"""
    for a in args:
        if a in ("--force", "-f") or a.startswith(("--force-with-lease", "--force-if-includes")):
            return True
        if re.match(r"^-[A-Za-z]*f[A-Za-z]*$", a) and not a.startswith("--"):
            return True
        if a.startswith("+") and len(a) > 1:
            return True
    return False


def has_short(args, letter, long_name):
    """짧은 옵션 묶음(-fd)이나 긴 이름(--force)에 그 옵션이 있나"""
    return any(a == long_name or (re.match(r"^-[A-Za-z]+$", a) and letter in a[1:]) for a in args)


def danger(cmd):
    """강제 푸시 · reset --hard · clean -f면 까닭, 아니면 "" (block-dangerous-git.sh)"""
    for c in calls(cmd):
        if c["tool"] != "git":
            continue
        if c["sub"] == "push" and push_force(c["args"]):
            return "git push --force(강제 푸시)"
        if c["sub"] == "reset" and "--hard" in c["args"]:
            return "git reset --hard"
        if c["sub"] == "clean" and has_short(c["args"], "f", "--force"):
            return "git clean -f"
    return ""


def commit_dir(cmd):
    """커밋 명령이 있으면 그 폴더(-C 없으면 "."), 없으면 "" (check-secrets.sh · require-tests-before-commit.sh)"""
    for c in calls(cmd):
        if c["tool"] == "git" and c["sub"] == "commit":
            return c["cwd"] or "."
    return ""


GH_ASK = {"pr create": "PR 열기", "pr merge": "PR 병합", "pr close": "PR 닫기", "pr ready": "PR 검토 요청",
          "repo delete": "저장소 삭제", "release create": "릴리스 만들기"}


def needs_ok(cmd):
    """사람의 확인이 필요한 명령(커밋 · 푸시 · 병합 · 리베이스 · 브랜치 삭제 · PR)이면 무엇인지, 아니면 "" (confirm-git-actions.sh)"""
    found = []
    for c in calls(cmd):
        sub, args = c["sub"], c["args"]
        if c["tool"] == "gh":
            if sub in GH_ASK:
                found.append(GH_ASK[sub])
            continue
        if sub == "commit":
            found.append("커밋")
        elif sub == "push":
            found.append("푸시(GitHub에 올리기)")
        elif sub == "merge" and not any(a in ("--abort", "--quit") for a in args):
            found.append("병합")
        elif sub == "rebase" and not any(a in ("--abort", "--quit") for a in args):
            found.append("리베이스")
        elif sub == "pull":
            found.append("pull(받아서 합치기)")
        elif sub == "branch" and (has_short(args, "d", "--delete") or has_short(args, "D", "--delete")):
            found.append("브랜치 삭제")
        elif sub == "tag" and args and not any(a in ("-l", "--list") for a in args):
            found.append("태그 만들기·지우기")
    return ", ".join(dict.fromkeys(found))


if __name__ == "__main__":
    import sys
    MODES = {"danger": danger, "commit-dir": commit_dir, "ask": needs_ok}
    out = MODES[sys.argv[1]](sys.argv[2] if len(sys.argv) > 2 else "")
    if out:
        print(out)
