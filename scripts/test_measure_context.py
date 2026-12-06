"""measure-context.py の文字数・基準点・通知。

実行: python3 -m unittest discover -s scripts -p 'test_*.py'
"""

import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from measure_testcase import MeasureTestCase


class SizeAndNudgeTest(MeasureTestCase):
    def test_linked_skill_counted_once(self):
        link = self.root / ".claude" / "skills" / "a"
        link.parent.mkdir(parents=True)
        link.symlink_to(Path("..", "..", ".agents", "skills", "a"))
        self.assertIn("150  合計", self.run_script("size"))

    def test_nudge_asks_for_baseline_then_stays_silent(self):
        self.assertIn("基準点がありません", self.run_script("nudge"))
        self.run_script("save", "--label", "b")
        self.assertEqual(self.run_script("nudge"), "")

    def test_nudge_when_instructions_grow(self):
        self.run_script("save", "--label", "b")
        (self.root / "AGENTS.md").write_text("x" * 200)
        self.assertIn("150 → 250", self.run_script("nudge"))

    def test_nudge_when_baseline_is_old(self):
        self.run_script("save", "--label", "b")
        p = self.root / ".agents" / "context-baseline.json"
        data = json.loads(p.read_text())
        data[0]["at"] = (datetime.now(timezone.utc) - timedelta(days=15)).isoformat()
        p.write_text(json.dumps(data))
        self.assertIn("15 日", self.run_script("nudge"))


if __name__ == "__main__":
    unittest.main()
