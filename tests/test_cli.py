import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from deal_scorer.cli import main
from deal_scorer.data import SCENARIOS, read_history, synthetic_history

EXAMPLE = Path(__file__).parent.parent / "examples" / "prices.csv"


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def score_text(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "prices.csv"
            path.write_text(text, encoding="utf-8")
            return run("score", path)

    def test_example_file_matches_the_generator(self):
        code, out, _ = run("sample")
        self.assertEqual(code, 0)
        self.assertEqual(out, EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(read_history(io.StringIO(out)), synthetic_history())

    def test_scores_the_example_file(self):
        code, out, _ = run("score", EXAMPLE, "--json")
        self.assertEqual(code, 0)
        labels = {row["product"]: row["label"] for row in json.loads(out)}
        self.assertEqual(labels, {k: v.value for k, v in SCENARIOS.items()})

    def test_table_has_a_line_per_product(self):
        _, out, _ = run("score", EXAMPLE)
        self.assertEqual(len(out.splitlines()), len(SCENARIOS) + 1)

    def test_bad_input_is_reported_with_its_line(self):
        head = "product,date,price\n"
        cases = {
            "product,price\na,1\n": "missing column(s): date",
            head: "no price rows",
            head + "a,2025-01-01,free\n": "line 2",
            head + "a,2025-01-01,0\n": "positive number",
            head + "a,2025-01-01,nan\n": "positive number",
            head + "a,01/02/2025,5\n": "line 2",
            head + "a,2025-01-01\n": "line 2",
            head + ",2025-01-01,5\n": "product is empty",
            head + "a,2025-01-01,5\na,2025-01-01,6\n": "line 3: second price",
        }
        for text, message in cases.items():
            with self.subTest(text=text):
                code, out, err = self.score_text(text)
                self.assertEqual((code, out), (2, ""))
                self.assertIn(message, err)

    def test_missing_file_is_reported(self):
        code, _, err = run("score", "no-such-file.csv")
        self.assertEqual(code, 2)
        self.assertIn("no-such-file.csv", err)


if __name__ == "__main__":
    unittest.main()
