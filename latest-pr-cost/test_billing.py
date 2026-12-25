import unittest
from billing import A, B, CHARGES, D, JOBS, reconcile


class BillingTest(unittest.TestCase):
    def test_round_each_attempt_including_failure_and_cancellation(self):
        result = reconcile(JOBS + JOBS[::-1], CHARGES)
        self.assertEqual((20 + 61 + 31 + 59) // 60, 2)
        self.assertEqual(result[A], (4, D(".024"), D(".006"), D(".018"), 1, D(".018")))
        self.assertEqual(result[B][-2:], (2, D(".009")))

    def test_latest_attempt_and_old_revision(self):
        jobs = JOBS.copy()
        jobs[1] = jobs[1]._replace(result="success")
        jobs[2] = jobs[2]._replace(result="failure")
        jobs.append(jobs[0]._replace(job_id=9, run_id=90, head="old", result="success"))
        row = CHARGES[0]._replace(quantity=2, gross_amount=D(".012"), net_amount=D(".006"))
        result = reconcile(jobs[::-1], [row] + CHARGES[1:])
        self.assertEqual(result[A][0], 5)
        self.assertEqual(result[A][-2:], (0, None))

    def test_two_green_attempts_one_revision(self):
        jobs = JOBS.copy()
        jobs[1] = jobs[1]._replace(result="success")
        self.assertEqual(reconcile(jobs, CHARGES)[A][-2], 1)

    def test_reject_mismatched_bill_and_mixed_cohorts(self):
        for field in A._fields:
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = A._replace(**{field: "unmatched"})
                reconcile(JOBS, [CHARGES[0]._replace(group=bad)] + CHARGES[1:])
        for bills in (CHARGES[:-1], CHARGES * 2, CHARGES + [CHARGES[0]._replace(net_amount=D(1))]):
            with self.assertRaises(ValueError):
                reconcile(JOBS, bills)

    def test_reject_incomplete_or_conflicting_jobs(self):
        for jobs in (JOBS[1:], JOBS[:1]+JOBS[2:], JOBS + [JOBS[0]._replace(seconds=0)],
                     JOBS + [JOBS[0]._replace(job_id=77)]):
            with self.assertRaises(ValueError):
                reconcile(jobs, CHARGES)


if __name__ == "__main__":
    unittest.main()
