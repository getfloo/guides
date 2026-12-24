import io
import unittest
from decimal import Decimal
from pathlib import Path

from commits import summarize


SAMPLE = Path(__file__).with_name("commits.csv").read_text()


def report(text):
    return list(summarize(io.StringIO(text), ["node", "postgres"]))


class CommitCosts(unittest.TestCase):
    def test_failed_cancelled_and_repeat_attempts_count_towards_cost(self):
        self.assertEqual(report(SAMPLE), [
            ("A", 2, 1, "USD", Decimal("0.14"), Decimal("0.14")),
            ("B", 2, 2, "USD", Decimal("0.18"), Decimal("0.09")),
        ])

    def test_order_does_not_matter(self):
        header, *rows = SAMPLE.splitlines()
        self.assertEqual(report("\n".join([header] + rows[::-1])), report(SAMPLE))

    def test_no_cross_run_stitching(self):
        header = SAMPLE.splitlines()[0]
        result = report(header + """
A,abc,1,1,node,success,0.02,USD
A,abc,1,1,postgres,failure,0.01,USD
A,abc,2,1,node,failure,0.02,USD
A,abc,2,1,postgres,success,0.01,USD
""")
        self.assertEqual(result, [("A", 1, 0, "USD", Decimal("0.06"), None)])

    def test_first_green_survives_a_later_failure(self):
        later = SAMPLE + "\nB,abc,20,2,node,failure,0.02,USD"
        self.assertEqual(report(later)[1][-1], Decimal("0.10"))

    def test_reject_incomparable_or_incomplete_attempts(self):
        for invalid in (
            SAMPLE + "\n" + SAMPLE.splitlines()[1],
            SAMPLE.replace("B,def", "B,other"),
            SAMPLE.replace("0.04,USD", "0.04,credits"),
            SAMPLE.replace("0.02", "NaN"),
            SAMPLE.replace("0.02", "-0.01"),
            SAMPLE.replace("10,3", "10,4"),
            SAMPLE.replace("10,1,node", "10,2,node"),
            SAMPLE.replace("cancelled", "queued"),
        ):
            with self.subTest(text=invalid), self.assertRaises(ValueError):
                report(invalid)


if __name__ == "__main__":
    unittest.main()
