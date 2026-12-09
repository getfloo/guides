"""Verify a synthetic lot release checklist and a scoped, auditable override."""
REQUIRED = {"label_review", "count_review"}


def decision(checks, override=None):
    issues = {name for name in REQUIRED if checks.get(name) != "pass"}
    if not issues:
        return "release", ()
    if (override and override["role"] == "quality_lead" and override["note"].strip()
            and issues <= set(override["accepted_checks"])
            and not any(checks.get(name) == "fail" for name in issues)):
        return "override", tuple(sorted(issues))
    return "block", tuple(sorted(issues))


assert decision({"label_review": "pass", "count_review": "pass"}) == ("release", ())
assert decision({"label_review": "fail", "count_review": "pass"}) == ("block", ("label_review",))
missing = {"label_review": "pass"}
override = {"role": "quality_lead", "note": "Synthetic evidence reviewed separately",
            "accepted_checks": ["count_review"]}
assert decision(missing) == ("block", ("count_review",))
assert decision(missing, {**override, "role": "operator"}) == ("block", ("count_review",))
assert decision(missing, override) == ("override", ("count_review",))
assert decision({"label_review": "pass", "count_review": "fail"}, override)[0] == "block"
print("Pass released; missing blocked except for audited authorized override; fail always blocked.")
