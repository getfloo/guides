"""Rebuild the same C++ sources twice and price a separate pair of billed durations."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import os
from pathlib import Path
import subprocess
import tempfile
import time

UNITS = 12
ROWS = 256


def sources(root):
    """Generate 12 small price tables, one translation unit per catalog."""
    files = []
    for catalog in range(UNITS):
        source = root / f"catalog{catalog}.cpp"
        source.write_text(f"""#include <array>
template<int n> constexpr int price() {{
    return (n * 17 + {catalog} * 37) % 997;
}}
int catalog{catalog}(unsigned row) {{
    static constexpr std::array<int, {ROWS}> prices = {{
        {", ".join(f"price<{row}>()" for row in range(ROWS))}
    }};
    return prices.at(row);
}}
""")
        files.append(source)
    main = root / "report.cpp"
    declarations = "".join(f"int catalog{i}(unsigned);\n" for i in range(UNITS))
    calls = ", ".join(f"catalog{i}" for i in range(UNITS))
    main.write_text(f"""#include <cstdio>
{declarations}
int main() {{
    int (*tables[])(unsigned) = {{{calls}}};
    for (auto table : tables)
        for (unsigned i = 0; i < {ROWS}; ++i)
            std::printf("%d\\n", table(i));
}}
""")
    return [*files, main]


def build(compiler, files, out, parallel):
    out.mkdir()

    def compile_one(source):
        obj = out / (source.stem + ".o")
        subprocess.run([compiler, "-std=c++17", "-O2", "-c", source, "-o", obj], check=True)
        return obj

    start = time.monotonic()
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        objects = list(pool.map(compile_one, files))
    binary = out / "report"
    subprocess.run([compiler, *objects, "-o", binary], check=True)
    actual = subprocess.check_output([binary], text=True).splitlines()
    seconds = time.monotonic() - start
    expected = [str((i * 17 + c * 37) % 997) for c in range(UNITS) for i in range(ROWS)]
    if actual != expected:
        raise RuntimeError("catalog results differ")
    print(f"{parallel} compile slots: {len(actual)} prices checked in {seconds:.3f}s locally")


def price(seconds, rate):
    if seconds <= 0:
        raise ValueError("billed seconds must be positive")
    return Decimal(seconds) * Decimal(rate) / 60


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--billed-seconds", nargs=2, type=int, default=[300, 187],
                        metavar=("TWO_CPU", "FOUR_CPU"), help="model two passing jobs")
    two, four = parser.parse_args().billed_seconds
    small, large = price(two, "0.0025"), price(four, "0.004")
    compiler = os.environ.get("CXX", "c++")
    print(subprocess.check_output([compiler, "--version"], text=True).splitlines()[0])
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        files = sources(root)
        for slots in (2, 4):
            build(compiler, files, root / str(slots), slots)
    print(f"Model only: 2 vCPU {two}s = {small:.7f}, 4 vCPU {four}s = {large:.7f} credits")
    print("Lower charge:", "tie" if small == large else "2 vCPU" if small < large else "4 vCPU")


if __name__ == "__main__":
    main()
