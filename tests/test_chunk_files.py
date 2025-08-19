import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestChunkFiles(unittest.TestCase):
    def test_chunk(self):
        src = Path("examples/data/input.txt")
        flow = {
            "name": "chunk",
            "version": "1.0",
            "variables": {"p": str(src)},
            "steps": [
                {
                    "type": "step",
                    "action": "loop.chunk_files",
                    "params": {"paths": ["${p}"], "chunk_size": 5, "overlap": 1},
                    "assign": [{"var": "chunks", "from": "result.chunks"}],
                }
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        chunks = ctx.variables.get("chunks")
        self.assertTrue(isinstance(chunks, list) and len(chunks) >= 1)


if __name__ == "__main__":
    unittest.main()


