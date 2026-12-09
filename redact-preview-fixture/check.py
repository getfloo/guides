"""Produce a synthetic preview fixture while retaining relational test cases."""
users = [{"id":"one","name":"Sample source A","email":"a@example.invalid"},
         {"id":"two","name":"Sample source B","email":"b@example.invalid"}]
orders = [{"user":"one","cost_center":None}, {"user":"two","cost_center":"demo"}]
mapping = {user["id"]: f"test-{i}" for i,user in enumerate(users,1)}
fixture_users = [{"id": mapping[user["id"]], "email":f"preview-{i}@example.test"}
                 for i,user in enumerate(users,1)]
fixture_orders = [{"user": mapping[row["user"]], "cost_center":row["cost_center"]} for row in orders]
assert {order["user"] for order in fixture_orders} == {user["id"] for user in fixture_users}
assert sum(row["cost_center"] is None for row in fixture_orders) == 1
assert all("name" not in row and not row["email"].endswith(".invalid") for row in fixture_users)
print("Two synthetic joins and the legacy NULL remained; the original names and email addresses did not.")
