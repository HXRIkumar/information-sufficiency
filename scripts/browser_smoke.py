import argparse
import csv
import io
import json
import zipfile
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

args = argparse.ArgumentParser(description="Headless offline or live workbench checks")
args.add_argument("url", nargs="?", default="http://127.0.0.1:8765/")
args.add_argument("--screens", type=Path)
args.add_argument("--channel", default="chrome")
opts = args.parse_args()
pfx = opts.screens
if pfx:
    pfx.mkdir(exist_ok=True, parents=True)
url = opts.url
if url.endswith(".html") and not url.startswith("file:"):
    url = Path(url).resolve().as_uri()
parsed = urlparse(url)
if not (
    (parsed.scheme == "http" and parsed.hostname == "127.0.0.1")
    or (parsed.scheme == "file" and not parsed.netloc)
):
    raise SystemExit("Use a local study HTML file or loopback server.")
error = []


def test(b, w):
    page = b.new_page(viewport={"width": w, "height": 925}, accept_downloads=True)
    page.on("pageerror", lambda er: error.append(str(er)))
    page.on(
        "console",
        lambda a: (
            error.append(a.text)
            if a.type == "error" and "400 (Bad Request)" not in a.text
            else None
        ),
    )
    page.on(
        "request",
        lambda r: (
            error.append(r.url[:100])
            if not r.url.startswith(("file://", "blob:", "http://127.0.0.1:", "data:"))
            else None
        ),
    )
    page.set_default_timeout(18000)
    page.goto(url)

    def shot(name):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), (w, name)
        if pfx and w in [390, 1380]:
            page.screenshot(path=pfx / f"{w}_{name}.png", full_page=True)

    page.wait_for_selector("#finding .big")
    shot("home")
    print(w, page.inner_text("#finding"), flush=True)
    for engine in page.locator("#agent option").evaluate_all("(els)=>els.map(el=>el.value)"):
        page.select_option("#agent", engine)
        for scope in ["primary", "extended"]:
            page.select_option("#scope", scope)
            for i in range(5):
                page.click(f'[data-budget="{i}"]')
                assert page.locator("#policyrows tr").count() == 10
                assert page.evaluate(
                    "study().rows.filter(picked).length===point().policies.gain.inspections"
                )
                assert "NaN" not in page.inner_text("#results")
    page.click('[data-budget="2"]')
    page.click('[data-tab="trace"]')
    shot("trace")
    page.click("#next")
    page.click("#prev")
    page.locator('tr[data-i="2"] button').click()
    assert (
        page.locator('tr[data-i="2"] button').inner_text()
        == page.locator("#detail h2").inner_text()
    )
    page.fill("#search", "xyz-nothing-like-this")
    assert "No matching" in page.inner_text("#caselist")
    page.click("#reset")
    page.select_option("#filter", "inspected")
    page.select_option("#downstream", "hgb")
    rows = page.evaluate("filtered().length")
    assert rows > 1
    with page.expect_download() as download:
        page.click("#export")
    assert len(list(csv.reader(io.StringIO(download.value.path().read_text())))) == rows + 1
    page.click('[data-tab="validation"]')
    assert "fallback" in page.inner_text("#validation")
    shot("validation")
    page.select_option("#agent", "large")
    page.select_option("#scope", "primary")
    assert "24 of 54" in page.inner_text("#validation")
    assert "NaN" not in page.inner_text("#validation")
    assert "Would one more flag help?" in page.inner_text("#validation")
    assert "2,466" in page.inner_text("#validation")
    assert "33 of 384" in page.inner_text("#compat-openml")
    page.locator("#compat-openml summary").first.click()
    assert "1.299" in page.inner_text("#compat-openml")
    if pfx and w in [390, 1380]:
        page.locator("#compat-openml").screenshot(path=pfx / f"{w}_sufficiency.png")
    for index, misses in enumerate([59, 55, 33, 17]):
        page.select_option("#tolerance-openml", str(index))
        assert f"{misses} of 384" in page.inner_text("#compat-openml")
    assert page.locator(".try-card").count() == 6
    assert "V11" not in page.inner_text("#try-options")
    assert "look identical" in page.inner_text("#try-help")
    page.locator(".try-card").first.click()
    assert "V11" in page.inner_text("#try-options")
    assert page.locator(".try-metrics strong").count() == 4
    assert "NaN" not in page.inner_text("#exercise")
    assert page.locator(".try-metrics strong").first.evaluate(
        "(e)=>getComputedStyle(e).color !== getComputedStyle(e.parentElement).backgroundColor"
    )
    if pfx and w in [390, 1380]:
        page.locator("#exercise").screenshot(path=pfx / f"{w}_exercise.png")
    page.click("#try-again")
    assert not page.inner_text("#try-answer")
    page.select_option("#try-source", "27")
    page.select_option("#try-fold", "2")
    page.select_option("#try-model", "hgb")
    page.locator(".try-card").first.click()
    assert not page.inner_text("#try-answer")
    page.click("#try-route")
    scores = page.locator(".try-metrics strong").all_inner_texts()
    assert len(scores) == 4 and scores[0] == scores[1]
    page.select_option("#scope", "extended")
    assert not page.locator("#exercise .try-card").count()
    page.select_option("#scope", "primary")
    page.click("#external-nav")
    assert "19,557" in page.inner_text("#external")
    assert page.locator("#external-register tr").count() == 12
    assert not page.locator("#scope").is_visible()
    shot("external")
    for model in ("small", "granite", "portable", "large"):
        page.select_option("#agent", model)
        for endpoint in ("whole", "single"):
            page.select_option("#endpoint", endpoint)
            for option in (
                ("random", "default", "flag") if model != "portable" else ("random", "default")
            ):
                page.select_option("#comparison", option)
                assert page.locator("#external-chart .barRow").count() == 12
                assert "NaN" not in page.inner_text("#external")
                assert "undefined" not in page.inner_text("#external")
                assert page.locator("#external-policies tr").count() == (
                    9 if model == "portable" else 10
                )
    page.select_option("#comparison", "random")
    assert "+0.0102" in page.inner_text("#external-finding")
    assert "2,772" in page.inner_text("#external-references")
    for index, misses in enumerate([63, 54, 35, 15]):
        page.select_option("#tolerance-uci", str(index))
        assert f"{misses} of 426" in page.inner_text("#compat-uci")
        assert ("See an example" in page.inner_text("#compat-uci")) == (index != 3)
    assert "-0.0085" in page.inner_text("#external-references")
    page.locator("#external-register summary").last.click()
    with page.expect_download() as effects:
        page.click("#save-holdout")
    values = list(csv.DictReader(io.StringIO(effects.value.path().read_text())))
    assert len(values) == 12 and {r["agent"] for r in values} == {"large"}
    assert {r["endpoint"] for r in values} == {"single"}
    page.click('[data-tab="methods"]')
    assert page.locator("#register tr").count() == 30
    shot("methods")
    page.click('[data-tab="csv"]')
    if url.startswith("file:"):
        assert page.locator("#offline button").is_visible()
        assert page.locator("#demo-select option").count() == 3
        page.select_option("#demo-select", "phishing")
        assert "7 of 30" in page.inner_text("#outcome")
        page.locator(".feature-list summary").first.click()
        assert "With fallback" in page.inner_text("#outcome")
        assert page.locator("#outcome .split-detail").count() == 1
        shot("offline")
        page.click("#offline button")
        assert page.locator("#finding").is_visible()
    else:
        page.click("#penguins")
        expect(page.locator("#target")).to_have_value("species")
        page.click("#exports summary")
        page.select_option("#matrices", "selective")
        page.click("#run")
        page.wait_for_selector("#save-matrices", timeout=20000)
        assert "1 of 7" in page.inner_text("#outcome")
        with page.expect_download() as zip_download:
            page.click("#save-matrices")
        with zipfile.ZipFile(zip_download.value.path()) as data:
            manifest = json.loads(data.read("manifest.json"))
            assert (
                manifest["recipe"] == "selective"
                and manifest["train_rows"] + manifest["test_rows"] == 344
            )
        page.locator("#outcome .split-detail summary").click()
        assert "Identical inputs across split" in page.inner_text("#outcome")
        page.select_option("#matrices", "supervised")
        expect(page.locator("#cv-search")).to_be_checked()
        page.click("#run")
        page.wait_for_selector("#save-matrices", timeout=30000)
        assert "45 extra classifier fits" in page.inner_text("#outcome")
        page.locator(".feature-list summary").first.click()
        assert "Inner validation means" in page.inner_text("#outcome")
        with page.expect_download() as search_file:
            page.click("#save-matrices")
        with zipfile.ZipFile(search_file.value.path()) as z:
            assert json.loads(z.read("manifest.json"))["recipe"] == "supervised"
        shot("search")
        page.uncheck("#cv-search")
        expect(page.locator("#matrices")).to_have_value("")
        page.select_option("#spend", "positive")
        page.select_option("#matrices", "")
        page.click("#run")
        page.wait_for_selector("#save-json", timeout=30000)
        assert "Slots left unused" in page.inner_text("#outcome")
        page.select_option("#spend", "fixed")
        page.click("#clear-file")
        assert page.locator("#target").input_value() == ""
        page.click("#phishing")
        expect(page.locator("#target")).to_have_value("Result")
        assert page.locator("#fields select").evaluate_all(
            "els=>els.every(e=>e.value==='encoding')"
        )
        page.click("#run")
        page.wait_for_selector("#save-json", timeout=30000)
        assert "7 of 30" in page.inner_text("#outcome")
        page.locator(".feature-list summary").first.click()
        assert "With fallback" in page.inner_text("#outcome")
        shot("phishing")
        page.click("#example")
        expect(page.locator("#target")).to_have_value("class")
        shot("csv")
        page.click("#run")
        page.wait_for_selector("#save-json", timeout=20000)
        shot("wine")
        print(page.inner_text("#outcome")[:280], flush=True)
        with page.expect_download() as res:
            page.click("#save-json")
        out = json.loads(res.value.path().read_text())
        assert (
            out["inspections"] == 3
            and len(out["decisions"]) == 13
            and out["n_train"] + out["n_test"] == 178
        )
        for cap in ["0", "1"]:
            page.select_option("#capacity", cap)
            page.select_option("#classifier", "hgb")
            page.click("#run")
            page.wait_for_selector("#save-json")
            assert ("0 of 13" if cap == "0" else "13 of 13") in page.inner_text("#outcome")
        page.set_input_files(
            "#file",
            {"name": "demo.csv", "mimeType": "text/csv", "buffer": b"col,col,target\n1,2,0"},
        )
        page.wait_for_selector("#form-error:not(:empty)")
        raw = 'serial,"a, b",<demo>,target\n' + "".join(
            f"{i},{i / 2},s{i % 3},{i % 2}\n" for i in range(120)
        )
        page.set_input_files(
            "#file", {"name": "sample.csv", "mimeType": "text/csv", "buffer": raw.encode()}
        )
        expect(page.locator("#target")).to_have_value("target")
        page.click("#mapping summary")
        page.select_option('[data-col="serial"]', "ignore")
        page.click("#run")
        page.wait_for_selector("#save-json")
        assert "<demo>" in page.inner_text("#outcome") and "serial" not in page.inner_text(
            "#outcome"
        )
        assert not page.locator("#outcome demo").count()
        alias = "amount,encoded,label\n" + "".join(
            f"{i / 9},value-{i % 3},class-{i % 3}\n" for i in range(120)
        )
        page.set_input_files(
            "#file", {"name": "proxy.csv", "mimeType": "text/csv", "buffer": alias.encode()}
        )
        expect(page.locator("#target")).to_have_value("label")
        page.click("#run")
        expect(page.locator("#form-error")).to_contain_text("column 2")
        assert "value-" not in page.inner_text("#form-error")
    page.close()


with sync_playwright() as p:
    b = p.chromium.launch(channel=opts.channel, headless=True)
    for w in [1380, 390, 1024, 768, 320]:
        try:
            test(b, w)
        except Exception:
            print("page issues", error, flush=True)
            print(b.contexts[-1].pages[-1].locator("body").inner_text()[-1000:])
            raise
    b.close()
assert not error, error
print("Browser checks passed at five viewport sizes.")
