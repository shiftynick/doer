import unittest
from pathlib import Path

try:
    import xmlschema  # type: ignore
    HAS_XSD = True
except Exception:
    xmlschema = None  # type: ignore
    HAS_XSD = False

from doer.engine.parser import parse_flow
from doer.engine.validator import validate_flow

SWITCH_XML = """
<flow version="1.0" name="sw">
  <variables><var name="mode" value="a"/></variables>
  <steps>
    <switch expr="${mode}">
      <case value="a">
        <step id="one" name="w1">
          <action>files.write</action>
          <params><path>examples/data/switch_xsd.txt</path><text>A</text><create_parents>true</create_parents></params>
        </step>
      </case>
      <default>
        <step id="two" name="w2">
          <action>files.write</action>
          <params><path>examples/data/switch_xsd.txt</path><text>B</text><create_parents>true</create_parents></params>
        </step>
      </default>
    </switch>
  </steps>
</flow>
"""


@unittest.skipUnless(HAS_XSD, "xmlschema not available")
class TestXSDSwitch(unittest.TestCase):
    def test_switch_validates(self):
        p = Path(".tmp_switch.xml")
        p.write_text(SWITCH_XML, encoding="utf-8")
        try:
            flow = parse_flow(p)
            issues = validate_flow(flow, p, strict_xsd=True)
            self.assertEqual(issues, [])
        finally:
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
