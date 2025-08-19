import json
import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestForeachTodo(unittest.TestCase):
    def setUp(self):
        self.todo_path = Path.cwd() / ".doer" / "todo.json"
        if self.todo_path.exists():
            self.todo_path.unlink()

    def test_seed_items(self):
        flow = {
            "name": "todo",
            "version": "1.0",
            "variables": {"name": "Inbox"},
            "steps": [
                {
                    "type": "step",
                    "action": "todo.create_list",
                    "params": {"name": "${name}"},
                    "assign": [{"var": "list_id", "from": "result.list_id"}],
                },
                {
                    "type": "foreach",
                    "items": '["A","B"]',
                    "as": "title",
                    "mode": "serial",
                    "children": [
                        {"type": "step", "action": "todo.add_item", "params": {"list_id": "${list_id}", "title": "${title}"}}
                    ],
                },
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        data = json.loads(self.todo_path.read_text(encoding="utf-8"))
        lists = data.get("lists", {})
        # one list with two items
        self.assertTrue(any(len(v.get("items", [])) >= 2 for v in lists.values()))


if __name__ == "__main__":
    unittest.main()
