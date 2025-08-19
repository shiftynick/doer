import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestQuotas(unittest.TestCase):
    def test_read_quota_enforced(self):
        # Set a tiny read quota and attempt to read more than allowed
        flow = {
            "name": "quota",
            "version": "1.0",
            "variables": {"p": "examples/data/input.txt"},
            "steps": [
                {"type": "step", "id": "r", "name": "read", "action": "files.read", "params": {"path": "${p}", "max_bytes": 100000}},
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()], max_bytes_read_per_run=1)
        with self.assertRaises(ValueError):
            execute_flow(flow, ctx)

    def test_write_quota_enforced(self):
        out = Path("examples/data/quota_out.txt")
        if out.exists():
            out.unlink()
        flow = {
            "name": "quota_w",
            "version": "1.0",
            "variables": {"p": str(out)},
            "steps": [
                {"type": "step", "id": "w", "name": "write", "action": "files.write", "params": {"path": "${p}", "text": "hello", "create_parents": "true"}},
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()], max_bytes_write_per_run=1)
        with self.assertRaises(ValueError):
            execute_flow(flow, ctx)
        if out.exists():
            out.unlink()


if __name__ == "__main__":
    unittest.main()


