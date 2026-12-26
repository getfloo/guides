"""Replay six CLI tag requests through public release. Python 3.10+, offline."""
import csv
from decimal import Decimal

from report import BUILD, HERE, PUBLISH, RATES, RUNS, read_jobs
from timing import WINDOWS, publications, stamp, timeline

# Reviewed cut workflow and job IDs for each release workflow in jobs.csv.
CUT = {
    "51727004475": ("51726974201", "159906806467"),
    "51446201242": ("51446157297", "158975735947"),
    "50861735233": ("50861665251", "156984851600"),
    "49969223459": ("49969185518", "154022948532"),
    "49896388975": ("49896322736", "153770521349"),
    "49821288413": ("49821228682", "153503864601"),
}


def handoffs():
    with (HERE / "handoff.csv").open() as source:
        return list(csv.DictReader(source))


def seconds(delta):
    return int(delta.total_seconds())


def two_slots(builds, linux):
    """At three-way overlap defer one Linux build. Hold all durations fixed."""
    observed = max(end for start, end in builds.values())
    if max(builds[t][0] for t in linux) >= min(builds[t][1] for t in linux):
        return dict.fromkeys(sorted(linux), 0)
    delays = {}
    for last in sorted(linux):
        start, end = builds[last]
        free = min(builds[t][1] for t in linux if t != last)
        new_end = free + (end - start)
        delays[last] = seconds(max(observed, new_end) - observed)
    return delays


def replay(cuts, jobs, releases):
    timeline(jobs, releases, WINDOWS, 0)  # Validate the pinned matrix and publication times.
    if len(cuts) != len(CUT) or {c["release_run"] for c in cuts} != CUT.keys():
        raise ValueError("expected one cut record per release")
    published = {p["tag"]: stamp(p["published_at"]) for p in releases}
    result = []
    for c in cuts:
        run = c["release_run"]
        tag, sha = RUNS[run]
        if (c["cut_run"], c["cut_job"]) != CUT[run] or (c["tag"], c["sha"]) != (tag, sha):
            raise ValueError("unexpected cut, tag or revision")
        if (c["attempt"], c["label"], c["result"]) != ("1", PUBLISH, "success"):
            raise ValueError("check the cut attempt, label and result")
        request, start, tagged, dispatch, created, sent, end = (
            stamp(c[k]) for k in ("requested", "start", "tagged", "dispatch_start",
                                  "created", "dispatch_end", "end"))
        if not (request <= start <= tagged <= dispatch <= created <= sent <= end and end > start):
            raise ValueError("release creation must fall inside the dispatch step")
        group = [j for j in jobs if j["run"] == run]
        builds = {j["target"]: (stamp(j["start"]), stamp(j["end"])) for j in group
                  if j["target"] != "release"}
        linux = {j["target"] for j in group if j["label"] == BUILD}
        first = min(s for s, _ in builds.values())
        if first < created or min(builds[t][0] for t in linux) < end:
            raise ValueError("check build timing and cut capacity overlap")
        delays = two_slots(builds, linux)
        duration = seconds(end - start)
        weighted = RATES[PUBLISH] * duration
        for job in group:
            if job["label"] in RATES:
                weighted += RATES[job["label"]] * seconds(stamp(job["end"]) - stamp(job["start"]))
        result.append(dict(tag=tag, wait=seconds(start-request), cut=duration,
                           overlap=seconds(end-created), before_build=seconds(first-request),
                           elapsed=seconds(published[tag]-request), credits=weighted/60,
                           delays=delays))
    return result


if __name__ == "__main__":
    rows = replay(handoffs(), read_jobs(), publications())
    print("Observed seconds from cut request | Modeled credits and delay with two Linux slots")
    print("tag              wait  cut  overlap  to build  to public  credits    added seconds")
    for r in rows:
        delays = r["delays"].values()
        print("{tag:16} {wait:4} {cut:4} {overlap:8} {before_build:9} {elapsed:10}  "
              "{credits:.6f}".format(**r), f"  {min(delays)} to {max(delays)}")
    total = sum((r["credits"] for r in rows), Decimal(0))
    print(f"{total:.6f} credits for {len(rows)} publications, {total/len(rows):.6f} each on average")
