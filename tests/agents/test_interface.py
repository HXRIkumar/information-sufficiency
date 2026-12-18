"""Tests for the agent contract + robust offline parser (Phase 5A D1)."""

from __future__ import annotations

from aura_proto.agents.interface import RecordedAdapter, parse_response

_ADMISSIBLE = ("one_hot", "ordinal", "target", "frequency", "leave_as_numeric")


def test_parse_clean_json() -> None:
    r = parse_response('{"decision": "one_hot", "confidence": 0.8}', _ADMISSIBLE)
    assert r.decision_label == "one_hot"
    assert r.confidence == 0.8
    assert r.parsed is True
    assert r.raw_output == '{"decision": "one_hot", "confidence": 0.8}'


def test_parse_json_in_code_fence() -> None:
    raw = 'Here is my answer:\n```json\n{"decision": "target", "confidence": 0.5}\n```'
    r = parse_response(raw, _ADMISSIBLE)
    assert r.decision_label == "target"
    assert r.confidence == 0.5
    assert r.parsed is True


def test_out_of_set_label_is_unparsed() -> None:
    r = parse_response('{"decision": "banana", "confidence": 0.9}', _ADMISSIBLE)
    assert r.decision_label is None  # only admissible labels are accepted
    assert r.parsed is False
    assert r.confidence == 0.9  # confidence still recovered
    assert r.raw_output  # raw retained


def test_prose_fallback_finds_label_and_confidence() -> None:
    r = parse_response("I would choose ordinal here. confidence: 0.6", _ADMISSIBLE)
    assert r.decision_label == "ordinal"
    assert r.confidence == 0.6
    assert r.parsed is True


def test_gibberish_is_unparsed_not_crash() -> None:
    r = parse_response("no idea, sorry", _ADMISSIBLE)
    assert r.decision_label is None
    assert r.confidence is None
    assert r.parsed is False
    assert r.raw_output == "no idea, sorry"  # never dropped


def test_confidence_clamped_to_unit_interval() -> None:
    assert parse_response('{"decision":"target","confidence":1.7}', _ADMISSIBLE).confidence == 1.0
    assert parse_response('{"decision":"target","confidence":-0.3}', _ADMISSIBLE).confidence == 0.0


def test_confidence_missing_is_none_but_label_parsed() -> None:
    r = parse_response('{"decision": "frequency"}', _ADMISSIBLE)
    assert r.decision_label == "frequency"
    assert r.confidence is None
    assert r.parsed is True


def test_earliest_mentioned_label_wins() -> None:
    # 'target' appears before 'one_hot' in the text → it is chosen.
    r = parse_response("probably target, though one_hot is possible", _ADMISSIBLE)
    assert r.decision_label == "target"


def test_recorded_adapter_replays_and_parses() -> None:
    adapter = RecordedAdapter('{"decision": "one_hot", "confidence": 0.7}')
    result = adapter.decide("ignored prompt", _ADMISSIBLE)
    assert result.decision_label == "one_hot"
    assert result.confidence == 0.7
    assert adapter.model_id == "recorded" and adapter.model_version == "recorded-0"
