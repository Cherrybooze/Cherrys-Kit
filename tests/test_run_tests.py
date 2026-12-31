"""tools/run_tests.py: what it picks, and that a failure, a broken file or an empty one never counts as passed."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools/run_tests.py"

PASSES = '''import unittest
class A(unittest.TestCase):
    def test_one(self): pass
    @unittest.skip("not here")
    def test_two(self): pass
'''
FAILS = '''import unittest
class B(unittest.TestCase):
    def test_three(self): self.fail("this is what went wrong \\u0142")
'''


class RunTestsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def write(self, **files):
        for name, text in files.items():
            (self.folder / f"{name}.py").write_text(text, encoding="utf-8")

    def run_tool(self, *arguments):
        done = subprocess.run([sys.executable, str(TOOL), "--folder", str(self.folder), *arguments], capture_output=True, timeout=120)
        return done.returncode, done.stdout.decode("utf-8", "replace")

    def test_all_passed(self):
        self.write(test_a=PASSES, test_b=PASSES, helper=FAILS)
        code, said = self.run_tool()
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r"4 tests in 2 files, 2 skipped, in \d+ s: all passed")

    def test_a_failure_is_shown_and_counts(self):
        self.write(test_a=PASSES, test_b=FAILS)
        code, said = self.run_tool("-j", "1")
        self.assertEqual(code, 1, said)
        self.assertIn("this is what went wrong", said)
        self.assertIn("test_three", said)
        self.assertNotIn("test_one", said)
        self.assertIn("failed in test_b.py", said)

    def test_a_file_that_cannot_load_or_holds_no_test_fails(self):
        self.write(test_a="import no_such_module\n", test_b="", test_c=PASSES)
        code, said = self.run_tool()
        self.assertEqual(code, 1, said)
        self.assertIn("no_such_module", said)
        self.assertIn("failed in test_a.py, test_b.py", said)

    def test_only_the_files_asked_for(self):
        self.write(test_a=PASSES, test_b=FAILS, test_c=PASSES)
        code, said = self.run_tool("test_a.py", "test_c*")
        self.assertEqual(code, 0, said)
        self.assertIn("in 2 files", said)
        code, said = self.run_tool("test_z*")
        self.assertEqual(code, 2, said)
        self.assertIn("No test file matches test_z*", said)


if __name__ == "__main__":
    unittest.main()
