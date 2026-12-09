import sys
from urllib.error import URLError
from urllib.request import urlopen

host, expected = sys.argv[1:]
try:
    with urlopen(f"http://{host}:8080",timeout=1) as response:
        actual = response.read().decode()
except (URLError, TimeoutError):
    actual = "unreachable"
assert actual == expected
print(actual)
