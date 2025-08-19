import unittest
from pathlib import Path

from doer.engine.parser import parse_flow
from doer.engine.validator import validate_flow
from doer.planner.plan import plan_flow


def fake_completion(messages, model: str, temperature: float = 0.1, max_tokens: int = 1200) -> str:
    # Return a minimal valid flow using known actions
    return (
        "<flow version=\"1.0\" name=\"planned\">"
        "<steps>"
        "<step id=\"a\" name=\"read\">"
        "<action>files.read</action>"
        "<params><path>examples/data/input.txt</path></params>"
        "<assign var=\"text\" from=\"result.text\"/>"
        "</step>"
        "</steps>"
        "</flow>"
    )


class TestPlanner(unittest.TestCase):
    def test_plan_flow_with_fake_completion(self):
        xml = plan_flow("Read a file", completion_fn=fake_completion)
        p = Path(".doer/plan_test.xml")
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


