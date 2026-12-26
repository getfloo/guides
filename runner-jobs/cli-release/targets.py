"""Linux target costs and a cross-tool cache scenario. Python 3.10+, offline."""
import argparse
import csv
from decimal import Decimal
import hashlib
from pathlib import Path

from report import BUILD, HERE, RATES, read_jobs, summarize
from timing import stamp

ARM = "aarch64-unknown-linux-musl"
X64 = "x86_64-unknown-linux-musl"
MODES = {ARM: "cross", X64: "native"}
# ELF e_machine and SHA-256 from the v2026.12.25 Linux assets.
ASSETS = {
    ARM: (183, "3a5a8ae324844760addb7cadfbdd6e7ec764f0d3939a039b9402aeeb16d534e6"),
    X64: (62, "99db42ae8e1cee9c92320eaf3b9bdea17852109cb3b512012c21f4d4bd0ad9de"),
}


def inspect_asset(target, path):
    machine, digest = ASSETS[target]
    with path.open("rb") as stream:
        data = stream.read(8_000_000)
        if stream.read(1):
            raise ValueError("unexpected asset size")
    if (len(data) < 64 or data[:6] != b"\x7fELF\x02\x01"
            or int.from_bytes(data[18:20], "little") != machine):
        raise ValueError(f"expected little-endian ELF64 for {target}")
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"digest mismatch for {target}")
    return digest


def read_steps():
    with (HERE / "linux.csv").open() as source:
        return list(csv.DictReader(source))


def totals(jobs, steps):
    summarize(jobs)
    selected = {j["job"]: j for j in jobs if j["target"] in MODES}
    if len(steps) != len(selected) or {s["job"] for s in steps} != selected.keys():
        raise ValueError("supply one step record per Linux build")
    results = {t: dict(passes=0, wait=0, run=0, tool=0, build=0) for t in MODES}
    for s in steps:
        j = selected[s["job"]]
        target = j["target"]
        if s["mode"] != MODES[target]:
            raise ValueError("wrong build mode")
        times = [stamp(s["created"]), stamp(j["start"])]
        for k in ("rust", "tool", "build", "upload"):
            times.extend([stamp(s[k + "_start"]), stamp(s[k + "_end"])])
        times.append(stamp(j["end"]))
        if times != sorted(times):
            raise ValueError("steps overlap or fall outside job")
        row = results[target]
        row["passes"] += 1
        row["wait"] += int((times[1] - times[0]).total_seconds())
        row["run"] += int((times[-1] - times[1]).total_seconds())
        for k in ("tool", "build"):
            row[k] += int((stamp(s[k + "_end"]) - stamp(s[k + "_start"])).total_seconds())
    return results


def per_pass(seconds, passes):
    return Decimal(seconds) * RATES[BUILD] / (60 * passes)


def scenario(arm, overhead, extra):
    if any(type(n) is not int or n < 0 for n in (overhead, extra)):
        raise ValueError("expected nonnegative whole seconds")
    return arm["run"] - arm["tool"] + overhead * arm["passes"] + extra


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overhead", type=int, default=20, help="cache overhead per hit in seconds")
    parser.add_argument("--extra", type=int, default=0, help="total additional failed job seconds")
    parser.add_argument("--assets", type=Path, help="directory with both v2026.12.25 Linux files")
    args = parser.parse_args()
    try:
        rows = totals(read_jobs(), read_steps())
        arm = rows[ARM]
        modeled = scenario(arm, args.overhead, args.extra)
        if args.assets:
            for target in MODES:
                print(target, inspect_asset(target, args.assets / ("floo-" + target)))
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print("Observed seconds by target | modeled credits per successful build")
    for target, row in rows.items():
        print(target, row, f"{per_pass(row['run'], row['passes']):.6f}")
    print(f"All ARM tool restores hit: {modeled} job seconds, "
          f"{arm['run'] - modeled:+d} seconds saved, {per_pass(modeled, arm['passes']):.6f} credits/pass")
