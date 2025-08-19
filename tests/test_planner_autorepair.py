import unittest
from pathlib import Path

from doer.engine.parser import parse_flow
from doer.engine.validator import validate_flow
from doer.planner.plan import plan_flow


class FlakyCompletion:
    def __init__(self):
        self.calls = 0

    def __call__(self, messages, model: str, temperature: float = 0.1, max_tokens: int = 1200) -> str:
        self.calls += 1
        if self.calls == 1:
            # Invalid: missing <action>
            return "<flow version=\"1.0\" name=\"bad\"><steps><step id=\"a\" name=\"x\"></step></steps></flow>"
        # Valid on second attempt
        return (
            "<flow version=\"1.0\" name=\"good\">"
            "<steps>"
            "<step id=\"a\" name=\"read\">"
            "<action>files.read</action>"
            "<params><path>examples/data/input.txt</path></params>"
            "</step>"
            "</steps>"
            "</flow>"
        )


class TestPlannerAutoRepair(unittest.TestCase):
    def test_autorepair(self):
        fake = FlakyCompletion()
        xml = plan_flow("fix invalid then valid", completion_fn=fake, attempts=2)
        self.assertIn("good", xml)
        # validate final xml
        p = Path(".doer/plan_test2.xml")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(xml, encoding="utf-8")
        try:
            flow = parse_flow(p)
            issues = validate_flow(flow, p)
            self.assertEqual(issues, [])
        finally:
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()


