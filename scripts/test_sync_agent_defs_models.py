"""sync-agent-defs.py のモデルの格（.agents/models.toml）と、実際の正本の整合。"""

import re
import tomllib
import unittest

from test_sync_agent_defs import ROLE, SyncAgentDefsTest, sync

FULL = ('[tiers.deep]\nclaude = { model = "opus", effort = "high" }\n'
        'codex = { model = "gpt-x", effort = "low" }\n')


class ModelTierTest(unittest.TestCase):
    setUp = SyncAgentDefsTest.setUp
    tearDown = SyncAgentDefsTest.tearDown
    write_role = SyncAgentDefsTest.write_role
    run_main = SyncAgentDefsTest.run_main

    def models(self, text):
        (self.root / ".agents" / "models.toml").write_text(text, encoding="utf-8")

    def test_tier_sets_model_and_effort_for_both_services(self):
        self.write_role()
        self.models(FULL)
        self.assertEqual(self.run_main()[0], 0)
        self.assertIn("model: opus\neffort: high\n---", (sync.CLAUDE_DIR / "qa.md").read_text(encoding="utf-8"))
        data = tomllib.loads((sync.CODEX_DIR / "qa.toml").read_text(encoding="utf-8"))
        self.assertEqual((data["model"], data["model_reasoning_effort"]), ("gpt-x", "low"))

    def test_omitted_service_writes_no_model(self):
        self.write_role()
        self.run_main()
        self.assertNotIn("model", tomllib.loads((sync.CODEX_DIR / "qa.toml").read_text(encoding="utf-8")))

    def test_check_detects_models_change(self):
        self.write_role()
        self.run_main()
        self.models(FULL)
        self.assertEqual(self.run_main("--check")[0], 1)

    def test_invalid_input_writes_nothing(self):
        bad = ("", "[tiers.other]\n", '[tiers.deep]\ncursor = { model = "x" }\n',
               '[tiers.deep]\nclaude = { model = "a b" }\n',
               '[tiers.deep]\nclaude = { model = "opus", effort = "max!" }\n',
               '[tiers.deep]\nclaude = { model = "opus", temperature = 1 }\n', "[price]\n")
        self.write_role()
        for text in bad:
            with self.subTest(text=text):
                self.models(text)
                self.assertEqual(self.run_main()[0], 1)
                self.assertFalse(sync.CLAUDE_DIR.exists())


class RealDefinitionsTest(unittest.TestCase):
    def test_every_role_resolves_and_skill_users_may_call_skill(self):
        self.assertTrue(sync.expected_outputs())
        for path in sync.ROLES_DIR.glob("*.md"):
            meta, body = sync.parse_role(path)
            if "Skill ツール" in body:
                self.assertIn("Skill", meta["claude-tools"], path.name)

    def test_pstack_index_matches_vendored_files(self):
        skill = sync.SKILLS_DIR / "pstack-principles"
        listed = set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", (skill / "SKILL.md").read_text(encoding="utf-8")))
        files = {p.stem for p in (skill / "principles").glob("*.md")}
        self.assertEqual(listed, files)
        self.assertIn("MIT License", (skill / "LICENSE").read_text(encoding="utf-8"))
        self.assertRegex((skill / "SOURCE.md").read_text(encoding="utf-8"), r"[0-9a-f]{40}")


if __name__ == "__main__":
    unittest.main()
