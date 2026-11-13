"""guard.py 시험. 훅을 고친 뒤 저장소 맨 위에서 돌린다:

    python .claude/hooks/test_guard.py        (Windows: py -3.11 .claude/hooks/test_guard.py)

파이썬 표준 라이브러리(unittest)만 쓴다. core의 pytest와는 따로 돈다.
"""

import os
import string
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True   # 훅 폴더에 __pycache__ 를 남기지 않는다
sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard  # noqa: E402


def danger(cmd: str) -> str:
    return next((w for c in guard.git_calls(cmd) if (w := guard.why_dangerous(c))), "")


class DangerTest(unittest.TestCase):
    def test_blocks(self):
        for cmd in [
            "git push --force",
            "git push -f origin main",
            "git push -uf origin feat/x",
            "git push origin +main",
            "git push --force-with-lease",
            "git reset --hard HEAD~1",
            "git clean -fd",
            "git clean -xdf",
            "cd core && git reset --hard",
            "env GIT_TRACE=1 git push -f",
            "timeout 30 git push --force",
            'bash -c "git reset --hard"',
            "bash -lc 'cd x; git clean -f'",
            "(git reset --hard)",
            "echo $(git reset --hard)",
            "git -C core -c user.name=x push --force",
            "/usr/bin/git push -f",
            'cmd /c "git push --force"',
            'powershell -Command "git reset --hard"',
            "git push \\\n  --force",
            "echo a#b; git push --force",
            "wc -c <<< hello\ngit reset --hard",              # <<< 는 heredoc이 아니다: 뒤 줄을 버리지 않는다
            'git commit -m "a << b 처리"\ngit push --force',   # 따옴표 안의 << 도 heredoc이 아니다
        ]:
            with self.subTest(cmd=cmd):
                self.assertTrue(danger(cmd), cmd)

    def test_allows(self):
        for cmd in [
            "git push",
            "git push -u origin feat/x",
            "git reset HEAD file.py",
            "git reset --soft HEAD~1",
            "git clean -n",
            'git commit -m "git push --force 는 금지"',
            "git commit -F - <<'EOF'\nfix: git reset --hard 설명\nEOF",
            "echo git push --force",
            "git log --grep=force",
            "git checkout -- frontend/src/App.tsx",
            "git clean -nfd",                                   # -n 은 지울 것을 보여 주기만 한다
            "git clean --dry-run -f",
            "git commit -F - <<'END-MSG'\nfix: git reset --hard 는 금지\nEND-MSG",
            "git commit -F - <<\\EOF\nfix: git push --force 설명\nEOF",
        ]:
            with self.subTest(cmd=cmd):
                self.assertEqual(danger(cmd), "", cmd)


class CommitFolderTest(unittest.TestCase):
    def test_commit(self):
        self.assertEqual(guard.commit_folder('git add a.py && git commit -m "x"'), ".")
        self.assertEqual(guard.commit_folder("git -c user.name=x commit -m y"), ".")
        self.assertEqual(guard.commit_folder("git status"), "")
        self.assertEqual(guard.commit_folder('echo "git commit"'), "")


class CommitScopeTest(unittest.TestCase):
    def test_staged_only(self):
        for cmd in [
            'git commit -m "docs: 설명 보강"',
            "git commit -F - <<'EOF'\ndocs: 설명 보강\nEOF",
            'git status && git commit -sm "x"',
            'git commit --amend --no-edit',
            'git commit -m "x" && git push -u origin HEAD',
            'git -C . commit --author "a <a@b.c>" -m "x"',
        ]:
            with self.subTest(cmd=cmd):
                self.assertEqual(guard.commit_scope(cmd), "staged", cmd)

    def test_wide_when_unknown(self):
        for cmd in [
            'git add docs/a.md && git commit -m "x"',
            'git commit -am "x"',
            'git commit --all -m "x"',
            'git commit core/app/main.py -m "x"',
            'git commit -m "x" -- core/app/main.py',
            'git rm old.py && git commit -m "x"',
            'git restore --staged a.py; git commit -m "x"',
            'git commit -p',
        ]:
            with self.subTest(cmd=cmd):
                self.assertEqual(guard.commit_scope(cmd), "wide", cmd)


class SecretTest(unittest.TestCase):
    # 진짜 키처럼 보이는 글을 이 파일에 그대로 쓰면 커밋 검사에 걸리므로 이어 붙여 만든다
    # 알파벳을 순서대로 쓰면 규칙의 예외 목록(자리표시 글)에 걸리므로 일곱 칸씩 건너뛰며 섞는다.
    MIXED = string.ascii_letters + string.digits
    SHUFFLED = "".join((MIXED * 7)[::7]) * 2
    FAKE_ANTHROPIC = "sk-ant-" + "api03-" + SHUFFLED[:93] + "AA"
    FAKE_GITHUB = "gh" + "p_" + SHUFFLED[:36]
    RANDOM_VALUE = SHUFFLED[5:28]                  # 무작위처럼 보이는 23글자

    def test_finds_keys(self):
        self.assertEqual(guard.secrets_in_line(f"ANTHROPIC_API_KEY={self.FAKE_ANTHROPIC}"), ["anthropic-api-key"])
        self.assertEqual(guard.secrets_in_line(f'token = "{self.FAKE_GITHUB}"'), ["github-pat"])
        self.assertEqual(guard.secrets_in_line("-----BEGIN RSA " + "PRIVATE KEY-----"), ["private-key"])

    def test_finds_values_by_name(self):
        """이름이 password · token · key 같은 것에 무작위처럼 보이는 값을 넣은 줄. 따옴표가 없어도 찾는다."""
        for line in [
            'db_password = "' + self.RANDOM_VALUE + '"',
            "  password: " + self.RANDOM_VALUE,                      # application.yml
            "spring.datasource.password=" + self.RANDOM_VALUE,       # .properties
            "API_TOKEN=" + self.RANDOM_VALUE,
        ]:
            with self.subTest(line=line):
                self.assertEqual(guard.secrets_in_line(line), ["generic-api-key"], line)

    def test_result_has_no_value(self):
        found = guard.secrets_in_line(f"key={self.FAKE_ANTHROPIC}")
        self.assertTrue(found)
        self.assertNotIn(self.FAKE_ANTHROPIC[:12], " ".join(found))

    def test_ignores_examples(self):
        for line in [
            'api_key = "your-api-key-here"',
            'password = "<비밀번호>"',
            'API_KEY_NAME = "ANTHROPIC_API_KEY"',
            'secret = "${CLIENT_SECRET}"',
            "ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY",
            'SECRET_KEY = "dev-key-do-not-use"',
            f"ANTHROPIC_API_KEY={self.FAKE_ANTHROPIC}  # gitleaks:allow",
            "key = os.environ['ANTHROPIC_API_KEY']",
            "max_tokens = 1024",
            "import { useToken, tokenStore } from './auth'",
        ]:
            with self.subTest(line=line):
                self.assertEqual(guard.secrets_in_line(line), [], line)

    def test_placeholder_alphabet_is_not_reported(self):
        self.assertEqual(guard.secrets_in_line("gh" + "p_" + self.MIXED[:36]), [])

    def test_words_and_repeats_are_not_reported(self):
        """낱말이나 반복처럼 무작위 정도가 낮은 값은 걸리지 않는다(원본 규칙과 같다). 이 검사가 모든 비밀번호를 잡는 것은 아니다."""
        self.assertEqual(guard.secrets_in_line('password = "' + "hunter2" * 2 + '"'), [])

    def test_forbidden_files(self):
        for path in [".env", "core/.env", ".env.local", "server.pem", "keys/id_rsa", "credentials.json"]:
            self.assertTrue(guard.is_forbidden_file(path), path)
        for path in [".env.example", ".env.template", "ENV.template.md", "core/app/config.py", "monkey.py"]:
            self.assertFalse(guard.is_forbidden_file(path), path)


class FindSecretsTest(unittest.TestCase):
    """find_secrets 가 git 의 어느 내용을 보는지, 임시 저장소에서 확인한다."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._back = os.getcwd()
        os.chdir(self._tmp.name)
        subprocess.run(["git", "init", "-q"], check=True)

    def tearDown(self):
        os.chdir(self._back)
        self._tmp.cleanup()

    def _key_line(self) -> str:
        return 'service_token = "' + SecretTest.RANDOM_VALUE + '"\n'

    def test_staged_content_is_checked_even_if_worktree_was_cleaned(self):
        Path("conf.py").write_text(self._key_line(), encoding="utf-8")
        subprocess.run(["git", "add", "conf.py"], check=True)
        Path("conf.py").write_text("service_token = None\n", encoding="utf-8")   # 다시 add 하지 않았다
        for scope in ("staged", "wide"):
            with self.subTest(scope=scope):
                self.assertEqual(guard.find_secrets(scope), ["  conf.py:1  generic-api-key"])

    def test_untracked_file_counts_only_when_scope_is_wide(self):
        Path("README.md").write_text("문서\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], check=True)
        Path("notes.py").write_text(self._key_line(), encoding="utf-8")          # 담지 않은 새 파일
        self.assertEqual(guard.find_secrets("staged"), [])
        self.assertEqual(guard.find_secrets("wide"), ["  notes.py:1  generic-api-key"])

    def test_forbidden_file_is_reported(self):
        Path(".env").write_text("X=1\n", encoding="utf-8")
        subprocess.run(["git", "add", "-f", ".env"], check=True)
        self.assertEqual(guard.find_secrets("staged"), ["  .env  ← 올리면 안 되는 파일(비밀값 파일)"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
