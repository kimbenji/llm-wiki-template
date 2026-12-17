import json
import re
import time
import sys

from . import fixture

WRITES = ("_wiki/topic-a.md", "raw/x.md", "_sources-llm/qa.md")
NEW_HUMAN_FILE = "raw/new.md"
LLM_CONTENT = "---\nwritten-by: llm\n---\n# New Note\n"
BACKUP_DIR = "_tools/.backups/s14/_wiki"
AG_WRITE_TOOLS = ("write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content")
AG_OTHER_TOOLS = ("read_file", "view_file", "run_command", "search_web", "invoke_subagent")


class HookTests(fixture.VaultCase):
    def post_write(self, sid, rel):
        payload = fixture.tool_payload(self.vault, sid, "Write", rel, content="x")
        return fixture.hook(self.vault, "post-write", payload)

    def stop(self, sid):
        return fixture.hook(self.vault, "stop", {"session_id": sid})

    def pre_write(self, tool, rel, **fields):
        return fixture.hook(self.vault, "pre-write", fixture.tool_payload(self.vault, "s14", tool, rel, **fields))

    def shift_log_mtime(self, seconds):
        fixture.set_mtime(self.vault / "_wiki/_session-log.md", time.time() + seconds)

    def check_backup_once(self):
        target = self.vault / "_wiki/topic-a.md"
        original = target.read_text(encoding="utf-8")
        self.assertEqual(self.pre_write("Edit", "_wiki/topic-a.md", old_string="a", new_string="b"), "")
        target.write_text(original + "\nAfter edit\n", encoding="utf-8")
        self.assertEqual(self.pre_write("Edit", "_wiki/topic-a.md", old_string="a", new_string="b"), "")
        backups = sorted((self.vault / BACKUP_DIR).glob("topic-a.md.*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), original)

    def test_13_stop_lists_pending_log_without_raw_write(self):
        self.shift_log_mtime(-3600)
        for rel in WRITES:
            self.post_write("s13", rel)
        message = fixture.nfc(json.loads(self.stop("s13"))["systemMessage"])
        self.assertIn("[PENDING] _session-log", message)
        self.assertNotIn("[raw]", message)
        with self.subTest("log updated after the wiki write"):
            self.post_write("s13b", WRITES[0])
            self.shift_log_mtime(600)
            self.assertEqual(self.stop("s13b"), "")

    def ag_pre_write(self, tool, rel, content="", path_key="Path", content_key="Content"):
        args = {path_key: str(self.vault / rel)}
        if content:
            args[content_key] = content
        payload = {"conversationId": "ag17", "toolCall": {"name": tool, "args": args}, "stepIdx": 1}
        return json.loads(fixture.hook(self.vault, "pre-write", payload))

    def test_17_antigravity_pre_write_uses_decision_format(self):
        denied = self.ag_pre_write("write_file", NEW_HUMAN_FILE, "# New note\n")
        self.assertEqual(denied["decision"], "deny")
        self.assertIn("written-by: llm", denied["reason"])
        self.assertEqual(self.ag_pre_write("write_file", NEW_HUMAN_FILE, LLM_CONTENT), {"decision": "allow"})
        self.assertEqual(self.ag_pre_write("write_file", "_sources-llm/new.md", "# t\n"), {"decision": "allow"})
        self.assertEqual(self.ag_pre_write("edit_file", "_wiki/topic-a.md"), {"decision": "allow"})
        self.assertEqual(len(list((self.vault / "_tools/.backups/ag17/_wiki").glob("topic-a.md.*.bak"))), 1)
        legacy = self.ag_pre_write("write_to_file", NEW_HUMAN_FILE, "# New note\n", "TargetFile", "CodeContent")
        self.assertEqual(legacy["decision"], "deny")

    def test_18_antigravity_matcher_covers_observed_write_tools(self):
        tools_dir = str(fixture.LIVE / "_tools")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        import setup as setup_mod

        setup_mod.setup_hooks(self.vault, sys.executable, "test-vault")
        hooks_json = self.vault / ".agents" / "hooks.json"
        group = next(iter(json.loads(hooks_json.read_text(encoding="utf-8")).values()))
        for event in ("PreToolUse", "PostToolUse"):
            matcher = group[event][0]["matcher"]
            for name in AG_WRITE_TOOLS:
                self.assertIsNotNone(re.fullmatch(matcher, name), (event, name))
            for name in AG_OTHER_TOOLS:
                self.assertIsNone(re.search(matcher, name), (event, name))

    def test_14_pre_write_denies_unlabelled_new_human_file_and_backs_up_once(self):
        denied = json.loads(self.pre_write("Write", NEW_HUMAN_FILE, content="# New note\n"))["hookSpecificOutput"]
        self.assertEqual(denied["permissionDecision"], "deny")
        self.assertIn("written-by: llm", denied["permissionDecisionReason"])
        quicks_denied = json.loads(self.pre_write("Write", "raw/clippings/q.md", content="# Memo\n"))["hookSpecificOutput"]
        self.assertEqual(quicks_denied["permissionDecision"], "deny")
        self.assertEqual(self.pre_write("Write", NEW_HUMAN_FILE, content=LLM_CONTENT), "")
        self.check_backup_once()

    def test_19_post_write_stays_silent_on_clean_english_topic(self):
        import datetime

        today_str = datetime.date.today().isoformat()
        self.rewrite_topic(
            "topic-a",
            extra={
                "updated": '"{}"'.format(today_str),
                "reliability": "A",
                "verified": '"{}"'.format(today_str),
                "unverified": 0,
            },
        )
        out = self.post_write("s19", "_wiki/topic-a.md")
        self.assertEqual(out, "")

    def test_15_copyfile_mtime_no_backup_workspace_and_pre_invocation_prune(self):
        target = self.vault / "_wiki/topic-a.md"
        old_ts = time.time() - 10 * 86400
        fixture.set_mtime(target, old_ts)
        self.pre_write("Edit", "_wiki/topic-a.md", old_string="a", new_string="b")
        backups = sorted((self.vault / BACKUP_DIR).glob("topic-a.md.*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertGreater(backups[0].stat().st_mtime, old_ts + 86400)

        self.pre_write("Edit", "_workspace/ws.md", old_string="a", new_string="b")
        self.assertFalse((self.vault / "_tools/.backups/s14/_workspace").exists())

        stale_bak = fixture.put(self.vault, "_tools/.backups/ag-old/_wiki/x.md.000000.bak", "old", when=old_ts)
        orphan_lock = fixture.put(self.vault, "_tools/.state/orphan.lock", "", when=old_ts)
        fixture.hook(self.vault, "pre-invocation", {"conversationId": "ag-fresh", "invocationNum": 0})
        self.assertFalse(stale_bak.exists())
        self.assertFalse(orphan_lock.exists())
