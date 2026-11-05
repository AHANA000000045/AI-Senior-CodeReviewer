from backend import cache
from backend.ai.json_utils import parse_json_object


def test_only_real_answers_are_cacheable():
    assert cache.is_cacheable({"executive_summary": "ok"})
    assert not cache.is_cacheable({"available": False, "message": "429"})
    assert not cache.is_cacheable({"raw_review": "not json"})


def test_cache_round_trip():
    key = cache.make_key("test", "round-trip")
    assert cache.get(key) is None
    cache.put(key, {"a": 1})
    assert cache.get(key) == {"a": 1}


def test_cache_key_changes_with_content():
    assert cache.make_key("file", "a") != cache.make_key("file", "b")


def test_fenced_json_is_parsed():
    assert parse_json_object('```json\n{"a": 1}\n```', "gemini") == {"a": 1}


def test_truncated_json_is_reported_not_crashed():
    assert "raw_review" in parse_json_object('{"a": [1, 2', "gemini")
