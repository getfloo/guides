"""Share only a report with an invited synthetic customer."""
roles = {"staff-a": "operator", "customer-a": "customer", "customer-b": "customer"}
grants = {("customer-a", "report-1")}
reports = {"report-1": "synthetic public-to-recipient summary",
           "report-2": "synthetic not shared"}


def report(user, item):
    if roles.get(user) == "operator" or (user, item) in grants:
        return reports.get(item)
    return None


def operator_console(user):
    return roles.get(user) == "operator"


assert report("customer-a", "report-1") == reports["report-1"]
assert report("customer-a", "report-2") is None
assert report("customer-b", "report-1") is None
assert not operator_console("customer-a")
assert operator_console("staff-a")
print("Invited customer read one report only and could not enter the operator area.")
