"""measure-context.py candidates のまとめ方・伏せ字・worklog の節約候補。"""

import unittest
from datetime import datetime, timezone

from measure_testcase import MeasureTestCase


class CandidatesTest(MeasureTestCase):
    def candidates(self, tools):
        self.write_run("r", datetime.now(timezone.utc), tools=tools)
        return self.run_script("candidates", "--logs", str(self.logs))

    def bash(self, *commands, result="x"):
        return [("Bash", {"command": c}, result) for c in commands]

    def test_commands_grouped_across_numbers_and_directories(self):
        out = self.candidates(self.bash(
            f"cd {self.root} && git diff HEAD~1 {self.root}/a.py",
            f"cd {self.root}-wt && git diff HEAD~2 {self.root}-wt/a.py",
            "git diff HEAD~3 a.py"))
        self.assertIn("3回  git diff", out)
        self.assertIn("3回  git diff HEAD~N a.py", out)

    def test_assignment_only_segment_and_worktree_container_skipped(self):
        out = self.candidates(self.bash(*[f"S=/tmp/x; pnpm test {self.root}-wt/i1/a.py"] * 3))
        self.assertIn("3回  pnpm test", out)
        self.assertIn("pnpm test a.py", out)

    def test_output_size_grouped_by_command_and_file(self):
        out = self.candidates(
            self.bash("pnpm test", result="y" * 40)
            + [("Read", {"file_path": f"{self.root}/docs/A.md"}, "z" * 70)])
        self.assertIn("40字  Bash pnpm test", out)
        self.assertIn("70字  Read docs/A.md", out)

    def test_secrets_are_not_printed(self):
        secret = "s3cretVALUE0123456789"
        commands = [
            f"API_TOKEN={secret} ./run", f"curl -H 'Authorization: Bearer {secret}' x",
            f"curl -u user:{secret} x", f"tool --password {secret}", f"tool --api-key={secret}",
            f"git clone https://u:{secret}@example.com/r", f"curl 'https://e.com/?token={secret}'",
            f"echo ghp_{secret}", f"curl https://discord.com/api/webhooks/1/{secret}",
            f"echo {secret}abcdefghijkl", f"cat <<EOF\n{secret}\nEOF",
        ]
        out = self.candidates(self.bash(*[c for c in commands for _ in range(3)]))
        self.assertNotIn(secret, out)

    def test_paths_survive_redaction(self):
        path = "docs/adr/2026-01-01-a-rather-long-decision-slug-name.md"
        out = self.candidates(self.bash(*[f"cat {path}"] * 3))
        self.assertIn("cat docs/adr/N-N-N-a-rather-long-decision-slug-name.md", out)

    def test_skill_usage_per_role(self):
        out = self.candidates([("Skill", {"skill": "s"}, "ok")])
        self.assertIn("main: 1 / 1 / 0", out)

    def test_skill_read_through_shell_is_counted(self):
        out = self.candidates(self.bash("cat .agents/skills/s/principles/a.md"))
        self.assertIn("main: 1 / 0 / 1", out)

    def test_listing_skill_directory_is_not_a_read(self):
        out = self.candidates(self.bash("ls .agents/skills/"))
        self.assertIn("main: 1 / 0 / 0", out)

    def test_pending_worklog_candidates_only(self):
        log = self.root / "docs" / "worklog"
        log.mkdir(parents=True)
        (log / "issue-1.md").write_text(
            "## 節約候補\n\n- [ ] todo-here\n- [x] done\n\n## 他\n\n- [ ] unrelated\n")
        out = self.candidates([])
        self.assertIn("docs/worklog/issue-1.md:3  - [ ] todo-here", out)
        self.assertNotIn("done", out)
        self.assertNotIn("unrelated", out)


if __name__ == "__main__":
    unittest.main()
