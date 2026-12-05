"""証明書のない入口の走査と、予算で区切って再開する fill（discovery/certgap.py）。"""
from dmsim.discovery import certgap as G


def test_audit_classifies_registry():
    st = {r["id"]: r["status"] for r in G.audit()}
    assert st["jashin_part_a_w1"] == "ok" and st["knight_dmc"] == "not_loop"
    assert st["saga"] in ("no_cert", "ok")


def test_gaps_skip_covered():
    rows = [{"id": "a", "status": "no_cert"}, {"id": "a_cert", "status": "ok"}, {"id": "b", "status": "empty_moves"}]
    assert [g["id"] for g in G.gaps(rows)] == ["b"]


def test_candidate_for_uses_named_minimal_parts():
    from dmsim.base import registry
    row = registry.get("saga") or next(r for r in registry.load()["rejected"] if r["id"] == "saga")
    c = G.candidate_for(row)
    assert c["id"] == "saga_cert" and c["hand"] and c["mana"] == 4


def test_fill_resumes_and_skips_done(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "gaps", lambda rows: [{"id": "saga"}, {"id": "akashic"}])
    monkeypatch.setattr(G, "deck_gaps", lambda rows: [])
    calls = []
    def att(cand, sec):
        calls.append(cand["id"])
        return {"status": "done" if cand["id"] == "saga_cert" else "timeout", "seconds": 1}
    sp = tmp_path / "s.json"
    G.fill(seconds=100, only=None, state_path=sp, attempt=att)
    G.fill(seconds=100, only=None, state_path=sp, attempt=att)   # 再開: done も timeout も飛ばす
    assert calls == ["saga_cert", "akashic_cert"]
    G.fill(seconds=100, state_path=sp, attempt=att, retry=True)
    assert calls == ["saga_cert", "akashic_cert", "akashic_cert"]


def test_deck_gaps_only_user_decks():
    ids = [d["id"] for d in G.deck_gaps(G.audit())]
    assert "jashin_abyss_user1" in ids and "akashic" not in ids and not any("fill" in i for i in ids)


def test_killrate_picks_up_cert_rows_and_procedure_reuses_id_cert():
    from dmsim.discovery import killrate as K
    ents = K.auto_entries()
    assert all(v for v in ents.values())   # 登録簿の入口は全て証明書つきで引ける
    assert "auto/saga_cert" in ents
    from dmsim.discovery import procedure as PR
    assert PR.registry.get("saga_cert")["certificate"]["moves"]


def test_fill_long_lane_only_retries_timeouts(tmp_path, monkeypatch):
    """短い枠で timeout した入口だけを、長い枠で試す（done・no_cert は触らない）。"""
    monkeypatch.setattr(G, "gaps", lambda rows: [{"id": "saga"}, {"id": "akashic"}, {"id": "jashin_ore_deckout"}])
    monkeypatch.setattr(G, "deck_gaps", lambda rows: [])
    secs = {}
    def att(cand, sec):
        secs.setdefault(cand["id"], []).append(sec)
        i = cand["id"]
        return {"status": "done" if i == "saga_cert" else "timeout" if i == "jashin_ore_deckout_cert" and len(secs[i]) == 1 else "no_cert" if i == "akashic_cert" else "done", "seconds": 1}
    sp = tmp_path / "s.json"
    G.fill(seconds=1000, item_seconds=100, state_path=sp, attempt=att)
    st = G.fill(seconds=9000, item_seconds=5000, state_path=sp, attempt=att, long=True)
    assert secs["jashin_ore_deckout_cert"] == [100, 5000] and len(secs["akashic_cert"]) == 2 and len(secs["saga_cert"]) == 1
    assert st["jashin_ore_deckout"]["status"] == "done"
