"""登録簿（dmsim.base.registry）と登録前の検証（dmsim.eval.verify）。"""
import re
from pathlib import Path

import pytest

from dmsim.base import registry
from dmsim.base.registry import Candidate, Evidence, RegistryError
from dmsim.base.store import HoldoutWriteError
from dmsim.eval.verify import verify

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def full_rules():
    import os
    from dmsim.base.workspace import load_rules
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)   # 実カード（converted.yaml 側を含む）
    try:
        return load_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old


def _cand(**kw):
    d = dict(id="x", name="X", split="tuning", types=["loop"], win="opp_deck_out",
             core=[{"id": "a", "name": "A", "role": "e"}, {"id": "b", "name": "B", "role": "w"}])
    d.update(kw)
    return Candidate(**d)


def _ev(c, passed=True, issuer=registry.ISSUER):
    return Evidence(c.digest(), passed, [{"name": "ruler", "ok": passed, "detail": ""}], {}, {}, issuer)


def test_record_and_query(tmp_path):
    p = tmp_path / "r.yaml"
    registry.record(_cand(), _ev(_cand()), path=p)
    h = _cand(id="h", split="holdout", types=["lock"], win="lock")
    registry.record(h, _ev(h), path=p)
    f = _cand(id="f", types=["resource"])
    registry.record(f, _ev(f, passed=False), path=p)
    assert [r["id"] for r in registry.query(path=p)] == ["h", "x"]
    assert [r["id"] for r in registry.query(for_tuning=True, path=p)] == ["x"]
    assert [r["id"] for r in registry.query(types="lock", path=p)] == ["h"]
    assert registry.load(p)["rejected"][0]["failed_at"] == "ruler"
    registry.record(_cand(), _ev(_cand(), passed=False), path=p)      # 同じ id は置き換え
    assert [r["id"] for r in registry.query(path=p)] == ["h"]


def test_only_verified_writes(tmp_path):
    p = tmp_path / "r.yaml"
    c = _cand()
    with pytest.raises(RegistryError):
        registry.record(c, _ev(c, issuer="hand"), path=p)
    with pytest.raises(RegistryError):
        registry.record(c, _ev(_cand(name="other")), path=p)
    h = _cand(split="holdout")
    with pytest.raises(HoldoutWriteError):
        registry.record(h, _ev(h), path=p, purpose="tuning")


def test_bad_fields():
    for kw in ({"split": "x"}, {"types": []}, {"types": ["combo"]}, {"win": "x"}, {"lock_mode": "x"}):
        with pytest.raises(RegistryError):
            _cand(**kw)


def test_novelty(tmp_path):
    p = tmp_path / "r.yaml"
    registry.record(_cand(), _ev(_cand()), path=p)
    rel = lambda ids: [n["relation"] for n in registry.novelty(_cand(id="y", core=[{"id": i} for i in ids]), path=p)]
    assert rel(["a", "b"]) == ["same"] and rel(["a", "b", "c"]) == ["superset"]
    assert rel(["a"]) == ["subset"] and rel(["a", "c"]) == ["overlap"] and rel(["z"]) == []


def test_record_called_only_from_verify():
    """登録簿へ書くのは S4 の検証役だけ。"""
    hits = [str(f.relative_to(ROOT)) for f in (ROOT / "dmsim").rglob("*.py")
            if re.search(r"registry\.record\(", f.read_text(encoding="utf-8"))]
    assert hits == ["dmsim/eval/verify.py"]


def test_verify_stops_at_first_failure(full_rules):
    rules = full_rules
    ev = verify(rules, _cand(core=[{"id": None, "name": "無い札"}]))
    assert not ev.passed and ev.failed_at() == "cards" and len(ev.checks) == 1
    ev = verify(rules, _cand(types=["attack"], core=[{"id": "dm25ex3-028"}]))
    assert ev.failed_at() == "entry"          # 攻撃型は通しキル率で測る（2026-12-15）。setup（デッキ）が無ければ entry で落ちる
    ev = verify(rules, _cand(types=["resource"], core=[{"id": "dm25ex3-028"}]))
    assert ev.failed_at() == "entry"
    ev = verify(rules, _cand(types=["lock"], lock_mode="active", core=[{"id": "dm25ex3-028"}]))
    assert ev.failed_at() == "entry"          # 能動ロックは setup と policy が要る
    ev = verify(rules, _cand(core=[{"id": "dm25ex3-028"}]))
    assert ev.failed_at() == "entry"




def test_registry_file_matches_candidates():
    """コミット済みの登録簿は候補と同じ指紋（候補を変えたら tools/registry.py で通し直す）。"""
    import yaml
    cands = {c["id"]: Candidate.from_dict(c).digest()
             for c in yaml.safe_load((ROOT / "data/registry/candidates.yaml").read_text(encoding="utf-8"))["candidates"]}
    reg = registry.load()
    rows = reg["entries"] + reg["rejected"]
    got = {r["id"]: r["digest"] for r in rows}
    # 候補台帳にある候補は同じ指紋。台帳に無い行は submit / hunt 経由の登録（盤面から作る窓口、#548）
    assert {i: got.get(i) for i in cands} == cands
    assert not [r for r in reg["entries"] if any(not c["ok"] for c in r["checks"])]


def test_active_lock_drill(full_rules):
    """能動ロック（ドリル・スコール＋ジョバンニ、holdout）: 与えた方針で相手の山札切れまで勝つ。方針を外すと勝てない。"""
    kw = dict(id="d", split="holdout", types=["lock"], win="lock", lock_mode="active", seeds=[1, 2],
              core=[{"id": "dm16-051"}, {"id": "dm36-015"}], setup="data/registry/setups/drill_lock_dummy.json")
    ev = verify(full_rules, _cand(**kw, policy=["charge:T001", "play:dm16-051", "mana:T001", "graveyard:dm16-051"]))
    assert ev.passed, ev.checks
    assert ev.measured["by_opp_level"][0]["stage2"] == "2/2" and ev.measured["policy"][1] == "play:dm16-051"
    ev = verify(full_rules, _cand(**kw, policy=["charge:T001"]))
    assert ev.failed_at() == "lock"


def test_active_needs_lock_type():
    with pytest.raises(RegistryError):
        _cand(lock_mode="active")


def test_resource_knight(full_rules):
    """リソース型の目盛り: 騎士＋DMC は騎士を差し替えた組より効率が高い。足切りせず値（measured.values）を記録して通す（§30）。"""
    from dmsim.eval import resource as rs
    spec, deck = rs.load_setup("data/registry/setups/knight_dmc.json")
    known = rs.measure_one(full_rules, spec, deck, 1)
    assert known["mana_used"] == 3 and known["d_shield"] == 1 and known["d_board"] >= 2
    s2, d2 = rs.swap(spec, deck, "dm25ex3-055", "dm18-053")
    assert rs.measure_one(full_rules, s2, d2, 1)["adv"] < known["adv"]
    ev = verify(full_rules, _cand(types=["resource"], win="beat", seeds=[1], setup="data/registry/setups/knight_dmc.json",
                                  core=[{"id": "dm25ex3-028"}, {"id": "dm25ex3-055"}]))
    assert ev.passed and ev.failed_at() is None and ev.measured["resource"]["n"] == 1
    assert ev.measured["values"]["resource"]["adv_median"] == known["adv"]


def test_optional_fields_keep_digest():
    """後から足した欄（contrib）は None の時に指紋を変えない。"""
    a = _cand()
    assert "contrib" not in a.to_dict()
    b = _cand(contrib={"deck": "data/decks/knight_dmc.yaml"})
    assert b.digest() != a.digest()


def test_drill_real_deck_breaks(full_rules):
    """実デッキの成立局面では、与えた方針の能動ロックは途中で破れる（2026-11-13 の実測。docs/registry-design.md §8）。"""
    import yaml
    c = next(Candidate.from_dict(d) for d in yaml.safe_load((ROOT / "data/registry/candidates.yaml").read_text(encoding="utf-8"))["candidates"]
             if d["id"] == "drill_lock")
    c.seeds, c.opp_levels = [1, 2], [0]
    ev = verify(full_rules, c)
    assert ev.failed_at() == "lock" and ev.measured["by_opp_level"][0]["stage2"] == "0/2"
    assert {r["opp_mana_end"] for r in ev.measured["rows"]} == {6}


def test_route_stages():
    st = registry.route_stages("saga")
    assert st and st[-1]["entry"] == "saga" and "all" in st[0]
    assert registry.route_stages("data/loops/route/akashic.yaml")
    assert registry.route_stages(None) is None and registry.route_stages([{"entry": "x"}]) == [{"entry": "x"}]


def test_load_candidates_known_combos_window():
    """候補台帳・既知コンボの読みは registry の窓口を通る（各所で yaml を直に読まない）。"""
    from dmsim.base import registry as R
    cands = R.load_candidates()
    assert cands and all("id" in c for c in cands)
    assert any(c["id"] == "saga" for c in R.load_known_combos())
    assert R.load_candidates(R.PATH.parent / "none.yaml") == []


def test_no_direct_yaml_read_of_candidates_or_known_combos():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    allow = {"dmsim/base/registry.py", "dmsim/search/leaf_parts.py",
             "tools/registry.py"}
    pat = re.compile(r"safe_load\([^\n]*(candidates|known_combos/combos)\.yaml")
    bad = [str(p.relative_to(root)) for d in ("dmsim", "tools") for p in (root / d).rglob("*.py")
           if str(p.relative_to(root)) not in allow and pat.search(p.read_text(encoding="utf-8"))]
    assert not bad, bad


def test_known_loop_names_from_registry():
    """既知ループの名前は登録簿から導く（手書きタプルをやめた、2026-12-03）。"""
    from dmsim.base import registry as R
    cur, raw = R.known_loop_names(), R.known_loop_names(current=False)
    assert {"saga", "akashic", "akashic_hd2"} <= set(cur)
    assert all(n.endswith("_v1") for n in raw) and not any(n.startswith("auto/") for n in raw)
    assert all(r["id"].startswith(("jashin", "lw-")) or r["id"].endswith(("_cert", "_h")) for r in R.combo_rows(types=("loop",), hand_made=False))   # certgap の自動証明書行(<id>_cert)と入口補強の行(<id>_h)も自動生成


def test_entries_and_get_window(tmp_path):
    from dmsim.base import registry as R
    p = tmp_path / "combos.yaml"
    assert R.entries(p) == [] and R.get("x", p) is None
    p.write_text("entries:\n- {id: a, core: []}\n- {id: b, core: []}\nrejected: []\n", encoding="utf-8")
    assert [r["id"] for r in R.entries(p)] == ["a", "b"] and R.get("b", p)["id"] == "b" and R.get("z", p) is None


def test_no_raw_entries_access_outside_registry():
    """登録簿の行は registry.entries / get / combo_rows / query で読む。load(...)["entries"] を直接触らない。"""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent / "dmsim"
    bad = [str(p.relative_to(root)) for p in root.rglob("*.py")
           if p.name != "registry.py" and re.search(r"registry\.load\([^)]*\)\s*(\[\"entries\"\]|\.get\(\"entries\")", p.read_text(encoding="utf-8"))]
    assert not bad, bad


def test_is_legacy_entry():
    from dmsim.base import registry
    assert registry.is_legacy_entry("saga_v1") and not registry.is_legacy_entry("saga") and not registry.is_legacy_entry(None)
