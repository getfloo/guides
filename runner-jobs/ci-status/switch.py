"""Compare all eight ways to place three CI jobs in one private billing month."""
from argparse import ArgumentParser
from decimal import Decimal, InvalidOperation
from itertools import combinations

from status import LABELS, RATES, job_seconds, read_jobs, replay

STANDARD = Decimal("0.006")
LARGER = Decimal("0.012")
PRO = Decimal(25)


def compare(rows, batches, github_left=Decimal(18), existing_pro_left=None, standard=False,
            github_heavy_percent=100):
    if type(batches) is not int or batches < 1:
        raise ValueError("batches must be a positive integer")
    if type(github_heavy_percent) is not int or github_heavy_percent < 1:
        raise ValueError("use a positive percentage for test and coverage time")
    if not 0 <= github_left <= 18:
        raise ValueError("use 0 to 18 remaining GitHub Team dollars")
    if existing_pro_left is not None and not 0 <= existing_pro_left <= PRO:
        raise ValueError("use 0 to 25 otherwise unused Pro credits")
    outcomes = replay(rows)
    passes = batches * sum(r["result"] == "success" for r in outcomes)
    github = dict.fromkeys(LABELS, Decimal(0))
    floo = dict.fromkeys(LABELS, Decimal(0))
    for job in rows:
        seconds = job_seconds(job)
        if seconds is None:
            continue
        name = job["name"]
        rate = STANDARD if standard or name == "pr-check" else LARGER
        percent = 100 if name == "pr-check" else github_heavy_percent
        github[name] += ((seconds * percent + 5999) // 6000) * rate
        floo[name] += seconds * RATES[job["label"]]

    options = []
    for size in range(len(LABELS) + 1):
        for moved in combinations(LABELS, size):
            gross = sum(github[n] for n in LABELS if n not in moved) * batches
            overage = max(Decimal(0), gross - github_left)
            credits = sum((floo[n] for n in moved), Decimal(0)) * batches / 60
            if existing_pro_left is None:
                added = max(PRO, credits) if moved else Decimal(0)
            else:
                added = max(Decimal(0), credits - existing_pro_left)
            options.append((moved, overage, added, overage + added))
    return passes, sorted(options, key=lambda x: (x[3], len(x[0]), x[0]))


def amount(text):
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("expected a number") from exc
    if not value.is_finite():
        raise ValueError("expected a finite value")
    return value


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--batches", type=int, default=30, help="copies of 16 runs in one month")
    parser.add_argument("--github-left", type=amount, default=Decimal(18),
                        help="eligible Team compute remaining in USD")
    parser.add_argument("--existing-pro-left", type=amount,
                        help="otherwise expiring Pro credits, omit to price a new plan")
    parser.add_argument("--standard", action="store_true",
                        help="assume all GitHub jobs fit standard two-core")
    parser.add_argument("--github-heavy-percent", type=int, default=100,
                        help="GitHub test and coverage seconds as a percentage of observed times")
    args = parser.parse_args()
    try:
        passes, options = compare(read_jobs(), args.batches, args.github_left,
                                  args.existing_pro_left, args.standard, args.github_heavy_percent)
    except ValueError as err:
        parser.error(str(err))
    print(f"{passes} passing workflows. Added monthly USD, estimates only.")
    print("Jobs on Floo               GitHub     Floo    Total   USD/pass")
    for moved, github, floo, total in options:
        per_pass = f"{total / passes:.6f}" if passes else "undefined"
        print(f"{','.join(moved) or 'none':25} {github:7.2f} {floo:8.2f} {total:8.2f}   {per_pass}")
