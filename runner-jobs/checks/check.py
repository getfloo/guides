"""Check one concrete Floo label set or one complete GitHub job attempt offline."""
import argparse
import json
import re
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strings(items):
    return (isinstance(items, list) and bool(items)
            and all(isinstance(s, str) and s.strip() for s in items))


def label(export, requested):
    available = export["data"]["labels"]
    require(strings(available) and all(s.startswith("floo-") for s in available),
            "expected data.labels from floo runners list --json")
    require(strings(requested) and not any("$" in s for s in requested),
            "expand the matrix and expressions first")
    asked = {s.lower() for s in requested}
    matched = asked.intersection(available)
    require(len(matched) == 1, "choose one distinct Floo label from the export")
    require(asked - matched <= {"self-hosted", "linux", "x64"},
            "remove extra labels or choose a runner that provides them")
    return matched.pop()


def positive(n):
    return type(n) is int and n > 0


def attempt(pages, run, number, sha, required):
    require(positive(run) and positive(number) and isinstance(sha, str)
            and re.fullmatch("[0-9a-f]{40}", sha), "check the run, attempt and full SHA")
    require(strings(required) and len(set(required)) == len(required),
            "list each required display name once")
    require(isinstance(pages, list) and pages, "expected a paginated jobs export")
    ids, passed = set(), {}
    total = pages[0]["total_count"]
    for page in pages:
        require(positive(page["total_count"]) and page["total_count"] == total
                and isinstance(page["jobs"], list), "check the job counts")
        for job in page["jobs"]:
            require(positive(job["id"]) and job["id"] not in ids, "duplicate or invalid job ID")
            ids.add(job["id"])
            require(positive(job["run_id"]) and job["run_id"] == run
                    and positive(job["run_attempt"]) and job["run_attempt"] == number
                    and job["head_sha"] == sha, "different run, attempt or commit")
            require(strings([job["name"]]), "missing display name")
            if job["name"] in required:
                require(job["name"] not in passed, "ambiguous required job name")
                require(job["status"] == "completed" and job["conclusion"] == "success",
                        "required job did not finish successfully")
                passed[job["name"]] = job["id"]
    require(len(ids) == total, "incomplete jobs export")
    require(set(passed) == set(required), "missing a required job in this attempt")
    return [passed[name] for name in required]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    labels = modes.add_parser("labels")
    labels.add_argument("requested", nargs="+")
    jobs = modes.add_parser("attempt")
    jobs.add_argument("run", type=int)
    jobs.add_argument("number", type=int)
    jobs.add_argument("sha")
    jobs.add_argument("required", nargs="+")
    args = parser.parse_args()
    try:
        data = json.load(sys.stdin)
        if args.mode == "labels":
            print("Label match:", label(data, args.requested))
        else:
            print("Required jobs passed in this attempt:",
                  *attempt(data, args.run, args.number, args.sha, args.required))
    except (json.JSONDecodeError, KeyError, TypeError, UnicodeError, RecursionError):
        sys.exit("Hold: malformed export")
    except ValueError as exc:
        sys.exit(f"Hold: {exc}")


if __name__ == "__main__":
    main()
