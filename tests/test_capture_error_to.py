import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestCaptureErrorTo(unittest.TestCase):
    def test_capture_error_to_on_continue(self):
        # Make a step that will error (reading a non-existent file), but continue and capture error
        flow = {
            "name": "errcap",
            "version": "1.0",
            "variables": {},
            "steps": [
                {
                    "type": "step",
                    "id": "s1",
                    "name": "bad_read",
                    "action": "files.read",
                    "params": {"path": "examples/data/does_not_exist.txt"},
                    "on_error": "continue",
                    "retry": 0,
                    "capture_error_to": "err",
                },
                {
                    "type": "step",
                    "id": "s2",
                    "name": "write_out",
                    "action": "files.write",
                    "params": {"path": "examples/data/err_out.txt", "text": "OK", "create_parents": "true"},
                },
            ],
        }
        out = Path("examples/data/err_out.txt")
        if out.exists():
            out.unlink()
        ctx = RunContext(variables={}, dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertIn("err", ctx.variables)
        self.assertTrue(isinstance(ctx.variables["err"], str) and len(ctx.variables["err"]) > 0)
        self.assertTrue(out.exists())
        out.unlink()


if __name__ == "__main__":
    unittest.main()
