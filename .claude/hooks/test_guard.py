"""guard.py 시험. 훅을 고친 뒤 저장소 맨 위에서 돌린다:

    python .claude/hooks/test_guard.py        (Windows: py -3.11 .claude/hooks/test_guard.py)

파이썬 표준 라이브러리(unittest)만 쓴다. core의 pytest와는 따로 돈다.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard  # noqa: E402


def danger(cmd: str) -> str:
    return next((w for c in guard.git_calls(cmd) if (w := guard.why_dangerous(c))), "")


def targets(cmd: str) -> list[str]:
    return [b for c in guard.git_calls(cmd) for b in guard.push_branches(c)]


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
        ]:
            with self.subTest(cmd=cmd):
                self.assertEqual(danger(cmd), "", cmd)


class CommitFolderTest(unittest.TestCase):
    def test_commit(self):
        self.assertEqual(guard.commit_folder('git add a.py && git commit -m "x"'), ".")
        self.assertEqual(guard.commit_folder("git -c user.name=x commit -m y"), ".")
        self.assertEqual(guard.commit_folder("git status"), "")
        self.assertEqual(guard.commit_folder('echo "git commit"'), "")


class PushTargetTest(unittest.TestCase):
    def test_targets(self):
        self.assertEqual(targets("git push"), ["HEAD"])
        self.assertEqual(targets("git push -u origin HEAD"), ["HEAD"])
        self.assertEqual(targets("git push origin feat/a"), ["feat/a"])
        self.assertEqual(targets("git push origin HEAD:feat/b"), ["feat/b"])
        self.assertEqual(targets("git push origin refs/heads/fix/c"), ["fix/c"])
        self.assertEqual(targets("git push -o ci.skip origin feat/d"), ["feat/d"])
        self.assertEqual(targets("git push origin --delete feat/a"), [])
        self.assertEqual(targets("git push origin :feat/a"), [])
        self.assertEqual(targets("git status"), [])


class SecretTest(unittest.TestCase):
    # 진짜 키처럼 보이는 글을 이 파일에 그대로 쓰면 커밋 검사에 걸리므로 이어 붙여 만든다
    FAKE_ANTHROPIC = "sk-" + "ant-" + "a1B2" * 8
    FAKE_GITHUB = "gh" + "p_" + "x" * 36

    def test_finds_keys(self):
        self.assertTrue(guard.secrets_in_line(f"ANTHROPIC_API_KEY={self.FAKE_ANTHROPIC}"))
        self.assertTrue(guard.secrets_in_line(f'token = "{self.FAKE_GITHUB}"'))
        self.assertTrue(guard.secrets_in_line('db_password = "' + "hunter2hunter2" + '"'))

    def test_hides_value(self):
        shown = guard.secrets_in_line(f"key={self.FAKE_ANTHROPIC}")[0][1]
        self.assertNotIn(self.FAKE_ANTHROPIC, shown)

    def test_anthropic_key_is_not_also_reported_as_openai(self):
        kinds = [kind for kind, _ in guard.secrets_in_line(self.FAKE_ANTHROPIC)]
        self.assertEqual(kinds, ["Anthropic API 키"])

    def test_ignores_examples(self):
        for line in [
            'api_key = "your-api-key-here"',
            'password = "<비밀번호>"',
            'API_KEY_NAME = "ANTHROPIC_API_KEY"',
            'secret = "${CLIENT_SECRET}"',
            'SECRET_KEY = "dev-key-do-not-use"',
            'SECRET_KEY="development-key"',
            f"ANTHROPIC_API_KEY={self.FAKE_ANTHROPIC}  # secret-check: allow",
            "key = os.environ['ANTHROPIC_API_KEY']",
        ]:
            with self.subTest(line=line):
                self.assertEqual(guard.secrets_in_line(line), [], line)

    def test_forbidden_files(self):
        for path in [".env", "core/.env", ".env.local", "server.pem", "keys/id_rsa", "credentials.json"]:
            self.assertTrue(guard._FORBIDDEN_FILE.search(path), path)
        for path in [".env.example", ".env.template", "ENV.template.md", "core/app/config.py"]:
            self.assertFalse(guard._FORBIDDEN_FILE.search(path), path)


if __name__ == "__main__":
    unittest.main(verbosity=1)
