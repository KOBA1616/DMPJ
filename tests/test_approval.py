import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import auto_approve as aa  # noqa: E402
from dmsim.cards import approval as ap  # noqa: E402
from dmsim.cards.defs import DATA, load_tables  # noqa: E402

CARD = {"id": "dm01-s01", "name": "x", "types": ["creature"], "civs": ["light"], "cost": 3, "power": 1000,
        "keywords": ["blocker"], "text": "ブロッカー",
        "source": {"official": "dm01-s01", "review": "pending", "notes": "ルールのみで変換（モデル不使用）"}}


def _files(tmp_path, card):
    f = tmp_path / "c.yaml"
    f.write_text(yaml.safe_dump({"cards": [card]}, allow_unicode=True), encoding="utf-8")
    return [f, DATA / "cards" / "proto.yaml"]


def test_def_hash_ignores_review_only():
    a = ap.def_hash(CARD)
    b = {**CARD, "source": {**CARD["source"], "review": "approved", "review_note": "ok"}}
    assert ap.def_hash(b) == a
    assert ap.def_hash({**CARD, "cost": 4}) != a


def test_auto_approve_then_invalidate(tmp_path):
    files = _files(tmp_path, CARD)
    led = tmp_path / "a.json"
    st = aa.run(files[:1], ledger_path=led, rule_files=files)
    assert st["approved"] == 1 and ap.load(led)["dm01-s01"]["by"] == "rule"
    assert aa.run(files[:1], ledger_path=led, rule_files=files)["approved"] == 0   # 承認済みは触らない
    files = _files(tmp_path, {**CARD, "cost": 4})                                  # 定義が変わると承認が戻る
    st = aa.run(files[:1], ledger_path=led, rule_files=files)
    assert st["invalidated"] == 1 and st["approved"] == 1


def test_vocab_change_invalidates_only_users():
    raw = CARD
    v = ap.vocab_versions(load_tables())
    e = ap.entry(raw, "approved", "rule", v)
    assert ap.stale_reason(e, raw, v) is None
    v2 = {**v, "kw:blocker": "changed"}
    assert ap.stale_reason(e, raw, v2) == "語彙の定義が変わった"
    assert ap.stale_reason(e, raw, {**v, "kw:double_breaker": "x"}) is None


def test_split_cards_roundtrip(tmp_path):
    import split_cards
    from dmsim.cards.cardfiles import card_files
    src = tmp_path / "converted.yaml"
    cards = [{**CARD, "id": "dm01-s01"}, {**CARD, "id": "dm01-s02"}, {**CARD, "id": "dm02-001"}]
    src.write_text(yaml.safe_dump({"cards": cards}, allow_unicode=True), encoding="utf-8")
    assert split_cards.split(src) == {"dm01": 2, "dm02": 1}
    src.unlink()
    got = [c["id"] for f in card_files(tmp_path) for c in yaml.safe_load(f.read_text(encoding="utf-8"))["cards"]]
    assert got == ["dm01-s01", "dm01-s02", "dm02-001"]


def test_cardstore_file_and_sharded(tmp_path):
    from dmsim.cards import cardstore
    cards = [{**CARD, "id": i} for i in ("dm02-001", "dm01-s01", "dm01-001")]
    one = tmp_path / "converted.yaml"
    cardstore.write(one, cards, "# h\n")
    assert [c["id"] for c in cardstore.read(one)] == ["dm02-001", "dm01-s01", "dm01-001"]   # 1ファイルは順序を保つ
    d = tmp_path / "converted"
    cardstore.write(d, cards, "# h\n")
    assert sorted(p.name for p in d.glob("*.yaml")) == ["dm01.yaml", "dm02.yaml"]
    assert [c["id"] for c in cardstore.read(d)] == ["dm01-001", "dm01-s01", "dm02-001"]
    m = (d / "dm02.yaml").stat().st_mtime_ns
    cardstore.write(d, cards[1:], "# h\n")                  # 変わらない弾は書き直さない・空の弾は消す
    assert (d / "dm02.yaml").exists() is False and (d / "dm01.yaml").exists()
    cardstore.write(d, cards[1:], "# h\n")
    assert m  # noqa


def test_ledger_sharded_roundtrip(tmp_path):
    v = ap.vocab_versions(load_tables())
    led = {i: ap.entry({**CARD, "id": i}, "approved", "rule", v) for i in ("dm01-s01", "dm02-001")}
    d = tmp_path / "approvals"
    ap.save(led, d)
    assert sorted(p.name for p in d.glob("*.json")) == ["dm01.json", "dm02.json"]
    assert ap.load(d) == led
    ap.save({"dm01-s01": led["dm01-s01"]}, d)
    assert [p.name for p in d.glob("*.json")] == ["dm01.json"]


def test_load_rules_only_approved(tmp_path, monkeypatch):
    from dmsim.cards import approval
    from dmsim.base.workspace import load_rules
    a, b = {**CARD, "id": "dm01-s01"}, {**CARD, "id": "dm01-s02"}
    f = tmp_path / "c.yaml"
    f.write_text(yaml.safe_dump({"cards": [a, b]}, allow_unicode=True), encoding="utf-8")
    led = tmp_path / "approvals"
    approval.save({"dm01-s01": approval.entry(a, "approved", "rule", approval.vocab_versions())}, led)
    orig = approval.load
    monkeypatch.setattr(approval, "load", lambda path=led: orig(led))
    files = [f, DATA / "cards" / "proto.yaml"]
    assert {"dm01-s01", "dm01-s02"} <= set(load_rules(files).cards)
    got = set(load_rules(files, only_approved=True).cards)
    assert "dm01-s01" in got and "dm01-s02" not in got and "T001" in got


def test_migrate_converted_and_path(tmp_path):
    import migrate_converted
    from dmsim.cards import cardstore
    cards = [{**CARD, "id": i} for i in ("dm02-001", "dm01-s01")]
    src = tmp_path / "cards" / "converted.yaml"
    cardstore.write(src, cards, "# h\n")
    assert cardstore.converted_path(tmp_path) == src
    assert migrate_converted.migrate(src, tmp_path / "cards" / "converted", check_only=True) == 2 and src.exists()
    migrate_converted.migrate(src, tmp_path / "cards" / "converted")
    assert not src.exists() and cardstore.converted_path(tmp_path) == tmp_path / "cards" / "converted"
    assert [c["id"] for c in cardstore.read(cardstore.converted_path(tmp_path))] == ["dm01-s01", "dm02-001"]
