import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import ACTION_REGISTRY, execute_flow


class TestErrorAndRetry(unittest.TestCase):
    def setUp(self):
        # register a flaky action for this test
        self.count = {"n": 0}

        def flaky(params, ctx):
            self.count["n"] += 1
            if self.count["n"] < 3:
                raise RuntimeError("flaky")
            return {"ok": True}

        ACTION_REGISTRY["test.flaky"] = flaky

    def test_on_error_continue(self):
        # First step fails (missing file), but on_error=continue allows proceeding
        out = Path("examples/data/error_continue.txt")
        if out.exists():
            out.unlink()
        flow = {
            "name": "err",
            "version": "1.0",
            "variables": {"missing": "examples/data/does_not_exist.txt", "out": str(out)},
            "steps": [
                {"type": "step", "action": "files.read", "on_error": "continue", "params": {"path": "${missing}"}},
                {
                    "type": "step",
                    "action": "files.write",
                    "params": {"path": "${out}", "text": "ok", "create_parents": "true"},
                },
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertTrue(out.exists())
        self.assertEqual(out.read_text(encoding="utf-8").strip(), "ok")
        out.unlink()

    def test_retry_succeeds(self):
        flow = {
            "name": "flaky",
            "version": "1.0",
            "variables": {},
            "steps": [
                {
                    "type": "step",
                    "action": "test.flaky",
                    "retry": 2,
                    "params": {},
                    "assign": [{"var": "ok", "from": "result.ok"}],
                }
            ],
        }
        ctx = RunContext(variables={}, dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertTrue(ctx.variables.get("ok"))


if __name__ == "__main__":
    unittest.main()
