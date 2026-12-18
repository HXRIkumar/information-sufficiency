"""Optional local export of the exact numerical train/test inputs for a chosen policy."""

from __future__ import annotations

import io
import json
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pandas as pd

from aura_proto.lab.data import DEFAULT_SEED
from aura_proto.lab.evidence import ACTIONS
from aura_proto.lab.runtime import prepare_csv
from aura_proto.lab.scoring import encode

INFO = """Information Sufficiency · transformed classification matrices
Keep these files private. Transformed rows may still reveal personal information.
Use train.csv to fit and test.csv to measure performance. Preserve this split.
The last field, target_id, contains integer-coded class labels. Never use it as
a feature. Labels are indexed from zero by the sorted normalized class strings.
Raw label strings and raw categorical levels are omitted. The manifest records
source column names, their order and numeric feature ranges. The ranges start at
zero and exclude the stop index. Representations were fitted on training rows only.
This demonstration uses one stratified split. Reusing the test set to pick a
model can bias its reported performance. No fitted production model is included.
"""


def build_matrices(raw: str, target: str, tasks: dict, decisions: list[dict], recipe: str) -> bytes:
    if recipe not in ("pipeline", "selective", "default", "schema", "supervised"):
        raise ValueError("Invalid recipe")
    table, fold, columns, _ = prepare_csv(raw, target, tasks)
    if [(d["column"], d["task"]) for d in decisions] != columns:
        raise ValueError("Invalid order or missing decision")
    parts = [[], []]
    blocks = []
    start = 0
    for (col, task), item in zip(columns, decisions, strict=True):
        if recipe == "selective":
            selected = item.get("screen", {}).get("action")
        elif recipe == "supervised":
            selected = item.get("inner", {}).get("action")
        elif recipe == "default":
            selected = ACTIONS[task][0]
        else:
            selected = item["after" if recipe == "pipeline" else "before"]
        if selected not in ACTIONS[task]:
            raise ValueError("Invalid recipe for column")
        tr, te = encode(table.x[col], fold, selected)
        if not np.isfinite(tr).all() or not np.isfinite(te).all() or tr.shape[1] != te.shape[1]:
            raise ValueError("Invalid numerical export")
        stop = start + tr.shape[1]
        blocks.append({"column": col, "action": selected, "start": start, "stop": stop})
        parts[0].append(tr)
        parts[1].append(te)
        start = stop
    manifest = {
        "recipe": recipe,
        "seed": DEFAULT_SEED,
        "blocks": blocks,
        "features": start,
        "fold": fold.index,
        "train_rows": len(fold.train),
        "test_rows": len(fold.test),
    }
    out = io.BytesIO()
    with ZipFile(out, "w", compression=ZIP_DEFLATED, compresslevel=5) as zf:
        for name, matrices, index in zip(
            ("train", "test"), parts, (fold.train, fold.test), strict=True
        ):
            frame = pd.DataFrame(np.hstack(matrices), columns=[f"x{i:04}" for i in range(start)])
            frame["target_id"] = table.y[list(index)]
            with zf.open(name + ".csv", "w") as file:
                frame.to_csv(file, index=False, lineterminator="\n", chunksize=100)
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
        zf.writestr("README.txt", INFO)
    return out.getvalue()
