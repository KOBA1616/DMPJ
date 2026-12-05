"""中核どうしの連鎖（entryroute.chain_edges / chains_to / route_from_chains）。札名の決め打ちなしで、
「ジャシン帝の攻撃時に墓地からマグナム・ゴルギーニを出す」「ゴルギーニの効果でマグナムを出す」鎖が出る（2026-12-02）。"""
import pytest
from _conv_cache import full_rules
from dmsim.discovery import entryroute as ER

JT, MG, JB, JBL, GO, OA = "dm25sd1-001", "dm20-013", "dm26ex1-018", "dm25sd1-003", "dm26ex2-pr004", "dm25rp4-066"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


@pytest.fixture(scope="module")
def raw(rules):
    import os
    from dmsim.discovery import basebuild as B
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)   # 中核は変換済みデータにある
    try:
        return B._raw_cards(rules)
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old


def test_chain_to_magnum(rules, raw):
    edges = ER.chain_edges(rules, [JT, MG, JB, JBL, GO, OA], raw)
    ch = ER.chains_to(rules, edges, MG, "bz")
    paths = [[(e["src"], e["dst"]) for e in c] for c in ch]
    assert [(JT, MG)] in paths
    assert [(JT, GO), (GO, MG)] in paths


def test_route_stages(rules, raw):
    minimal = [{"zone": "bz", "match": {"name": x}, "n": 1} for x in (JT, MG, JB, JBL)]
    out = ER.route_from_chains(rules, minimal, [JT, MG, JB, JBL, GO, OA], "x", raw=raw)
    assert out["stages"][-1] == {"name": "入口", "weight": 300, "entry": "x"}
    roots = [p["match"]["name"] for p in out["stages"][1]["all"] if p["zone"] == "bz"]
    assert roots == [JT]


def test_fill_stage_for_graveyard_parts(rules, raw):
    """M の墓地の部品を墓地へ置く鎖（fill 辺）の起点が段に入る（ジャシン帝の出た時に山札の上から墓地へ）。"""
    minimal = [{"zone": "bz", "match": {"name": x}, "n": 1} for x in (JT, MG, JB, JBL)] + \
              [{"zone": "graveyard", "match": {"name": x}, "n": 1} for x in (GO, OA, MG)]
    out = ER.route_from_chains(rules, minimal, [JT, MG, JB, JBL, GO, OA], "x", raw=raw)
    names = [s["name"] for s in out["stages"]]
    assert "加えて墓地を肥やす札が場、墓地が部品の数以上" in names and names.index("加えて M の墓地の部品") == names.index("入口") - 1
    fill = out["stages"][names.index("加えて墓地を肥やす札が場、墓地が部品の数以上")]["all"]
    assert {"zone": "graveyard", "match": {"types": ["creature", "tamaseed", "spell"]}, "n": 3} in fill


def test_enablers_window_groups_by_kind(rules, raw):
    en = ER.enablers(rules, [JT, MG, GO, JB, OA], [MG, GO], raw)
    assert set(en) == {MG, GO}
    assert all(isinstance(v, dict) for v in en.values())
    assert any("put" in v for v in en.values())      # 踏み倒し・蘇生の発生源が種類別に出る


def test_routes_for_reads_faces(rules):
    """ツインパクト等は faces の各面に効果がある。面の呪文の『墓地へ置く/手札へ加える』も辺になる。"""
    tgt = rules.cards[MG]
    raw_face = {"faces": [{"spell": [{"op": "move", "to": "hand", "select": {"owner": "you", "zone": "deck"}}]}]}
    assert any(r["kind"] == "tutor" for r in ER.routes_for(raw_face, tgt))
