import os

from . import fixture

EXPECTED_QUEUE = ["note-nfd-dir", "note-res"]
EXCLUDED_FROM_QUEUE = ["2026-10-24", "llm-note", "café-note", "old", "daily-note-template"]


def sev_pages(data, code):
    return [(f["sev"], f["page"]) for f in fixture.findings(data, code)]


class LintTests(fixture.VaultCase):
    def assert_stored_as_nfd(self, folder, name):
        stored = os.listdir(self.vault / folder)
        self.assertIn(fixture.nfd(name), stored)
        self.assertNotIn(fixture.nfc(name), stored)

    def test_01_workspace_link_is_warning_not_critical(self):
        data = self.lint_json()
        self.assertEqual(sev_pages(data, "workspace_link"), [("WARNING", "topic-c")])
        self.assertEqual(fixture.findings(data, "broken_link"), [])
        self.assertNotIn("CRITICAL", fixture.severities(data, "topic-c"))

    def test_02_nfd_filename_resolves_and_counts_as_referenced(self):
        self.assert_stored_as_nfd("raw", "café-note.md")
        data = self.lint_json()
        self.assertEqual(fixture.findings(data, "broken_link"), [])
        self.assertGreaterEqual(data["stats"]["coverage"]["raw"][0], 1)

    def test_03_nfd_folder_note_is_human_and_queued(self):
        self.assert_stored_as_nfd("raw", "résumé-dir")
        data = self.lint_json()
        entry = fixture.queue_entry(data, "note-nfd-dir")
        self.assertEqual((entry["rank"], entry["lines"]), (0, 1))
        self.assertEqual(fixture.nfc(entry["rel"]), "raw/résumé-dir/note-nfd-dir.md")
        self.assertGreaterEqual(data["stats"]["coverage"]["raw"][1], 2)

    def test_04_log_compaction_counts_only_the_old_entry(self):
        hits = fixture.findings(self.lint_json(), "log_compaction")
        self.assertEqual([h["sev"] for h in hits], ["WARNING"])
        self.assertIn("1 entry(s)", hits[0]["msg"])
        self.assertIn(fixture.back(fixture.TODAY, 31).isoformat(), hits[0]["msg"])

    def test_05_digest_gap_reports_only_the_uncovered_past_month(self):
        data = self.lint_json()
        self.assertEqual([h["msg"] for h in fixture.findings(data, "digest_gap")], ["Missing Digest for month(s): 2026-09"])
        self.assertEqual(data["stats"]["todo"]["digest_gaps"], ["2026-09"])

    def test_06_metrics_reports_m4_m5_llm_coverage_and_study(self):
        self.rewrite_topic("topic-a", extra={"reliability": "A", "verified": '"2026-10-20"', "unverified": 0})
        self.rewrite_topic("topic-b", extra={"reliability": "B", "verified": '"2026-10-20"', "unverified": 0})
        out = fixture.checked_stdout(fixture.run(self.vault, fixture.LINT, ["--metrics", "--today", fixture.TODAY.isoformat()]))
        self.assertIn("M4 Evidence Independence (30d)", out)
        self.assertIn("M5 Correction Signal (30d)", out)
        self.assertIn("`_sources-llm/` Wiki Coverage", out)
        self.assertIn("Active Study (`study_stage`)", out)

    def test_07_self_topic_exempts_workspace_link_and_origin_mine_requires_judgment(self):
        self.rewrite_topic("topic-c", extra={"reliability": "self"}, detail=["See note [[ws]]"])
        data = self.lint_json()
        self.assertEqual(fixture.findings(data, "workspace_link", "topic-c"), [])
        self.rewrite_topic("topic-e", origin="mine", judgment=None)
        data2 = self.lint_json()
        self.assertEqual(fixture.single(data2, "origin_mismatch", "topic-e")["sev"], "WARNING")

    def test_08_skip_dirs_ignores_archived_directories(self):
        fixture.put(self.vault, "_archived/old-note.md", "# Archived\n\nBody\n")
        fixture.put(self.vault, "_workspace/_archived/sub.md", "# Archived\n\nBody\n")
        data = self.lint_json()
        self.assertEqual(fixture.findings(data, "root_leak", "old-note"), [])
        self.rewrite_topic("topic-a", detail=["Ref [[old-note]]"])
        data2 = self.lint_json()
        self.assertEqual(fixture.single(data2, "broken_link", "topic-a")["sev"], "CRITICAL")

    def test_09_root_leak_skips_agents_and_no_inbox_stale(self):
        data = self.lint_json()
        self.assertEqual(sev_pages(data, "root_leak"), [("WARNING", "leak")])
        self.assertEqual(fixture.findings(data, "inbox_stale"), [])

    def test_10_queue_excludes_ineligible_notes(self):
        data = self.lint_json()
        names = [q["name"] for q in data["stats"]["queue"]]
        for excluded in EXCLUDED_FROM_QUEUE:
            self.assertNotIn(excluded, names)
        self.assertEqual(names, EXPECTED_QUEUE)

    def test_12_changed_reports_pending_and_one_way_as_info(self):
        self.rewrite_topic("topic-b", detail=["Link [[topic-a]]"])
        out = fixture.lint_changed(self.vault, ["_wiki/topic-b.md"])
        self.assertIn("[INFO] topic-b: [[topic-a]] missing backlink", out)
        self.assertNotIn("[WARNING] topic-b: [[topic-a]] missing backlink", out)
        self.assertNotIn("[PENDING]", out)
        self.rewrite_topic("topic-b", name="topic-new")
        pending = fixture.lint_changed(self.vault, ["_wiki/topic-new.md"])
        self.assertIn("[PENDING] topic-new: missing from _index.md", pending)
        self.assertIn("[PENDING] topic-new: missing from MOC", pending)

    def test_17_topic_without_reliability_is_warned(self):
        data = self.lint_json()
        self.assertEqual(fixture.single(data, "no_reliability", "topic-a")["sev"], "WARNING")
        self.rewrite_topic("topic-a", extra={"reliability": "A", "verified": '"2026-10-20"', "unverified": 0})
        self.assertEqual(fixture.findings(self.lint_json(), "no_reliability", "topic-a"), [])

    def test_18_reliability_needs_fresh_verified_date_as_info(self):
        self.rewrite_topic("topic-a", extra={"reliability": "B", "unverified": 0})
        self.assertIn("verified date is missing", fixture.single(self.lint_json(), "reliability_stale", "topic-a")["msg"])
        self.rewrite_topic("topic-a", extra={"reliability": "B", "verified": '"2026-01-01"', "unverified": 0})
        stale = fixture.single(self.lint_json(), "reliability_stale", "topic-a")
        self.assertEqual(stale["sev"], "INFO")
        self.assertEqual(fixture.findings(self.lint_json(), "verify_stale", "topic-a"), [])

    def test_19_unverified_claims_must_sit_in_their_section_and_match_the_count(self):
        fresh = {"reliability": "A", "verified": '"2026-10-20"'}
        self.rewrite_topic("topic-a", extra=dict(fresh, unverified=0), detail=["Unverified claim (unverified)"])
        data = self.lint_json()
        self.assertIn("1 item(s)", fixture.single(data, "unverified_inline", "topic-a")["msg"])
        self.rewrite_topic("topic-a", extra=dict(fresh, unverified=1),
                           unverified=["- First claim (unverified)", "- Second claim (unverified)"])
        data = self.lint_json()
        self.assertEqual(fixture.findings(data, "unverified_inline", "topic-a"), [])
        self.assertIn("items 2", fixture.single(data, "unverified_count", "topic-a")["msg"])
        self.rewrite_topic("topic-a", extra=dict(fresh, unverified=2),
                           unverified=["- First claim (unverified)", "- Second claim (unverified)"])
        self.assertEqual(fixture.findings(self.lint_json(), "unverified_count", "topic-a"), [])

    def test_20_reliability_cannot_exceed_a_wiki_source_topic(self):
        fresh = {"verified": '"2026-10-20"', "unverified": 0}
        self.rewrite_topic("topic-c", extra=dict(fresh, reliability="C"))
        self.rewrite_topic("topic-a", sources=["[[topic-c]]"], extra=dict(fresh, reliability="A"))
        over = fixture.single(self.lint_json(), "reliability_over_wiki", "topic-a")
        self.assertIn("[[topic-c]] (C)", over["msg"])
        self.rewrite_topic("topic-a", sources=["[[topic-c]]"], extra=dict(fresh, reliability="C"))
        self.assertEqual(fixture.findings(self.lint_json(), "reliability_over_wiki", "topic-a"), [])

    def test_21_secret_topic_skips_audit_checks_and_counts_as_d_when_cited(self):
        self.rewrite_topic("topic-c", extra={"reliability": "secret"}, detail=["Internal prose (unverified)"])
        data = self.lint_json()
        for code in ("no_reliability", "reliability_stale", "unverified_inline", "unverified_count"):
            self.assertEqual(fixture.findings(data, code, "topic-c"), [])
        fresh = {"verified": '"2026-10-20"', "unverified": 0}
        self.rewrite_topic("topic-a", sources=["[[topic-c]]"], extra=dict(fresh, reliability="C"))
        self.assertIn("[[topic-c]] (secret)", fixture.single(self.lint_json(), "reliability_over_wiki", "topic-a")["msg"])
        self.rewrite_topic("topic-a", sources=["[[topic-c]]"], extra=dict(fresh, reliability="D"))
        self.assertEqual(fixture.findings(self.lint_json(), "reliability_over_wiki", "topic-a"), [])

    def test_22_links_to_obsidian_base_and_canvas_files_resolve(self):
        self.rewrite_topic("topic-a", detail=["View [[view.base]]", "Diagram [[map.canvas]]"])
        broken = [f["msg"] for f in fixture.findings(self.lint_json(), "broken_link", "topic-a")]
        self.assertEqual(sorted(broken), ["[[map.canvas]] target missing", "[[view.base]] target missing"])
        fixture.put(self.vault, "_wiki/view.base", "views:\n  - type: table\n")
        fixture.put(self.vault, "_workspace/map.canvas", "{}")
        data = self.lint_json()
        self.assertEqual(fixture.findings(data, "broken_link", "topic-a"), [])
        self.assertEqual([f["msg"] for f in fixture.findings(data, "workspace_link", "topic-a")],
                         ["[[map.canvas]] exists only in _workspace"])

    def test_23_study_meta_validates_stage_and_next_review(self):
        self.rewrite_topic("topic-a", extra={"study_stage": 1, "next_review": '"2026-10-26"'})
        self.rewrite_topic("topic-b", extra={"study_stage": '"mastered"', "next_review": '"2026-12-01"'})
        self.rewrite_topic("topic-c", extra={"study_stage": '"archived"'})
        data = self.lint_json()
        self.assertEqual(fixture.findings(data, "study_meta"), [])

        self.rewrite_topic("topic-a", extra={"study_stage": '"bad"', "next_review": '"2026-10-26"'})
        self.rewrite_topic("topic-b", extra={"study_stage": 2})
        self.rewrite_topic("topic-c", extra={"study_stage": '"mastered"', "next_review": '"not-a-date"'})
        self.rewrite_topic("topic-d", extra={"study_stage": '"archived"', "next_review": '"2026-10-26"'})
        self.rewrite_topic("topic-e", extra={"next_review": '"2026-10-26"'})
        data = self.lint_json()
        self.assertEqual(fixture.single(data, "study_meta", "topic-a")["sev"], "WARNING")
        self.assertEqual(fixture.single(data, "study_meta", "topic-b")["sev"], "WARNING")
        self.assertEqual(fixture.single(data, "study_meta", "topic-c")["sev"], "WARNING")
        self.assertEqual(fixture.single(data, "study_meta", "topic-d")["sev"], "INFO")
        self.assertEqual(fixture.single(data, "study_meta", "topic-e")["sev"], "WARNING")

        changed = fixture.lint_changed(self.vault, ["_wiki/topic-b.md"])
        self.assertIn("next_review", changed)

    def test_24_study_wip_over_warns_above_seven(self):
        names = [s["name"] for s in fixture.base_topics()] + ["topic-g", "topic-h", "topic-i", "topic-j"]
        fixture.put(self.vault, "_wiki/_index.md", fixture.index_page(fixture.TODAY, names))
        fixture.put(self.vault, "_wiki/moc-test.md", fixture.moc_page(fixture.TODAY, names))
        for i, name in enumerate(names[:7]):
            spec = fixture.topic_spec(name, extra={"study_stage": (i % 3) + 1, "next_review": '"2026-10-28"'})
            fixture.write_topic(self.vault, fixture.TODAY, spec)
        fixture.write_topic(self.vault, fixture.TODAY,
                            fixture.topic_spec("topic-h", extra={"study_stage": '"mastered"', "next_review": '"2026-11-01"'}))
        fixture.write_topic(self.vault, fixture.TODAY,
                            fixture.topic_spec("topic-i", extra={"study_stage": '"archived"'}))
        data = self.lint_json()
        self.assertEqual(data["stats"]["study_wip"], 7)
        self.assertEqual(data["stats"]["study_mastered"], 1)
        self.assertEqual(fixture.findings(data, "study_wip_over"), [])

        fixture.write_topic(self.vault, fixture.TODAY,
                            fixture.topic_spec("topic-j", extra={"study_stage": 1, "next_review": '"2026-10-28"'}))
        data = self.lint_json()
        self.assertEqual(data["stats"]["study_wip"], 8)
        over = fixture.single(data, "study_wip_over", "_wiki")
        self.assertEqual(over["sev"], "WARNING")
        self.assertIn("8 > 7", over["msg"])

    def test_25_quick_study_due_priority_and_no_nudge(self):
        self.rewrite_topic("topic-a", extra={"study_stage": '"mastered"', "next_review": '"2026-10-20"'})
        self.rewrite_topic("topic-b", extra={"study_stage": 2, "next_review": '"2026-10-24"'})
        self.rewrite_topic("topic-c", extra={"study_stage": 1, "next_review": '"2026-10-23"'})
        self.rewrite_topic("topic-d", extra={"study_stage": 1, "next_review": '"2026-10-26"'})

        data = self.lint_json()
        self.assertEqual(data["stats"]["study_due"], {
            "topic": "topic-c",
            "stage": "1",
            "next_review": "2026-10-23",
            "overdue_days": 2,
        })
        quick = fixture.checked_stdout(fixture.run(self.vault, fixture.LINT, ["--quick", "--today", fixture.TODAY.isoformat()]))
        self.assertIn("[Review Due] [[topic-c]] (Stage 1, due 2026-10-23) — type 'review' for 1-minute 1-question check", quick)
        self.assertIn("[Todo]", quick)

        no_nudge = fixture.checked_stdout(fixture.run(
            self.vault, fixture.LINT, ["--quick", "--no-nudge", "--today", fixture.TODAY.isoformat()]))
        self.assertNotIn("[Review Due]", no_nudge)
        self.assertNotIn("[Todo]", no_nudge)

        self.rewrite_topic("topic-b", extra={})
        self.rewrite_topic("topic-c", extra={})
        quick_mastered = fixture.checked_stdout(fixture.run(
            self.vault, fixture.LINT, ["--quick", "--today", fixture.TODAY.isoformat()]))
        self.assertIn("[Review Due] [[topic-a]] (mastered, due 2026-10-20) — type 'review' for 1-minute 1-question check", quick_mastered)

    def test_26_superseded_stub_is_excluded_from_study_wip_and_due(self):
        self.rewrite_topic("topic-a", extra={
            "superseded-by": '"[[topic-b]]"',
            "study_stage": 1,
            "next_review": '"2026-10-20"',
        })
        data = self.lint_json()
        self.assertEqual(data["stats"]["study_wip"], 0)
        self.assertIsNone(data["stats"]["study_due"])
        self.assertEqual(fixture.findings(data, "study_meta", "topic-a"), [])

    def test_27_metrics_counts_correction_entries_for_m5(self):
        log_path = self.vault / "_wiki/_session-log.md"
        log_path.write_text(
            fixture.wiki_front("log", fixture.TODAY)
            + "\n# Session Log\n\n"
            + f"- **{fixture.TODAY}** | test | Correction: fixed citation in [[topic-a]]\n"
            + f"- **{fixture.TODAY}** | test | 정정: 출처 수정\n",
            encoding="utf-8",
        )
        data = self.lint_json()
        self.assertEqual(data["stats"]["metrics"]["m5_fixes"], 2)
        out = fixture.checked_stdout(fixture.run(self.vault, fixture.LINT, ["--metrics", "--today", fixture.TODAY.isoformat()]))
        self.assertIn("M5 Correction Signal (30d) | 2/", out)

    def test_legacy_topic_matches_english_in_full_and_changed_lint(self):
        path = self.rewrite_topic(
            "topic-a", origin="mine", judgment=["- A dated decision."],
            extra={"reliability": "A", "verified": '"2026-10-20"', "unverified": 1},
            unverified=["- Check the source (unverified)"],
        )
        rel = "_wiki/topic-a.md"
        english = path.read_text(encoding="utf-8")
        findings = self.lint_json()["findings"]
        changed = fixture.lint_changed(self.vault, [rel])
        korean = english
        for current, legacy in (
            ("## Summary", "## 핵심 요약"), ("## Details", "## 상세"),
            ("## Sources", "## 출처"), ("## Related Topics", "## 관련 토픽"),
            ("## My Judgment", "## 내 판단"), ("## Unverified Claims", "## 미확인 주장"),
            ("(unverified)", "(미확인)"), ("> Source:", "> 출처:"),
        ):
            korean = korean.replace(current, legacy)
        path.write_text(korean, encoding="utf-8")
        self.assertEqual(self.lint_json()["findings"], findings)
        self.assertEqual(fixture.lint_changed(self.vault, [rel]), changed)

        path.write_text(korean.replace("- Summary bullet", "- Claim (미확인)"), encoding="utf-8")
        self.assertIn("1 item(s)", fixture.single(self.lint_json(), "unverified_inline", "topic-a")["msg"])

    def test_legacy_and_current_agent_sections_exclude_only_agent_text(self):
        for name, heading in (("legacy", "Claude Code 세션"), ("current", "Agent Session")):
            body = f"#### {heading}\nAgent line\n#### Notes\nHuman line\n"
            fixture.put(self.vault, f"raw/{name}.md", body, fixture.stamp(fixture.TODAY))
        data = self.lint_json()
        for name in ("legacy", "current"):
            entry = fixture.queue_entry(data, name)
            self.assertEqual((entry["lines"], entry["sample"]), (1, "Human line"))
