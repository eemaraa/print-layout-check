import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO = (ROOT / "examples" / "resume.html").as_uri()


class PrintCheckTest(unittest.TestCase):
    def test_capture_and_regressions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline = root / "reference.pdf"

            def run(*args):
                return subprocess.run(
                    [sys.executable, str(ROOT / "print_layout_check.py"), *map(str, args)],
                    capture_output=True, text=True, timeout=60
                )

            result = run("capture", DEMO, baseline)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(run("capture", DEMO, baseline).returncode, 2)

            for name, expected in (("", 0), ("broken", 1), ("clipped", 1), ("extra", 1)):
                with self.subTest(variant=name):
                    artifacts = root / (name or "same")
                    result = run("check", DEMO + "?demo=" + name, baseline, "--artifacts", artifacts)
                    self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                    self.assertTrue((artifacts / "actual.pdf").exists())
                    if name in ("broken", "clipped"):
                        self.assertTrue((artifacts / "page-1-diff.png").exists())
                    if name == "extra":
                        self.assertIn("Page count: expected 1, got 2", result.stdout)
                        self.assertTrue((artifacts / "page-2-actual.png").exists())

            self.assertEqual(run("check", DEMO, baseline, "--max-changed", "nan").returncode, 2)


if __name__ == "__main__":
    unittest.main()
