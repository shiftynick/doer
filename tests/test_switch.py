import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestSwitch(unittest.TestCase):
    def test_switch_exec(self):
        out = Path("examples/data/switch.txt")
        if out.exists():
            out.unlink()
        flow = {
            "name": "sw",
            "version": "1.0",
            "variables": {"mode": "a", "path": str(out)},
            "steps": [
                {"type": "switch", "expr": "${mode}", "cases": [
                    {"value": "a", "children": [
                        {"type": "step", "action": "files.write", "params": {"path": "${path}", "text": "A", "create_parents": "true"}}
                    ]},
                    {"value": "b", "children": [
                        {"type": "step", "action": "files.write", "params": {"path": "${path}", "text": "B", "create_parents": "true"}}
                    ]}
                ], "default": []}
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertEqual(out.read_text(encoding="utf-8").strip(), "A")
        out.unlink()


if __name__ == "__main__":
    unittest.main()


