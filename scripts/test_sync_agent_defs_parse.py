"""scripts/sync-agent-defs.py の parse_role の境界（frontmatter の書き方の揺れ・壊れ方）のテスト。

モデルの格と生成物は test_sync_agent_defs_models.py。
実行: python3 -m unittest discover -s scripts -p 'test_*.py'
"""

import tempfile
import unittest
from pathlib import Path

from test_sync_agent_defs import ROLE, sync

HEAD = "---\nname: qa\ndescription: d\nmodel-tier: deep\n"


class ParseRoleBoundaryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "qa.md"

    def tearDown(self):
        self._tmp.cleanup()

    def parse_bytes(self, data):
        self.path.write_bytes(data)
        return sync.parse_role(self.path)

    def parse(self, frontmatter_extra, body="本文\n"):
        return self.parse_bytes((HEAD + frontmatter_extra + "---\n\n" + body).encode("utf-8"))

    def assert_rejected(self, frontmatter_extra, *needles):
        with self.assertRaises(ValueError) as cm:
            self.parse(frontmatter_extra)
        msg = str(cm.exception)
        self.assertIn("qa.md", msg)
        for n in needles:
            self.assertIn(n, msg)
        return msg

    def test_unknown_keys_are_rejected_not_silently_ignored(self):
        # 書き間違えた指定が「掛けたつもり」で効かないのを防ぐ
        for key in ("claude-model", "codex-sandbox", "model_tier", "Model-Tier", "# model-tier"):
            with self.subTest(key=key):
                self.assert_rejected(f"{key}: x\n", repr(key), "未知のキー")

    def test_surrounding_whitespace_is_ignored(self):
        meta, _ = self.parse(" claude-tools :   Read, Bash \n")
        self.assertEqual(meta["claude-tools"], "Read, Bash")

    def test_unparsable_lines_are_rejected(self):
        for line in ("# メモ", "", "claude-tools:Read", "claude-tools:"):
            with self.subTest(line=line):
                self.assert_rejected(line + "\n", "解釈できません")

    def test_empty_value_is_rejected(self):
        self.assert_rejected("claude-tools:   \n", "claude-tools")

    def test_duplicate_keys_are_rejected(self):
        for extra in ("claude-tools: Read\nclaude-tools: Read\n", "claude-tools: Read\nname: qa\n"):
            with self.subTest(extra=extra):
                self.assert_rejected(extra, "重複")

    # --- 区切り・ファイル全体の壊れ方 ---

    def test_empty_file_is_rejected(self):
        with self.assertRaises(ValueError) as cm:
            self.parse_bytes(b"")
        self.assertIn("qa.md", str(cm.exception))

    def test_missing_closing_delimiter_is_rejected(self):
        with self.assertRaises(ValueError) as cm:
            self.parse_bytes((HEAD + "claude-tools: Read\n本文\n").encode("utf-8"))
        self.assertIn("終わり", str(cm.exception))

    def test_bom_is_rejected_rather_than_misread(self):
        with self.assertRaises(ValueError):
            self.parse_bytes(b"\xef\xbb\xbf" + ROLE.encode("utf-8"))

    def test_crlf_file_parses_the_same_as_lf(self):
        lf = (HEAD + "claude-tools: Read\n---\n\n本文1\n本文2\n").encode("utf-8")
        expected = self.parse_bytes(lf)
        self.assertEqual(self.parse_bytes(lf.replace(b"\n", b"\r\n")), expected)

    def test_delimiter_in_body_does_not_end_frontmatter_early(self):
        _, body = self.parse("claude-tools: Read\n", body="前\n---\nunknown-key: x\n")
        self.assertIn("unknown-key: x", body)


if __name__ == "__main__":
    unittest.main()
