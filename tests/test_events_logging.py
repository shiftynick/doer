import json
import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestEventsLogging(unittest.TestCase):
    def test_events_written(self):
        artifacts = Path(".doer/test_runs")
        if artifacts.exists():
            # best-effort cleanup of previous runs
            for p in artifacts.glob("**/*"):
                try:
                    p.unlink()
                except Exception:
                    pass
        flow = {
            "name": "copy",
            "version": "1.0",
            "variables": {"src": "examples/data/input.txt", "dst": "examples/data/out_events.txt"},
            "steps": [
                {
                    "type": "step",
                    "action": "files.read",
                    "params": {"path": "${src}"},
                    "assign": [{"var": "t", "from": "result.text"}],
                },
                {
                    "type": "step",
                    "action": "files.write",
                    "params": {"path": "${dst}", "text": "${t}", "create_parents": "true"},
                },
            ],
        }
        ctx = RunContext(
            variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()], artifacts_dir=artifacts
        )
        execute_flow(flow, ctx)
        # find latest events.jsonl
        runs = list(artifacts.glob("*/events.jsonl"))
        self.assertTrue(runs, "No events.jsonl found")
        content = runs[0].read_text(encoding="utf-8").strip().splitlines()
        self.assertTrue(any(json.loads(line).get("type") == "run_start" for line in content))
        self.assertTrue(any(json.loads(line).get("type") == "run_end" for line in content))


if __name__ == "__main__":
    unittest.main()
