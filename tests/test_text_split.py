import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestTextSplit(unittest.TestCase):
    def test_split(self):
        flow = {
            "name": "split",
            "version": "1.0",
            "variables": {"text": "a,b,c"},
            "steps": [
                {
                    "type": "step",
                    "action": "text.split",
                    "params": {"text": "${text}", "by": ","},
                    "assign": [{"var": "chunks", "from": "result.chunks"}],
                }
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertEqual(ctx.variables.get("chunks"), ["a", "b", "c"])


if __name__ == "__main__":
    unittest.main()
