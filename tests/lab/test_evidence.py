import json

import pandas as pd

from aura_proto.lab.evidence import Request, describe


def test_profile_never_contains_labels_rows_or_untrusted_text():
    cases = pd.DataFrame(
        {
            "untrusted_secret": ["john.private", "john.private", "rare.sensitive", None] * 20,
            "label": [1, 0, 1, 0] * 20,
        }
    )
    req = Request.from_header("untrusted_secret", "encoding", "lr")
    profile = describe(req, cases["untrusted_secret"])
    text = json.dumps(profile)
    assert not any(
        word in text for word in ["untrusted", "secret", "john", "rare.sensitive", "label"]
    )
    assert profile["distinct_band"] == "2"
    assert profile["missing_pct"] == 25
    cases["label"] = 99
    assert profile == describe(req, cases["untrusted_secret"])
