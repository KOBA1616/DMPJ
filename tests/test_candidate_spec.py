import pytest

from dmsim.discovery.candidate import CandidateSpec


def test_dict_roundtrip_and_given_only_defaults():
    d = {"id": "x", "core": [{"id": "a"}], "bz": ["b"], "mana": 4}
    c = CandidateSpec.coerce(d)
    assert c["id"] == "x" and c.get("mana", 5) == 4 and c.get("note", "n") == "n" and "cycle" not in c
    assert c.get("cycle") is None and c.get("cycle", "auto") == "auto"   # 渡していないキーは呼び出し側の既定
    assert c.to_dict() == {"id": "x", "core": [{"id": "a"}], "bz": ["b"], "mana": 4}
    assert CandidateSpec.coerce(c) is c


def test_unknown_key_and_missing_required_are_errors():
    with pytest.raises(ValueError, match="未知"):
        CandidateSpec.from_dict({"id": "x", "core": [], "mnaa": 3})
    with pytest.raises(ValueError):
        CandidateSpec.from_dict({"id": "x"})
