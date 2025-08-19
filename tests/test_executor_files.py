import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestExecutorFiles(unittest.TestCase):
    def test_copy(self):
        src = Path("examples/data/input.txt")
        dst = Path("examples/data/test_out.txt")
        if dst.exists():
            dst.unlink()
        flow = {
            "name": "copy",
            "version": "1.0",
            "variables": {"src": str(src), "dst": str(dst)},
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
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertTrue(dst.exists())
        self.assertEqual(dst.read_text(encoding="utf-8").strip(), src.read_text(encoding="utf-8").strip())
        dst.unlink()


if __name__ == "__main__":
    unittest.main()
