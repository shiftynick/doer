import unittest
from pathlib import Path

from doer.engine.context import RunContext
from doer.engine.executor import execute_flow


class TestFilesExtra(unittest.TestCase):
    def test_copy_move_delete_mkdir(self):
        base = Path("examples/data")
        src = base / "input.txt"
        tmp_dir = base / "tmp_dir"
        dst_copy = tmp_dir / "copied.txt"
        dst_move = tmp_dir / "moved.txt"

        if dst_copy.exists():
            dst_copy.unlink()
        if dst_move.exists():
            dst_move.unlink()
        if tmp_dir.exists():
            for p in tmp_dir.glob("*"):
                try:
                    p.unlink()
                except Exception:
                    pass
            tmp_dir.rmdir()

        flow = {
            "name": "files_extra",
            "version": "1.0",
            "variables": {"src": str(src), "tmp": str(tmp_dir), "copy": str(dst_copy), "move": str(dst_move)},
            "steps": [
                {
                    "type": "step",
                    "action": "files.mkdir",
                    "params": {"path": "${tmp}", "parents": "true", "exist_ok": "true"},
                },
                {"type": "step", "action": "files.copy", "params": {"src": "${src}", "dst": "${copy}", "overwrite": "true"}},
                {
                    "type": "step",
                    "action": "files.move",
                    "params": {"src": "${copy}", "dst": "${move}", "overwrite": "true"},
                },
                {"type": "step", "action": "files.delete", "params": {"path": "${move}"}},
            ],
        }
        ctx = RunContext(variables=flow["variables"].copy(), dry_run=False, allowed_dirs=[Path.cwd()])
        execute_flow(flow, ctx)
        self.assertFalse(dst_copy.exists())
        self.assertFalse(dst_move.exists())
        self.assertTrue(tmp_dir.exists())
        # Cleanup
        tmp_dir.rmdir()


if __name__ == "__main__":
    unittest.main()
