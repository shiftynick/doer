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

SIMPLE = """
<flow version="1.0" name="t">
  <steps>
    <step id="a" name="read">
      <action>files.read</action>
      <params><path>examples/data/input.txt</path></params>
    </step>
  </steps>
</flow>
"""


def _xsd_available() -> bool:
    if not HAS_XSD or xmlschema is None:
        return False
    xsd = Path(__file__).parents[2] / "doer" / "engine" / "xml_schema" / "doerflow-v1.xsd"
    if not xsd.exists():
        return False
    try:
        xmlschema.XMLSchema(str(xsd))  # type: ignore[attr-defined]
        return True
    except Exception:
        return False


@unittest.skipUnless(_xsd_available(), "xmlschema or XSD not available")
class TestXSDStrict(unittest.TestCase):
    def test_xsd_valid(self):
        p = Path(".tmp_xsd.xml")
        p.write_text(SIMPLE, encoding="utf-8")
        try:
            flow = parse_flow(p)
            issues = validate_flow(flow, p, strict_xsd=True)
            self.assertEqual(issues, [])
        finally:
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
