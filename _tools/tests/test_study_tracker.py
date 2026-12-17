import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import fixture

TRACKER = "_tools/study_tracker.py"
TODAY = fixture.TODAY


class StudyTrackerTests(fixture.VaultCase):
    def setUp(self):
        super().setUp()
        dst = self.vault / TRACKER
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(fixture.LIVE / TRACKER, dst)

    def tracker(self, *args, env_over=None):
        cmd = [sys.executable, "-I", "-B", str(self.vault / TRACKER)] + list(args)
        env = fixture.child_env()
        if env_over:
            env.update(env_over)
        return subprocess.run(cmd, cwd=str(self.vault), capture_output=True, encoding="utf-8", env=env, timeout=120)

    def tracker_ok(self, *args, env_over=None):
        return fixture.checked_stdout(self.tracker(*args, env_over=env_over))

    def read_topic(self, name):
        return (self.vault / "_wiki" / "{}.md".format(name)).read_text(encoding="utf-8")

    def add_topics(self, extra_names):
        all_names = [s["name"] for s in fixture.base_topics()] + extra_names
        fixture.put(self.vault, "_wiki/_index.md", fixture.index_page(TODAY, all_names))
        fixture.put(self.vault, "_wiki/moc-test.md", fixture.moc_page(TODAY, all_names))
        for name in extra_names:
            fixture.write_topic(self.vault, TODAY, fixture.topic_spec(name))

    def test_01_hit_records_count_and_suggests_enqueue_from_second_hit(self):
        res1 = json.loads(self.tracker_ok("hit", "topic-a", "--today", TODAY.isoformat()))
        self.assertEqual(res1, {
            "topic": "topic-a",
            "query_count": 1,
            "last": TODAY.isoformat(),
            "study_stage": None,
            "suggest_enqueue": False,
        })
        res2 = json.loads(self.tracker_ok("hit", "topic-a", "--today", "2026-10-26"))
        self.assertEqual(res2, {
            "topic": "topic-a",
            "query_count": 2,
            "last": "2026-10-26",
            "study_stage": None,
            "suggest_enqueue": True,
        })
        state_file = self.vault / "_tools" / ".study_state.json"
        self.assertTrue(state_file.exists())
        self.assertEqual(json.loads(state_file.read_text(encoding="utf-8"))["hits"]["topic-a"]["query_count"], 2)

        self.tracker_ok("enqueue", "topic-a", "--today", "2026-10-26")
        res3 = json.loads(self.tracker_ok("hit", "topic-a", "--today", "2026-10-27"))
        self.assertEqual(res3["study_stage"], "1")
        self.assertFalse(res3["suggest_enqueue"])

    def test_02_hit_supports_nfd_topic_name_and_custom_state_overrides(self):
        nfd_topic = fixture.nfc("topic-café")
        fixture.write_topic(self.vault, TODAY, fixture.topic_spec(fixture.nfd("topic-café")))
        custom_state = self.vault / "_tools" / "custom_state.json"
        out = self.tracker_ok(
            "hit", fixture.nfd("topic-café"), "--today", TODAY.isoformat(),
            "--root", str(self.vault), "--state", str(custom_state),
        )
        res = json.loads(out)
        self.assertEqual(res["topic"], nfd_topic)
        self.assertTrue(custom_state.exists())

        env_state = self.vault / "_tools" / "env_state.json"
        out_env = self.tracker_ok("hit", nfd_topic, "--today", TODAY.isoformat(),
                                  env_over={"WIKI_STUDY_STATE": str(env_state)})
        self.assertEqual(json.loads(out_env)["query_count"], 1)
        self.assertTrue(env_state.exists())

    def test_03_enqueue_preserves_frontmatter_comments_order_and_body(self):
        original = "\n".join([
            "---",
            "# top comment",
            'created: "2026-09-01"',
            'updated: "2026-10-25"',
            "type: topic",
            "confidence: high",
            "tags:",
            "  - domain/test",
            "# middle comment",
            "sources:",
            '  - "[[café-note]]"',
            "---",
            "",
            "# topic-a",
            "",
            "Keep body intact",
            "",
        ])
        fixture.put(self.vault, "_wiki/topic-a.md", original)
        out = self.tracker_ok("enqueue", "topic-a", "--today", "2026-10-25")
        self.assertIn("Enqueued", out)

        updated = self.read_topic("topic-a")
        self.assertIn("# top comment\ncreated:", updated)
        self.assertIn("# middle comment\nsources:", updated)
        self.assertIn('study_stage: 1\nnext_review: "2026-10-26"\n---', updated)
        self.assertTrue(updated.endswith("---\n\n# topic-a\n\nKeep body intact\n"))

        already = self.tracker_ok("enqueue", "topic-a", "--today", "2026-10-30")
        self.assertIn("Already in active study", already)
        self.assertEqual(self.read_topic("topic-a"), updated)

    def test_04_enqueue_warns_at_five_and_blocks_at_seven(self):
        self.add_topics(["topic-g", "topic-h"])
        for name in ["topic-a", "topic-b", "topic-c", "topic-d", "topic-e"]:
            self.tracker_ok("enqueue", name, "--today", TODAY.isoformat())

        warn_out = self.tracker_ok("enqueue", "topic-f", "--today", TODAY.isoformat())
        self.assertIn("[WARN]", warn_out)
        self.assertIn("Enqueued", warn_out)

        self.tracker_ok("enqueue", "topic-g", "--today", TODAY.isoformat())
        before_h = self.read_topic("topic-h")
        blocked = self.tracker("enqueue", "topic-h", "--today", TODAY.isoformat())
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("[BLOCKED]", blocked.stdout)
        for name in ["topic-a", "topic-b", "topic-c", "topic-d", "topic-e", "topic-f", "topic-g"]:
            self.assertIn(name, blocked.stdout)
        self.assertEqual(self.read_topic("topic-h"), before_h)

    def test_05_pass_progresses_through_all_stages(self):
        self.tracker_ok("enqueue", "topic-a", "--today", "2026-10-01")
        self.assertIn("study_stage: 1", self.read_topic("topic-a"))
        self.assertIn('next_review: "2026-10-02"', self.read_topic("topic-a"))

        self.tracker_ok("pass", "topic-a", "--today", "2026-10-02")
        self.assertIn("study_stage: 2", self.read_topic("topic-a"))
        self.assertIn('next_review: "2026-10-09"', self.read_topic("topic-a"))

        self.tracker_ok("pass", "topic-a", "--today", "2026-10-09")
        self.assertIn("study_stage: 3", self.read_topic("topic-a"))
        self.assertIn('next_review: "2026-10-30"', self.read_topic("topic-a"))

        self.tracker_ok("pass", "topic-a", "--today", "2026-10-30")
        self.assertIn('study_stage: "mastered"', self.read_topic("topic-a"))
        self.assertIn('next_review: "2027-01-28"', self.read_topic("topic-a"))

        self.tracker_ok("pass", "topic-a", "--today", "2027-01-28")
        self.assertIn('study_stage: "mastered"', self.read_topic("topic-a"))
        self.assertIn('next_review: "2027-07-27"', self.read_topic("topic-a"))

    def test_06_fail_resets_learning_and_respects_wip_for_mastered(self):
        self.add_topics(["topic-g", "topic-h"])
        self.rewrite_topic("topic-a", extra={"study_stage": 3, "next_review": '"2026-10-25"'})
        self.tracker_ok("fail", "topic-a", "--today", "2026-10-25")
        self.assertIn("study_stage: 1", self.read_topic("topic-a"))
        self.assertIn('next_review: "2026-10-26"', self.read_topic("topic-a"))

        self.rewrite_topic("topic-b", extra={"study_stage": '"mastered"', "next_review": '"2026-10-25"'})
        self.tracker_ok("fail", "topic-b", "--today", "2026-10-25")
        self.assertIn("study_stage: 1", self.read_topic("topic-b"))
        self.assertIn('next_review: "2026-10-26"', self.read_topic("topic-b"))

        for name in ["topic-c", "topic-d", "topic-e", "topic-f"]:
            self.rewrite_topic(name, extra={"study_stage": 2, "next_review": '"2026-10-30"'})
        fixture.write_topic(self.vault, TODAY, fixture.topic_spec("topic-g", extra={"study_stage": 2, "next_review": '"2026-10-30"'}))
        fixture.write_topic(self.vault, TODAY, fixture.topic_spec("topic-h", extra={"study_stage": '"mastered"', "next_review": '"2026-10-25"'}))
        warn_out = self.tracker_ok("fail", "topic-h", "--today", "2026-10-25")
        self.assertIn("[WARN]", warn_out)
        self.assertIn('study_stage: "mastered"', self.read_topic("topic-h"))
        self.assertIn('next_review: "2026-11-01"', self.read_topic("topic-h"))

    def test_07_drop_and_archive_clean_study_fields(self):
        self.rewrite_topic("topic-a", extra={"study_stage": 2, "next_review": '"2026-10-28"'})
        self.tracker_ok("drop", "topic-a")
        text_drop = self.read_topic("topic-a")
        self.assertNotIn("study_stage:", text_drop)
        self.assertNotIn("next_review:", text_drop)

        self.rewrite_topic("topic-b", extra={"study_stage": 3, "next_review": '"2026-10-28"'})
        self.tracker_ok("archive", "topic-b")
        text_arch = self.read_topic("topic-b")
        self.assertIn('study_stage: "archived"', text_arch)
        self.assertNotIn("next_review:", text_arch)

    def test_08_due_and_status_prioritize_learning_and_oldest_date(self):
        self.assertEqual(json.loads(self.tracker_ok("due", "--json", "--today", TODAY.isoformat())), None)

        self.rewrite_topic("topic-a", extra={"study_stage": '"mastered"', "next_review": '"2026-10-15"'})
        self.rewrite_topic("topic-b", extra={"study_stage": 2, "next_review": '"2026-10-24"'})
        self.rewrite_topic("topic-c", extra={"study_stage": 1, "next_review": '"2026-10-22"'})
        self.rewrite_topic("topic-d", extra={"study_stage": 3, "next_review": '"2026-10-29"'})
        self.rewrite_topic("topic-e", extra={"study_stage": '"archived"'})

        due = json.loads(self.tracker_ok("due", "--json", "--today", TODAY.isoformat()))
        self.assertEqual(due, {
            "topic": "topic-c",
            "stage": "1",
            "next_review": "2026-10-22",
            "overdue_days": 3,
        })

        st = json.loads(self.tracker_ok("status", "--json", "--today", TODAY.isoformat()))
        self.assertEqual(st["wip_count"], 3)
        self.assertEqual(st["mastered_count"], 1)
        self.assertEqual(st["archived_count"], 1)
        self.assertEqual([d["topic"] for d in st["due"]], ["topic-c", "topic-b", "topic-a"])

        st_text = self.tracker_ok("status", "--today", TODAY.isoformat())
        self.assertIn("WIP (Stage 1-3): 3", st_text)
        self.assertIn("Due: 3", st_text)

    def test_09_superseded_stub_rejected_and_updated_synced(self):
        self.rewrite_topic("topic-a", extra={"superseded-by": '"[[topic-b]]"'})
        res = self.tracker("enqueue", "topic-a", "--today", "2026-11-01")
        self.assertEqual(res.returncode, 1)
        self.assertIn("Superseded stub", res.stderr)

        self.tracker_ok("enqueue", "topic-b", "--today", "2026-11-05")
        self.assertIn('updated: "2026-11-05"', self.read_topic("topic-b"))

    def test_10_stage3_pass_warns_only_when_my_judgment_missing(self):
        self.rewrite_topic("topic-a", extra={"study_stage": 3, "next_review": '"2026-10-25"'}, judgment=None)
        warn_out = self.tracker_ok("pass", "topic-a", "--today", "2026-10-25")
        self.assertIn("[WARN]", warn_out)
        self.assertIn("## My Judgment", warn_out)

        self.rewrite_topic("topic-b", extra={"study_stage": 3, "next_review": '"2026-10-25"'},
                           judgment=["- 2026-10-25: Verified in practice."])
        clean_out = self.tracker_ok("pass", "topic-b", "--today", "2026-10-25")
        self.assertNotIn("[WARN]", clean_out)
        self.assertIn("Passed:", clean_out)

    def test_stage3_pass_recognizes_legacy_judgment_without_rewriting_it(self):
        path = self.rewrite_topic("topic-a", extra={"study_stage": 3}, judgment=["- 실제로 적용했다."])
        text = path.read_text(encoding="utf-8").replace("## My Judgment", "## 내 판단")
        path.write_text(text, encoding="utf-8")
        out = self.tracker_ok("pass", "topic-a", "--today", TODAY.isoformat())
        self.assertNotIn("[WARN]", out)
        self.assertEqual(self.read_topic("topic-a").split("\n---\n", 1)[1], text.split("\n---\n", 1)[1])
