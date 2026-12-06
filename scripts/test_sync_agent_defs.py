"""scripts/sync-agent-defs.py のユニットテスト。

実行: python3 -m unittest discover -s scripts -p 'test_*.py'
"""

import importlib.util
import io
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "sync_agent_defs", Path(__file__).resolve().parent / "sync-agent-defs.py"
)
sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sync)

ROLE = """---
name: qa
description: 検証担当。コードは書かない: 直さない。
claude-tools: Read, Bash
model-tier: deep
---

本文1行目
本文2行目
"""


MODELS = '[tiers.deep]\nclaude = { model = "opus" }\n'


class SyncAgentDefsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._saved = {k: getattr(sync, k) for k in (
            "REPO_ROOT", "ROLES_DIR", "CLAUDE_DIR", "CODEX_DIR", "SKILLS_DIR", "CLAUDE_SKILLS_DIR")}
        sync.REPO_ROOT = self.root
        sync.ROLES_DIR = self.root / ".agents" / "roles"
        sync.CLAUDE_DIR = self.root / ".claude" / "agents"
        sync.CODEX_DIR = self.root / ".codex" / "agents"
        sync.SKILLS_DIR = self.root / ".agents" / "skills"
        sync.CLAUDE_SKILLS_DIR = self.root / ".claude" / "skills"
        sync.ROLES_DIR.mkdir(parents=True)
        (self.root / ".agents" / "models.toml").write_text(MODELS, encoding="utf-8")

    def tearDown(self):
        for k, v in self._saved.items():
            setattr(sync, k, v)
        self._tmp.cleanup()

    def write_role(self, name="qa", text=ROLE):
        (sync.ROLES_DIR / f"{name}.md").write_text(text, encoding="utf-8")

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = sync.main(["sync-agent-defs.py", *args])
        return code, out.getvalue(), err.getvalue()

    # --- 生成 ---

    def test_generates_claude_definition_with_tool_specific_keys(self):
        self.write_role()
        self.assertEqual(self.run_main()[0], 0)
        text = (sync.CLAUDE_DIR / "qa.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith(
            "---\nname: qa\ndescription: 検証担当。コードは書かない: 直さない。\n"
            "tools: Read, Bash\nmodel: opus\n---\n"))
        self.assertIn(sync.GENERATED_MARKER, text)
        self.assertTrue(text.endswith("本文1行目\n本文2行目\n"))
        self.assertNotIn("claude-tools", text)

    def test_generates_codex_definition_that_round_trips_through_toml(self):
        self.write_role()
        self.run_main()
        data = tomllib.loads((sync.CODEX_DIR / "qa.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "qa")
        self.assertEqual(data["description"], "検証担当。コードは書かない: 直さない。")
        self.assertEqual(data["developer_instructions"], "本文1行目\n本文2行目\n")

    def test_body_with_toml_special_sequences_survives(self):
        for body in ("a'''b\n", "末尾が引用符'", 'バックスラッシュ\\n と "二重引用符"\n'):
            with self.subTest(body=body):
                self.write_role(text=ROLE.split("---\n\n")[0] + "---\n\n" + body)
                self.run_main()
                data = tomllib.loads((sync.CODEX_DIR / "qa.toml").read_text(encoding="utf-8"))
                self.assertEqual(data["developer_instructions"], body.strip("\n") + "\n")

    # --- 正本の検証 ---

    def test_rejects_role_without_frontmatter(self):
        self.write_role(text="本文だけ\n")
        code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("frontmatter", err)

    def test_rejects_role_missing_required_key(self):
        self.write_role(text=ROLE.replace("model-tier: deep\n", ""))
        code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("model-tier", err)

    def test_rejects_empty_roles_directory(self):
        self.assertEqual(self.run_main("--check")[0], 1)

    # --- --check ---

    def test_check_passes_after_generation(self):
        self.write_role()
        self.run_main()
        self.assertEqual(self.run_main("--check")[0], 0)

    def test_check_fails_and_writes_nothing_when_not_generated(self):
        self.write_role()
        code, _, err = self.run_main("--check")
        self.assertEqual(code, 1)
        self.assertIn("qa.toml", err)
        self.assertFalse(sync.CODEX_DIR.exists())

    def test_check_detects_hand_edited_output(self):
        self.write_role()
        self.run_main()
        with (sync.CODEX_DIR / "qa.toml").open("a", encoding="utf-8") as f:
            f.write("# 手で追記\n")
        self.assertEqual(self.run_main("--check")[0], 1)

    # --- 残骸の扱い ---

    def test_removes_generated_output_whose_role_was_deleted(self):
        self.write_role()
        self.write_role("old")
        self.run_main()
        (sync.ROLES_DIR / "old.md").unlink()
        self.assertEqual(self.run_main("--check")[0], 1)
        self.run_main()
        self.assertFalse((sync.CLAUDE_DIR / "old.md").exists())
        self.assertFalse((sync.CODEX_DIR / "old.toml").exists())

    def test_keeps_hand_written_tool_specific_definition(self):
        self.write_role()
        self.run_main()
        manual = sync.CLAUDE_DIR / "manual.md"
        manual.write_text("---\nname: manual\ndescription: d\n---\n本文\n", encoding="utf-8")
        self.assertEqual(self.run_main("--check")[0], 0)
        self.run_main()
        self.assertTrue(manual.exists())

    # --- 共有スキルのリンク ---

    def make_skill(self, name="sync-docs"):
        skill = sync.SKILLS_DIR / name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: x\n---\n", encoding="utf-8")
        return skill

    def test_creates_relative_symlink_for_shared_skill(self):
        self.write_role()
        skill = self.make_skill()
        self.run_main()
        link = sync.CLAUDE_SKILLS_DIR / "sync-docs"
        self.assertTrue(link.is_symlink())
        self.assertFalse(Path(link.readlink()).is_absolute())
        self.assertEqual(link.resolve(), skill.resolve())
        self.assertEqual(self.run_main("--check")[0], 0)

    def test_check_detects_missing_and_wrong_symlink(self):
        self.write_role()
        self.make_skill()
        self.run_main()
        link = sync.CLAUDE_SKILLS_DIR / "sync-docs"
        link.unlink()
        self.assertEqual(self.run_main("--check")[0], 1)
        other = self.make_skill("other")
        link.symlink_to(other, target_is_directory=True)
        self.assertEqual(self.run_main("--check")[0], 1)
        self.run_main()
        self.assertEqual(link.resolve(), (sync.SKILLS_DIR / "sync-docs").resolve())

    def test_refuses_to_replace_real_directory_with_symlink(self):
        self.write_role()
        self.make_skill()
        real = sync.CLAUDE_SKILLS_DIR / "sync-docs"
        real.mkdir(parents=True)
        code, _, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn("実ディレクトリ", err)
        self.assertFalse(real.is_symlink())

    def test_ignores_skill_directory_without_skill_md(self):
        self.write_role()
        (sync.SKILLS_DIR / "draft").mkdir(parents=True)
        self.run_main()
        self.assertFalse((sync.CLAUDE_SKILLS_DIR / "draft").exists())


if __name__ == "__main__":
    unittest.main()
