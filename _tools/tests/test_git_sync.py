import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from . import fixture


def git(cwd, *args):
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    )


def init_clone(bare_repo, dst):
    git(bare_repo.parent, "clone", str(bare_repo), str(dst))
    git(dst, "config", "user.name", "Tester")
    git(dst, "config", "user.email", "tester@example.com")
    git(dst, "checkout", "-B", "main")


class GitSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wiki-git-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bare = self.tmp / "remote.git"
        self.bare.mkdir()
        git(self.bare, "init", "--bare", "-b", "main")

        self.mac_a = self.tmp / "mac_a"
        init_clone(self.bare, self.mac_a)
        fixture.copy_scripts(self.mac_a)
        b = fixture.Builder(self.mac_a, fixture.TODAY)
        fixture.build_wiki(b)
        fixture.put(self.mac_a, ".gitignore", "_tools/.state/\n_tools/.backups/\n")
        git(self.mac_a, "add", ".")
        git(self.mac_a, "commit", "-m", "init")
        git(self.mac_a, "push", "-u", "origin", "main")

        self.mac_b = self.tmp / "mac_b"
        init_clone(self.bare, self.mac_b)

    def test_01_push_from_a_and_pull_from_b(self):
        fixture.put(self.mac_a, "_wiki/note-sync.md", "# Sync Note\n\nhello\n")
        r_push = fixture.run(self.mac_a, "_tools/git_sync.py", ["push"])
        self.assertEqual(r_push.returncode, 0, r_push.stdout + r_push.stderr)
        self.assertIn("push 완료", r_push.stdout)

        r_pull = fixture.run(self.mac_b, "_tools/git_sync.py", ["pull"])
        self.assertEqual(r_pull.returncode, 0, r_pull.stdout + r_pull.stderr)
        self.assertTrue((self.mac_b / "_wiki/note-sync.md").is_file())

    def test_02_conflict_aborts_rebase_cleanly_without_overwriting(self):
        fixture.put(self.mac_a, "_wiki/shared.md", "line A\n")
        fixture.run(self.mac_a, "_tools/git_sync.py", ["push"])
        fixture.run(self.mac_b, "_tools/git_sync.py", ["pull"])

        fixture.put(self.mac_a, "_wiki/shared.md", "line from A\n")
        fixture.run(self.mac_a, "_tools/git_sync.py", ["push"])

        # mac_b에서도 오프라인 상태에서 커밋된 변경이 있는 다중 기기 충돌 시나리오
        fixture.put(self.mac_b, "_wiki/shared.md", "line from B\n")
        git(self.mac_b, "add", "_wiki/shared.md")
        git(self.mac_b, "commit", "-m", "local B")
        r_pull_b = fixture.run(self.mac_b, "_tools/git_sync.py", ["pull"])
        self.assertEqual(r_pull_b.returncode, 1)
        self.assertIn("충돌 감지", r_pull_b.stdout)
        self.assertFalse((self.mac_b / ".git/rebase-merge").exists())
        self.assertEqual((self.mac_b / "_wiki/shared.md").read_text(encoding="utf-8"), "line from B\n")

    def test_03_guard_blocks_api_key_secret_reliability_and_blocked_domain(self):
        fake_key = "sk-" + "AbCdEfGhIjKlMnOpQrStUvWxYz1234"
        fixture.put(self.mac_a, "_sources-llm/leak.md", f"token={fake_key}\n")
        r1 = fixture.run(self.mac_a, "_tools/git_sync.py", ["push"])
        self.assertEqual(r1.returncode, 1)
        self.assertIn("SECRET_PATTERN", r1.stdout)
        self.assertNotIn(fake_key, r1.stdout)
        (self.mac_a / "_sources-llm/leak.md").unlink()

        fixture.put(self.mac_a, "_wiki/topic-sec.md", "---\nreliability: secret\n---\n# Sec\n")
        r2 = fixture.run(self.mac_a, "_tools/git_sync.py", ["push"])
        self.assertEqual(r2.returncode, 1)
        self.assertIn("SECRET_RELIABILITY", r2.stdout)
        (self.mac_a / "_wiki/topic-sec.md").unlink()

        # 템플릿 기본 blocked_domains가 비어 있으므로 테스트용 도메인을 config에 주입
        import json
        cfg_path = self.mac_a / "_tools/wiki_config.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg["blocked_domains"] = ["internal.example.corp"]
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")

        fixture.put(self.mac_a, "_sources-llm/corp.md", "https://docs.internal.example.corp/doc\n")
        r3 = fixture.run(self.mac_a, "_tools/git_sync.py", ["push"])
        self.assertEqual(r3.returncode, 1)
        self.assertIn("BLOCKED_DOMAIN", r3.stdout)


if __name__ == "__main__":
    unittest.main()
