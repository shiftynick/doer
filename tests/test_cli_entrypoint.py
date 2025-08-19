import runpy
import unittest


class TestCliEntrypoint(unittest.TestCase):
    def test_import_main(self):
        # Ensure module is importable and has main
        mod = runpy.run_module("doer.cli", run_name="__test__")
        self.assertIn("main", mod)


if __name__ == "__main__":
    unittest.main()


