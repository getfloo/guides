# Move an exported app's report to a scheduled job

Run `python3 bolt-scheduled-export/check.py` from the repo root with Python 3.11+. The synthetic cron-shaped config launches the local export command and verifies one CSV row and its hash. No real Bolt project or hosted schedule is tested.
