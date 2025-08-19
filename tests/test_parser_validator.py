import unittest
from pathlib import Path

from doer.engine.parser import parse_flow
from doer.engine.validator import validate_flow

SIMPLE = """
<flow version="1.0" name="t">
  <variables><var name="x" value="1"/></variables>
  <steps>
    <step id="a" name="read">
      <action>files.read</action>
      <params><path>examples/data/input.txt</path></params>
      <assign var="text" from="result.text"/>
    </step>
  </steps>
</flow>
"""


class TestParserValidator(unittest.TestCase):
    def test_parse_and_validate(self):
        p = Path(".tmp_flow.xml")
        p.write_text(SIMPLE, encoding="utf-8")
        try:
            flow = parse_flow(p)
            issues = validate_flow(flow, p)
            self.assertEqual(issues, [])
        finally:
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
