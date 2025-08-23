import unittest
from pathlib import Path

from doer.engine.parser import parse_flow
from doer.engine.validator import validate_flow
from doer.planner.plan import plan_flow


class FixedCompletion:
    def __init__(self, xml: str):
        self.xml = xml

    def __call__(self, messages, model: str, temperature: float = 0.1, max_tokens: int = 1200) -> str:
        return self.xml


class TestPlannerGoldens(unittest.TestCase):
    def test_golden_simple_copy(self):
        golden_path = Path("tests/goldens/golden_simple_copy.xml")
        xml_golden = golden_path.read_text(encoding="utf-8").strip()

        # Plan flow using a fixed completion to simulate stable planner output
        fake = FixedCompletion(xml_golden)
        xml = plan_flow(
            "copy a file an input file to an output file with input and output variables for the files",
            completion_fn=fake,
            attempts=1,
        )
        self.assertEqual(xml.strip(), xml_golden)

        # Validate the XML parses and has no issues
        p = Path(".doer/golden_check.xml")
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
