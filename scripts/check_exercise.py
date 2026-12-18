"""Recheck the printed whole-pipeline results for every interactive selection.

Exercises only the packaged HTML with Chrome. Uses user-facing form controls.
"""

import argparse
import json
import math
from itertools import combinations
from pathlib import Path

from playwright.sync_api import sync_playwright


def expected(root):
    rows = {}
    for path in (root / "results/composed/batches").glob("*.json"):
        for item in json.loads(path.read_bytes())["record"]["results"]:
            if item["scope"] != "primary":
                continue
            key = item["agent"], item["source"], item["fold"], item["model"]
            if key in rows:
                raise ValueError("Duplicate batch")
            rows[key] = item
    return rows


def verify(page, root):
    records = expected(root)
    stats = {"batches": 0, "subsets": 0}
    data = json.loads((root / "results/pilot/study.json").read_bytes())["studies"]
    page.locator('[data-tab="validation"]').click()
    for agent in ("large", "small", "granite", "portable"):
        page.select_option("#agent", agent)
        for key, item in sorted(records.items()):
            if key[0] != agent:
                continue
            _, i, f, model = key
            lookup = {
                r["column"]: r
                for r in data[agent]["primary"]["rows"]
                if (r["source"], r["fold"], r["model"]) == key[1:]
            }
            rows = [lookup[c] for c in item["columns"]]
            n = len(rows)
            plans = {tuple(p["actions"]): p["balanced_accuracy"] for p in item["plans"]}
            samples = list(combinations(range(n), n // 4))
            measured = page.evaluate(
                """([id,fold,model,choices])=>{
              const set=(key,value)=>{
                const el=document.getElementById(key);
                el.value=String(value);
                el.dispatchEvent(new Event("change",{bubbles:true}));
              };
              set("try-source",id); set("try-model",model); set("try-fold",fold);
              const get=()=>Array.from(document.querySelectorAll('.try-metrics strong'),
                el=>parseFloat(el.textContent)/100);
              const read=choices.map(subset=>{
                document.getElementById('try-again').click();
                for(const pos of subset)document.querySelector('[data-pick="'+pos+'"]').click();
                return get();
              });
              document.getElementById('try-route').click();
              return [read,get()];
            }""",
                [i, f, model, samples],
            )
            scores, chosen = measured
            assert len(chosen) == 4 and chosen[0] == chosen[1]
            assert len(scores) == item["allocations"] == len(samples)
            for indices, display in zip(samples, scores, strict=True):
                actions = tuple(
                    r["summary" if j in indices else "schema"]["action"] for j, r in enumerate(rows)
                )
                target = [
                    plans[actions],
                    *[
                        item["policies"][k]["balanced_accuracy"]
                        for k in ("gain", "random", "default")
                    ],
                ]
                for got, wanted in zip(display, target, strict=True):
                    assert math.isclose(got, wanted, abs_tol=5.001e-6, rel_tol=0), (
                        key,
                        indices,
                        got,
                        wanted,
                    )
                stats["subsets"] += 1
            stats["batches"] += 1
        print(agent, "verified", stats, flush=True)
    assert stats == {"batches": 216, "subsets": 7176}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    with sync_playwright() as app:
        browser = app.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(offline=True)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto((args.root / "Information-Sufficiency.html").resolve().as_uri())
        verify(page, args.root)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
