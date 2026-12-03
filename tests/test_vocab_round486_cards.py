"""再変換ラウンド486（第452弾 opponent_summon_limit_per_turn）
の記録テスト。

- 新規登録2件（ファミリー完全解消）:
  - dm23rp1-027 星姫械 マリハダル / レプリカ・オークション
    （partial はクリーチャー面の骨格のみ。**補完あり:
    faces（両面の構築）＋text（両面の公式全文）＋
    abilities**。クリーチャー面は static
    {enter_limit: {count: 2}} 1件、呪文面は既存 op の
    組み合わせ。alias 無し）
  - dmbd15-be8 無双の縛り 達閃 / パシフィック・スパーク
    （partial は faces 構築済み。**補完あり: abilities
    のみ**。クリーチャー面に static {enter_limit:
    {count: 1}} 1件、keywords [blocker, last_burst]。
    alias dmbd15-se5 / dmex13-s05 / dmrp07-s01 は
    source.aliases に入った）
  2件とも登録形は提出形と完全一致〔source 以外の
  全フィールド〕。
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど）。
- converted 10,434→10,436 / rejects 1,877→1,875、
  canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する。ドライバは
第452弾本体と同形（発生源を proto T1253/T1254 から
登録カードに差し替えたもの）で、tests.conftest は
import しない（第319弾以降の作法）。判別役は既存
proto の T1255・T1252・T001。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot452 import (  # noqa: E402
    FORM_A, FORM_B, NAME_A, NAME_B, STATIC_A, STATIC_B,
    TEXT_A, TEXT_B, _build, _bz_count, _drive, _summoner)
from tests.test_vocab_pilot452_cards import CASES  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "opponent_summon_limit_per_turn"
FORMS = {"dm23rp1-027": FORM_A, "dmbd15-be8": FORM_B}
STATICS = {"dm23rp1-027": STATIC_A, "dmbd15-be8": STATIC_B}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round486_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [opponent_summon_limit_per_turn]
    # の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target, form, name, text, tid, aliases, product, \
            abilities in CASES:
        assert target not in rej         # 対象行は登録で解消（漏れ0）
        c = _conv_cache.find(CONVERTED, target)
        assert c is not None
        reg = {k: v for k, v in c.items() if k != "source"}
        assert reg == FORMS[target]      # 登録形 == 提出形
        # クリーチャー面の書かれた abilities は static 1件ちょうど
        assert c["faces"][0]["abilities"] == [STATICS[target]]
        assert c["text"] == text         # text は両面の公式全文
        assert not (c.get("source") or {}).get("unsupported")
        # alias は source.aliases に入る（独自行は作られない）
        assert ((c.get("source") or {}).get("aliases") or []) == aliases
        assert canon_id(target) == target
        assert aliases_for(name, target) == aliases
    # dmbd15-be8 のクリーチャー面 keywords（書かれた形）
    cb = _conv_cache.find(CONVERTED, "dmbd15-be8")
    assert cb["faces"][0]["keywords"] == ["blocker", "last_burst"]


# ---------- 実挙動（登録カード） ----------

def test_marihadal_registered_limit_two(rules):
    """登録カード dm23rp1-027（2体まで）: 相手は自分の
    ターンに3体目を提示されず、次のターンに回復する。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"bz": ["dm23rp1-027"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=3)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1 and all("play:T001" in play for play in turn1)
    assert len(turn1) == 2
    turn3 = [play for t, play in seen if t == 3]
    assert turn3 and "play:T001" in turn3[0]
    assert _bz_count(e, 0, "T001") >= 3


def test_tassen_registered_limit_one_spells_offered(rules):
    """登録カード dmbd15-be8（1体まで）: 1体出したら
    クリーチャーは提示されなくなるが、呪文は提示され
    続ける。"""
    e = _build(rules,
               {"hand": ["T001", "T001", "T1252"],
                "mana": ["T001"] * 9, "deck": ["T001"] * 15},
               {"bz": ["dmbd15-be8"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=1)
    turn1 = [play for t, play in seen if t == 1]
    assert set(turn1[0]) == {"play:T001", "play:T1252"}
    assert any(play == ["play:T1252"] for play in turn1[1:])
    assert _bz_count(e, 0, "T001") == 1


def test_marihadal_registered_controller_not_limited(rules):
    """登録カード: 発生源の持ち主自身は制限されない。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": ["dm23rp1-027"], "hand": ["T001", "T001"],
                "mana": ["T001"] * 4, "deck": ["T001"] * 15})

    def on_main(e, d, keys):
        if d.get("player") != 1 or e.s.turn != 2:
            return None
        hit = [i for i, k in enumerate(keys)
               if k.startswith("play:T001")]
        return [hit[0]] if hit else None

    _drive(e, on_main, stop_turn=2)
    assert _bz_count(e, 1, "T001") == 2


def test_replica_auction_registered_spell_face(rules):
    """登録カード dm23rp1-027 の呪文面: 山札の上から3枚を
    見て1枚をシールド化し、残りは山札の下へ。"""
    e = _build(rules,
               {"hand": ["dm23rp1-027"],
                "mana": ["T1255"] + ["T001"] * 4,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    state = {}

    def on_main(e, d, keys):
        if d.get("player") != 0 or e.s.turn != 1:
            return None
        hit = [i for i, k in enumerate(keys)
               if k == "play:dm23rp1-027:1"]
        if not hit:
            return None
        state["top3"] = [e.cdef(c).id
                         for c in e.zlist("deck", 0)][:3]
        state["shields"] = [e.cdef(c).id
                            for c in e.zlist("shield", 0)]
        state["deck"] = len(e.zlist("deck", 0))
        return [hit[0]]

    def drive(limit=600):
        for _ in range(limit):
            d = e.advance()
            if d is None:
                break
            keys = [o["key"] for o in d["options"]]
            if d["kind"] == "main":
                ans = on_main(e, d, keys)
                if ans is not None:
                    e.answer(ans)
                    continue
            if d["kind"] == "choose_cards":
                e.answer([0])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
            if "top3" in state and e.s.turn >= 2:
                break

    drive()
    assert "top3" in state
    shields = [e.cdef(c).id for c in e.zlist("shield", 0)]
    assert len(shields) == len(state["shields"]) + 1
    assert len(e.zlist("deck", 0)) == state["deck"] - 1
    added = list(shields)
    for s in state["shields"]:
        added.remove(s)
    assert len(added) == 1 and added[0] in state["top3"]
    rest = list(state["top3"])
    rest.remove(added[0])
    bottom2 = [e.cdef(c).id for c in e.zlist("deck", 0)][-2:]
    assert sorted(bottom2) == sorted(rest)
    assert [e.cdef(c).id for c in e.zlist("graveyard", 0)] == \
        ["dm23rp1-027"]
