import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestLLMDryRun(unittest.TestCase):
    def test_llm_generate_dry_run(self):
        flow = {
            "name": "llm",
            "version": "1.0",
            "variables": {},
            "steps": [
                {
                    "type": "step",
                    "action": "llm.generate",
                    "params": {"model": "openai/gpt-4o-mini", "prompt": "Hello"},
                    "assign": [{"var": "t", "from": "result.text"}],
                }
            ],
        }
        ctx = RunContext(variables={}, dry_run=True, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertIn("t", ctx.variables)
        self.assertTrue(str(ctx.variables["t"]).startswith("[dry-run]"))


if __name__ == "__main__":
    unittest.main()
