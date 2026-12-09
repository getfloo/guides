"""Score synthetic table-analysis answers without calling a model."""
import csv
import io

source = "region,period,cents\nwest,prior,200\neast,prior,350\nwest,current,290\neast,current,270\n"
rows = list(csv.DictReader(io.StringIO(source)))
values = {(r["region"], r["period"]): int(r["cents"]) for r in rows}

expected = {
    "current_total": sum(v for (_, period), v in values.items() if period == "current"),
    "region_with_largest_increase": max(
        {region for region, _ in values},
        key=lambda region: values[(region, "current")] - values[(region, "prior")],
    ),
    "change_for_that_region": values[("west", "current")] - values[("west", "prior")],
}
assert expected == {"current_total": 560, "region_with_largest_increase": "west",
                    "change_for_that_region": 90}


def score(predictions):
    return sum(type(predictions.get(key)) is type(value) and predictions[key] == value
               for key, value in expected.items())


assert score(expected) == 3
assert score({**expected, "change_for_that_region": "90"}) == 2
assert score({}) == 0
print("Known answer scored 3/3; a wrong unit type scored 2/3; missing answers scored 0/3.")
