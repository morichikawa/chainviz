"""measure-context.py savings の指標と判定。"""

import unittest
from datetime import datetime, timedelta, timezone

from measure_testcase import MeasureTestCase


class SavingsTest(MeasureTestCase):
    def setUp(self):
        super().setUp()
        self.run_script("save", "--label", "b")
        self.now = datetime.now(timezone.utc)

    def pair(self, i, before, after, **kw):
        self.write_run(f"before{i}", self.now - timedelta(days=1), **before, **kw)
        self.write_run(f"after{i}", self.now + timedelta(days=1), **after, **kw)

    def savings(self, *extra):
        return self.run_script("savings", "--logs", str(self.logs), *extra)

    def line(self, out, title):
        return next(l for l in out.splitlines() if title in l)

    def test_fixed_cost_drop_is_detected_apart_from_task_size(self):
        for i, n in enumerate((1, 2, 3, 8, 9)):
            self.pair(i, {"fixed": 1000, "requests": n}, {"fixed": 500, "requests": n})
        out = self.savings()
        self.assertIn("1,000 → 500（-50.0%）", self.line(out, "固定費"))
        self.assertIn("差あり", self.line(out, "固定費"))
        self.assertIn("揺れの範囲内", self.line(out, "リクエスト数"))
        self.assertIn("3 → 3", self.line(out, "リクエスト数"))  # 重複行は1回だけ数える

    def test_model_switch_is_compared_within_role(self):
        for i in range(5):
            self.write_run(f"b{i}", self.now - timedelta(days=1), model="big")
            self.write_run(f"a{i}", self.now + timedelta(days=1), model="small")
        out = self.savings()
        self.assertIn("main / big → small（起動 5 → 5）", out)
        self.assertIn("単価差は入っていない", out)

    def test_refuses_to_judge_few_runs(self):
        self.write_run("one", self.now + timedelta(days=1))
        self.assertIn("判断できない", self.savings())

    def test_skill_filter_and_multiple_log_dirs(self):
        other = self.logs.parent / "logs2"
        other.mkdir()
        used = (("Skill", {"skill": "s"}, "ok"),)
        self.write_run("a", self.now, tools=used)
        self.write_run("b", self.now, directory=other, tools=used)
        self.write_run("c", self.now)
        out = self.savings("--logs", str(other), "--skill", "s")
        self.assertIn("2 ディレクトリ / 2 起動", out)


if __name__ == "__main__":
    unittest.main()
