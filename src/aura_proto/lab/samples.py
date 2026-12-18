"""Verified, prepackaged demonstration tables with explicit task hints."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path

from sklearn.datasets import load_wine

FILES = {
    "penguins": (
        "f2d6493fc64ad958edbabd55eb0fc989af2c5a0458a2c79ccffe7985606feb60",
        "species",
        "Palmer penguins",
    ),
    "phishing": (
        "74c40d69daaadb2d7c4a5c9e99f5a8e6d907de967e91a1c9c5b3aa33dbf63172",
        "Result",
        "Phishing indicators • UCI",
    ),
}


def sample(name: str) -> dict:
    if name == "wine":
        wine = load_wine(as_frame=True)
        frame = wine.data.copy()
        frame["class"] = wine.target
        return {
            "raw": frame.to_csv(index=False, lineterminator="\n"),
            "target": "class",
            "source": "Wine • UCI",
            "tasks": {},
        }
    if name not in FILES:
        raise ValueError("Unknown example")
    sha, target, title = FILES[name]
    blob = (Path(__file__).with_name("examples") / f"{name}.csv").read_bytes()
    if hashlib.sha256(blob).hexdigest() != sha:
        raise ValueError("Example data checksum mismatch")
    raw = blob.decode("utf-8")
    tasks = {}
    if name == "phishing":
        tasks = {k: "encoding" for k in next(csv.reader(raw.splitlines())) if k != target}
    return {"raw": raw, "target": target, "source": title, "tasks": tasks}
