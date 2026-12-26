"""How early could a release publish if one build finished sooner?"""
import argparse
import csv
from datetime import datetime

from report import HERE, LABELS, RUNS, read_jobs, summarize

WINDOWS = "x86_64-pc-windows-msvc"
TARGETS = LABELS.keys() - {"release"}


def stamp(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def publications():
    with (HERE / "publications.csv").open() as source:
        return list(csv.DictReader(source))


def timeline(jobs, releases, target, seconds):
    """Keep start times and other durations fixed for all five builds."""
    if target not in TARGETS or type(seconds) is not int or seconds < 0:
        raise ValueError("choose a build and a nonnegative whole number of seconds")
    summarize(jobs)  # Validate the pinned six runs, including macOS and all attempts.
    published = {r["tag"]: stamp(r["published_at"]) for r in releases}
    if len(published) != len(releases) or set(published) != {t for t, _ in RUNS.values()}:
        raise ValueError("expected one publication per tag")

    results = []
    for tag, _ in RUNS.values():
        group = {j["target"]: j for j in jobs if j["tag"] == tag}
        start = min(stamp(group[t]["start"]) for t in TARGETS)

        def offset(ts):
            return int((ts - start).total_seconds())

        ends = {t: offset(stamp(group[t]["end"])) for t in TARGETS}
        last = max(ends.values())
        release = group["release"]
        if not stamp(release["start"]) <= published[tag] <= stamp(release["end"]):
            raise ValueError(f"{tag} publication outside the publish job")
        publish_start = offset(stamp(release["start"]))
        available = offset(published[tag])
        # A build cannot finish before it started, even in the hypothetical.
        before = ends[target]
        ends[target] = max(offset(stamp(group[target]["start"])), before - seconds)
        results.append({
            "tag": tag,
            "build_span": last,
            "gap": publish_start - last,
            "to_publication": available - publish_start,
            "total": available,
            "job_cut": before - ends[target],
            "earlier": last - max(ends.values()),
        })
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=sorted(TARGETS), default=WINDOWS)
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()
    try:
        rows = timeline(read_jobs(), publications(), args.target, args.seconds)
    except ValueError as error:
        parser.error(str(error))
    print("Observed seconds from first build start | Model with unchanged gap")
    print("tag               builds    gap  publish  total | job cut  earlier")
    for r in rows:
        print("{tag:16} {build_span:7} {gap:6} {to_publication:8} {total:6} |"
              " {job_cut:7} {earlier:8}".format(**r))
