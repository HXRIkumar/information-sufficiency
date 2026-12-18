"""Compare the entire recorded pilot after refitting from the released observations."""

import argparse
import csv
import json
import math
from pathlib import Path


def compare(a, b, path="$"):
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            raise ValueError(f"Keys disagree at {path}")
        for k in a:
            compare(a[k], b[k], path + "." + k)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            raise ValueError(f"Length mismatch at {path}")
        for i, (left, right) in enumerate(zip(a, b, strict=True)):
            compare(left, right, f"{path}[{i}]")
        return
    if (
        isinstance(a, float)
        and isinstance(b, float)
        and math.isclose(a, b, abs_tol=1e-10, rel_tol=1e-10)
    ):
        return
    if type(a) is not type(b) or a != b:
        raise ValueError(f"Mismatch at {path}: {a!r} versus {b!r}")


def check_csv(left, right):
    with (
        left.open(encoding="utf-8", newline="") as a,
        right.open(encoding="utf-8", newline="") as b,
    ):
        count = 0
        for count, (x, y) in enumerate(zip(csv.reader(a), csv.reader(b), strict=True), 1):
            for i, (u, v) in enumerate(zip(x, y, strict=True), 1):
                if u != v:
                    try:
                        compare(float(u), float(v))
                    except ValueError as err:
                        raise ValueError(f"{left.name} differs at row {count}, column {i}") from err
    return count - 1


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("regenerated", type=Path)
    args = p.parse_args()
    if args.reference.resolve() == args.regenerated.resolve():
        p.error("Use two different release directories")
    compare(
        *(
            json.loads((folder / "study.json").read_bytes())
            for folder in (args.reference, args.regenerated)
        )
    )
    print("All study records agree within numerical tolerance.")
    for name in ("actions.csv", "comparisons.csv", "effects.csv"):
        n = check_csv(args.reference / name, args.regenerated / name)
        print(f"{name}: {n:,} matching rows")
