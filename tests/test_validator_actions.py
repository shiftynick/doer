import unittest

from doer.engine.validator import validate_flow


class TestValidatorActions(unittest.TestCase):
    def test_unknown_action(self):
        flow = {"name": "t", "version": "1.0", "steps": [{"type": "step", "action": "nope", "params": {}}]}
        issues = validate_flow(flow)
        self.assertTrue(any("unknown action" in i for i in issues))

    def test_missing_param(self):
        flow = {"name": "t", "version": "1.0", "steps": [{"type": "step", "action": "files.read", "params": {}}]}
        issues = validate_flow(flow)
        self.assertTrue(any("missing required" in i for i in issues))


if __name__ == "__main__":
    unittest.main()
