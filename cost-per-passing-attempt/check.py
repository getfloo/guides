"""Compute cost per successful task without dropping failed or repeated attempts."""
from decimal import Decimal as D

attempts = [("task-1","timeout",D("0.09")),("task-1","passed",D("0.11")),
            ("task-2","passed",D("0.10")),("task-2","passed",D("0.12")),
            ("task-3","failed",D("0.08"))]
passing = {task for task,state,_ in attempts if state == "passed"}
total = sum(amount for _,_,amount in attempts)
assert len(attempts) == 5 and len(passing) == 2
assert total == D("0.50")
assert total / len(passing) == D("0.25")
print("Synthetic costs: 0.50 across five attempts, two unique passes, 0.25 per pass.")
