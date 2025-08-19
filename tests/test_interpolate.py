import unittest

from doer.engine.interpolate import interpolate


class TestInterpolate(unittest.TestCase):
    def test_string_and_nested(self):
        vars = {"name": "World", "user": {"id": 42, "name": "Alice"}}
        self.assertEqual(interpolate("Hello ${name}", vars), "Hello World")
        self.assertEqual(interpolate("${user.name}", vars), "Alice")

    def test_dict_and_list(self):
        data = {"k": "${a}", "arr": ["${a}", "${b.0}"]}
        out = interpolate(data, {"a": "X", "b": ["Y", "Z"]})
        self.assertEqual(out["k"], "X")
        self.assertEqual(out["arr"], ["X", "Y"])


if __name__ == "__main__":
    unittest.main()
