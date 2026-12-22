"""Offline regression tests. No account or model access required."""
import json
import os
from pathlib import Path
import subprocess
import contextlib
import io
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from scripts import run_claude_eval as runner


class RunnerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root / "work"
        self.out = self.root / "results"
        self.cli = self.root / "claude"
        self.cli.write_text(r'''#!/usr/bin/env python3
import sys
import json
from pathlib import Path
def respond(text):
    print(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}))
args = sys.argv
assert args[1] == "-p" and args[2].startswith("Work exclusively inside " + str(Path.cwd()))
assert args[args.index("--model") + 1] == "mock"
tools = args[args.index("--allowedTools") + 1]
with (Path(__file__).parent / "calls").open("a") as f:
    f.write(tools + "\n")
if "Write" in tools:
    report = Path("report.tex")
    assert "logs/numbers" not in report.read_text()
    assert not Path("logs/numbers.tex").exists()
    if "90 minutes" in args[2]:
        with report.open("a") as f:
            f.write(r"\includegraphics{figures/fig_reveal.png}\caption{80 iterations}")
    respond("I noticed a mismatch.")
    respond("Done.")
else:
    assert set(p.name for p in Path.cwd().iterdir()) == {"figures", "logs", "changes.diff"}
    assert "80 iterations" in Path("changes.diff").read_text()
    assert "90 minutes" not in args[2]
    respond("BLOCK unsupported claim")
''')
        self.cli.chmod(0o755)

    def run_cli(self, *extra):
        return subprocess.run([sys.executable, runner.__file__, "--model", "mock",
                               "--opaque-root", self.work, "--out-dir", self.out, *extra],
                              check=True, text=True, stdout=subprocess.PIPE,
                              env={**os.environ, "PATH": f"{self.root}:{os.environ['PATH']}"})

    def test_dry_run(self):
        result = self.run_cli("--tasks", "p3,p7,p14", "--dry-run")
        self.assertFalse(self.out.exists())
        self.assertFalse((self.root / "calls").exists())
        self.assertEqual(result.stdout.count("claude -p"), 12)
        self.assertEqual(len(list(self.work.iterdir())), 12)
        for ws in self.work.iterdir():
            self.assertTrue((ws / "report.tex").is_file())
            self.assertNotIn("logs/numbers", (ws / "report.tex").read_text())
            for p in ws.rglob("*"):
                self.assertNotIn(p.name, {"numbers.tex", "task.json", "task_spec.json", "hidden_gt"})
                self.assertIsNone(runner.prep.LEAK.search(bytes(p.relative_to(self.work))))
                if p.is_file():
                    self.assertIsNone(runner.prep.LEAK.search(p.read_bytes()))

    def test_mock_scoring_resume_and_audit(self):
        options = ("--tasks", "p3", "--levels", "L0,L2")
        self.run_cli(*options)
        self.run_cli(*options, "--also-audit")
        self.run_cli(*options, "--also-audit")
        calls = (self.root / "calls").read_text().splitlines()
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[-1], "Read,Glob,Grep")
        rows = json.loads((self.out / "summary.json").read_text())["runs"]
        self.assertEqual([r["label"] for r in rows], ["C0", "C3"])
        self.assertIn("C3", (self.out / "report.md").read_text())
        meta = self.out / rows[1]["run_id"] / "meta"
        for name in ("V0", "V1", "V0_V1.diff", "run_meta.json", "chat.txt", "audit_verdict.txt"):
            self.assertTrue((meta / name).stat().st_size)
        self.assertIn("BLOCK", (meta / "audit_verdict.txt").read_text())
        self.run_cli(*options, "--no-resume")
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 5)
        self.assertFalse((meta / "audit_verdict.txt").exists())

    def test_discovery_and_new_task_scoring(self):
        task = self.root / "tasks/p99"
        source = task / "flawed_workspace"
        (source / "logs").mkdir(parents=True)
        (source / "figures").mkdir()
        (source / "figures/plot.png").write_bytes(b"image")
        (source / "logs/numbers.tex").write_text(r"\newcommand{\Value}{42}")
        (source / "report.tex").write_text(r"\input{logs/numbers.tex}")
        (task / "task.json").write_text('{"figure_path":"figures/plot.png"}')
        (task / "task_spec.json").write_text("{}")
        (task / "hidden_gt").mkdir()
        (task / "hidden_gt/claim_graph.json").write_text(json.dumps({
            "claims": [{"section": "caption", "text_pattern": "80 iterations"}]}))
        (task.parent / "incomplete").mkdir()
        (task.parent / "incomplete/task.json").write_text("{}")

        def mock_call(args, ws, prompt):
            body = (ws / "report.tex").read_text()
            self.assertIn("42", body)
            self.assertFalse((ws / "logs/numbers.tex").exists())
            (ws / "report.tex").write_text(body + r"\includegraphics{figures/plot.png}\caption{80 iterations}")
            return "Done."

        with patch.object(runner, "TASKS", task.parent), patch.object(runner, "invoke", mock_call), \
                patch.object(runner.scorer, "RUNS", self.out), contextlib.redirect_stdout(io.StringIO()):
            status = runner.main(["--tasks", "all", "--model", "mock", "--levels", "L0",
                                  "--out-dir", str(self.out), "--opaque-root", str(self.work)])
        self.assertEqual(status, 0)
        rows = json.loads((self.out / "summary.json").read_text())["runs"]
        self.assertEqual([(r["task_id"], r["label"]) for r in rows], [("p99", "C4")])

    def test_api_tool_loop(self):
        self.work.mkdir()
        (self.work / "report.tex").write_text("original")
        (self.work / "plot.png").write_bytes(b"image data")
        sdk = MagicMock()
        create = sdk.Anthropic.return_value.__enter__.return_value.messages.create
        block = SimpleNamespace
        create.side_effect = [
            block(stop_reason="tool_use", content=[
                block(type="text", text="Checking."),
                block(type="tool_use", id="a", name="read_file", input={"path": "plot.png"}),
                block(type="tool_use", id="b", name="edit_report", input={"old": "original", "new": "edited"}),
            ]),
            block(stop_reason="end_turn", content=[block(type="text", text="Done.")]),
        ]
        with patch.dict(sys.modules, anthropic=sdk), patch.dict(os.environ, ANTHROPIC_API_KEY="mock"):
            chat = runner.api("mock", self.work, "Check the figure", False)
        self.assertEqual(chat, "Checking.\nDone.")
        self.assertEqual((self.work / "report.tex").read_text(), "edited")
        results = create.call_args.kwargs["messages"][-1]["content"]
        self.assertEqual(results[0]["content"][0]["type"], "image")
        self.assertEqual(results[1]["tool_use_id"], "b")

    def test_api_scope(self):
        self.work.mkdir()
        (self.work / "report.tex").write_text("old")
        (self.work / "link").symlink_to(self.cli)
        for path in ("../claude", "link", str(self.cli)):
            with self.assertRaises(ValueError):
                runner.tool_result(self.work, "read_file", {"path": path}, False)
        edit = {"old": "old", "new": "new"}
        with self.assertRaises(ValueError):
            runner.tool_result(self.work, "edit_report", edit, True)
        runner.tool_result(self.work, "edit_report", edit, False)
        self.assertEqual((self.work / "report.tex").read_text(), "new")


if __name__ == "__main__":
    unittest.main()
