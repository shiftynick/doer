import time
import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import ACTION_REGISTRY, execute_flow


class TestIfAndTimeout(unittest.TestCase):
    def setUp(self):
        def slow(params, ctx):
            time.sleep(0.05)
            return {"done": True}

        ACTION_REGISTRY["test.slow"] = slow

    def test_if_then_else(self):
        flow = {
            "name": "cond",
            "version": "1.0",
            "variables": {"flag": "true"},
            "steps": [
                {
                    "type": "if",
                    "test": "${flag}",
                    "then": [
                        {
                            "type": "step",
                            "action": "files.write",
                            "params": {"path": "examples/data/if_out.txt", "text": "yes", "create_parents": "true"},
                        }
                    ],
                    "else": [
                        {
                            "type": "step",
                            "action": "files.write",
                            "params": {"path": "examples/data/if_out.txt", "text": "no", "create_parents": "true"},
                        }
                    ],
                }
            ],
        }
        out = Path("examples/data/if_out.txt")
        if out.exists():
            out.unlink()
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertEqual(out.read_text(encoding="utf-8").strip(), "yes")
        out.unlink()

    def test_timeout(self):
        flow = {
            "name": "timeout",
            "version": "1.0",
            "variables": {},
            "steps": [{"type": "step", "action": "test.slow", "timeout_ms": 1, "params": {}}],
        }
        ctx = RunContext(variables={}, dry_run=False, allowed_dirs=[Path.cwd()])
        with self.assertRaises(TimeoutError):
            execute_flow(flow, ctx)


if __name__ == "__main__":
    unittest.main()
