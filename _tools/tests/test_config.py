import json
import shutil
import tempfile
import unittest
from pathlib import Path

from . import fixture


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.root = fixture.make_vault(fixture.TODAY)

    def test_01_clip_prefix_classifies_as_external_X_and_raw_as_H(self):
        fixture.put(self.root, "raw/clippings/article.md", "# Clip\n\nExternal article\n", fixture.stamp(fixture.TODAY))
        spec = fixture.topic_spec(
            "topic-clip",
            created="2026-10-20",
            sources=["[[article]]"],
            callout="> Source: [[article]]",
        )
        fixture.write_topic(self.root, fixture.TODAY, spec)
        res = fixture.run(
            self.root, fixture.LINT, ["--json", "--today", fixture.TODAY.isoformat()]
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertGreaterEqual(data["stats"]["metrics"]["m4_independent"], 1)

    def test_02_custom_config_supports_para_override(self):
        cfg = {
            "vault_name": "custom-para",
            "human_dirs": ["6. Daily", "3. Resources"],
            "clip_prefixes": ["Clippings"],
            "deny_tops": ["3. Resources"],
            "daily_dir": "6. Daily",
        }
        fixture.put(self.root, "_tools/wiki_config.json", json.dumps(cfg, ensure_ascii=False))
        fixture.put(self.root, "6. Daily/2026-10/2026-10-25.md", fixture.human_note("Daily memo"), fixture.stamp(fixture.TODAY))
        res = fixture.run(
            self.root, fixture.LINT, ["--json", "--today", fixture.TODAY.isoformat()]
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertIn("6. Daily", data["stats"]["coverage"])
        self.assertIn("3. Resources", data["stats"]["coverage"])


if __name__ == "__main__":
    unittest.main()
