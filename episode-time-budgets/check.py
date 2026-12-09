"""Run one deadline-limited synthetic episode and one independent passing episode."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys


def episode(name, body, budget):
    try:
        done = subprocess.run([sys.executable, "-c", body], capture_output=True,
                              text=True, timeout=budget, check=True)
    except subprocess.TimeoutExpired:
        return name, "timeout", None
    return name, "passed", done.stdout.strip()


with ThreadPoolExecutor(max_workers=2) as pool:
    expired = pool.submit(episode, "slow", "import time; time.sleep(10)", 0.4)
    passing = pool.submit(episode, "fast", "print(7 * 6)", 4)
    assert expired.result() == ("slow", "timeout", None)
    assert passing.result() == ("fast", "passed", "42")
print("Slow episode timed out; independent passing episode still returned 42.")
