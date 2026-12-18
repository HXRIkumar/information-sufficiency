"""Independently verify the published fold census against the local OpenML cache."""

from pathlib import Path

import numpy as np
import pandas as pd

from aura_proto.lab.data import catalog, digest, folds, read_table
from aura_proto.lab.experiment import read


def census(cache: Path, raw: Path):
    observed = []
    for source, spec in catalog().items():
        t = read_table(spec, cache)
        scores = read(raw / "scores" / f"{source}.json")
        hashes = pd.util.hash_pandas_object(t.x, index=False).to_numpy()
        seen = []
        for f in folds(t.x, t.y):
            tr, te = list(f.train), list(f.test)
            overlap = np.intersect1d(hashes[tr], hashes[te]).size
            train_counts = np.bincount(t.y[tr], minlength=len(np.unique(t.y)))
            test_counts = np.bincount(t.y[te], minlength=len(train_counts))
            fold_info = scores["folds"][f.index]
            if (
                overlap
                or not min(train_counts)
                or not min(test_counts)
                or fold_info["test_digest"] != digest(str(f.test))
            ):
                raise ValueError(f"Invalid split for {source}, fold {f.index}")
            seen.extend(te)
            observed.append(
                {
                    "openml_id": source,
                    "group": spec.group,
                    "partition": spec.partition,
                    "fold_zero_based": f.index,
                    "train": len(tr),
                    "test": len(te),
                    "n_classes": len(train_counts),
                    "least_train": int(min(train_counts)),
                    "least_test": int(min(test_counts)),
                    "shared_exact_inputs": int(overlap),
                    "duplicate_input_rows": len(t.x) - len(np.unique(hashes)),
                    "training_constant_inputs": int(sum(t.x.iloc[tr].nunique(dropna=False) < 2)),
                    "source_sha256": spec.sha256,
                }
            )
        if sorted(seen) != list(range(len(t.x))):
            raise ValueError(f"Incomplete out-of-fold rows for {source}")
    return pd.DataFrame.from_records(observed)


if __name__ == "__main__":
    result = census(Path(".aura-data"), Path("results/records"))
    pd.testing.assert_frame_equal(result, pd.read_csv("results/split_checks.csv"))
    print(f"Reproduced {len(result)} splits and {result.test.sum():,} out-of-fold rows.")
