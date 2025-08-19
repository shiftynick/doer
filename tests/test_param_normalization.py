import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestParamNormalization(unittest.TestCase):
    def test_boolean_and_defaults(self):
        # files.write create_parents defaults to true and boolean coercion should work
        out = Path("examples/data/norm_out.txt")
        if out.exists():
            out.unlink()
        flow = {
            "name": "norm",
            "version": "1.0",
            "variables": {"out": str(out)},
            "steps": [
                {"type": "step", "action": "files.write", "params": {"path": "${out}", "text": "x", "create_parents": "true"}},
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertTrue(out.exists())
        out.unlink()


if __name__ == "__main__":
    unittest.main()


