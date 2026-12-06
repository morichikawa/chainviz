"""measure-context.py のテストの共通部分。"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "measure-context.py"


class MeasureTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "repo"
        self.logs = self.root.parent / "logs"
        (self.root / ".agents" / "skills" / "a").mkdir(parents=True)
        self.logs.mkdir()
        (self.root / "AGENTS.md").write_text("x" * 100)
        (self.root / ".agents" / "skills" / "a" / "SKILL.md").write_text("y" * 50)

    def run_script(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), "--root", str(self.root), *args],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def write_run(self, name, when, fixed=100, requests=1, tools=(), model="model-a", directory=None):
        """tools は (ツール名, 入力, 結果の文字列)。各行は同じ id で2回書く。"""
        rows = []
        for i in range(requests):
            row = {"type": "assistant", "timestamp": when.isoformat(), "cwd": str(self.root),
                   "message": {"id": f"m{i}", "model": model, "usage": {"input_tokens": fixed}}}
            rows += [row, row]
        for i, (tool, inp, result) in enumerate(tools):
            rows.append({"type": "assistant", "timestamp": when.isoformat(), "cwd": str(self.root),
                         "message": {"content": [{"type": "tool_use", "id": f"t{i}", "name": tool, "input": inp}]}})
            rows.append({"type": "user", "timestamp": when.isoformat(), "cwd": str(self.root),
                         "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": result}]}})
        path = (directory or self.logs) / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
