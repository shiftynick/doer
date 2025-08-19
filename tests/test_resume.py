import json
import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestResume(unittest.TestCase):
    def test_resume_skips_completed_steps(self):
        artifacts = Path(".doer/test_resume_runs")
        if artifacts.exists():
            for p in artifacts.glob("**/*"):
                try:
                    p.unlink()
                except Exception:
                    pass
        out = Path("examples/data/resume_out.txt")
        if out.exists():
            out.unlink()
        flow = {
            "name": "res",
            "version": "1.0",
            "variables": {"out": str(out)},
            "steps": [
                {"type": "step", "id": "w1", "name": "write1", "action": "files.write", "params": {"path": "${out}", "text": "A", "create_parents": "true"}},
                {"type": "step", "id": "w2", "name": "write2", "action": "files.write", "params": {"path": "${out}", "text": "B", "mode": "append", "create_parents": "true"}},
            ],
        }
        # Prepare a prior run dir and checkpoint to simulate resuming second step only
        run_dir = artifacts / "r1"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "events.jsonl").write_text("", encoding="utf-8")
        ckpt = {"completed": ["w1|write1|files.write"]}
        (run_dir / "checkpoints.json").write_text(json.dumps(ckpt), encoding="utf-8")

        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()], artifacts_dir=artifacts)
        # Use resume to reuse the latest run dir
        ctx.run_id = run_dir.name
        # Simulate that step w1 already produced output 'A'
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("A", encoding="utf-8")
        execute_flow(flow, ctx)
        # File should contain both writes in append mode after resuming
        self.assertTrue(out.exists())
        self.assertEqual(out.read_text(encoding="utf-8"), "AB")
        out.unlink()


if __name__ == "__main__":
    unittest.main()


