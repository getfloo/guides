"""Estimate a two-service workload against synthetic rate cards."""
from decimal import Decimal as D

workload = {"api_cpu_hours": D("100"), "api_mem_gib_hours": D("200"),
            "worker_cpu_hours": D("50"), "worker_mem_gib_hours": D("100"),
            "egress_gib": D("10"), "build_minutes": D("40")}
profiles = {
    "syntheticA": {"minimum": D("10"), "rate": tuple(map(D, (".05",".02",".04",".01",".12",".005")))},
    "syntheticB": {"minimum": D("22"), "rate": tuple(map(D, (".04",".015",".03",".012",".08",".003")))},
}


def estimate(profile, usage):
    metered = sum((amount * rate for amount, rate in zip(usage.values(), profile["rate"])), D(0))
    return metered, max(profile["minimum"], metered)


cards = {key: estimate(profile, workload) for key, profile in profiles.items()}
assert cards == {"syntheticA": (D("13.40"), D("13.40")), "syntheticB": (D("10.62"), D("22"))}
heavy_worker = {**workload, "worker_cpu_hours": D("1500")}
larger = {key: estimate(profile, heavy_worker)[1] for key, profile in profiles.items()}
assert larger["syntheticB"] < larger["syntheticA"]
print("Base estimate A=13.40, B=22.00; increasing worker hours flips the cheaper profile.")
