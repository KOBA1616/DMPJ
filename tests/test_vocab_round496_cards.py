"""再変換ラウンド496（第462弾 cast_destination_replacement）
の記録テスト。

- 新規登録2件（ファミリー完全解消）:
  - dm23rp1-034 照明魚（partial は骨格完備。
    **補完あり: abilities のみ**〔trigger 1件〕。
    登録形は提出形と完全一致〔source 以外の
    全フィールド〕、書かれた形で abilities は
    trigger 1件ちょうど、keywords [blocker]、
    text は公式全文）
  - dm23ex2-chog009 魔導管理室 カリヤドネ /
    ハーミット・サークル（ツインパクト。partial は
    クリーチャー面の骨格のみ。**補完あり: faces
    （両面）＋text（両面の公式全文の結合形式）＋
    keywords＋abilities（クリーチャー面 static →
    trigger の2件）＋呪文面まるごと**。登録形は
    提出形と完全一致、faces 2面、呪文面の spell は
    tap {no_untap_next: true} 1件、alias
    dmrp11-s04 は source.aliases に入った）
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど
  ＝巻き込みなし）。
- converted 10,451→10,453 / rejects 1,857→1,855、
  canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する（第462弾本体の
ドライバで対象を proto T1280 / T1281 から登録
カードに差し替えたもの）。tests.conftest は
import しない（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot462 import (  # noqa: E402
    FACES, FORM_A, FORM_B, SYMPATHY_STATIC, TAP_OP, TEXT_A,
    TEXT_B, TRIGGER_A, TRIGGER_B, _defns, _drive, _play_and_stop,
    _tops)

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "cast_destination_replacement"
A = "dm23rp1-034"
B = "dm23ex2-chog009"
ALIAS_B = "dmrp11-s04"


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


def test_round496_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    assert A not in rej and B not in rej  # 漏れ0
    a = _conv_cache.find(CONVERTED, A)
    assert a is not None
    reg = {k: v for k, v in a.items() if k != "source"}
    assert reg == {"id": A, **FORM_A}     # 登録形 == 提出形
    # 書かれた形で abilities は trigger 1件ちょうど
    assert a["abilities"] == [TRIGGER_A]
    assert a["keywords"] == ["blocker"]
    assert a["text"] == TEXT_A            # text は公式全文
    assert not (a.get("source") or {}).get("unsupported")
    b = _conv_cache.find(CONVERTED, B)
    assert b is not None
    reg = {k: v for k, v in b.items() if k != "source"}
    assert reg == {"id": B, **FORM_B}     # 登録形 == 提出形
    # faces 2面: クリーチャー面は static → trigger の
    # 2件、呪文面の spell は tap フリーズ1件
    assert b["faces"] == FACES
    f0, f1 = b["faces"]
    assert f0["abilities"] == [SYMPATHY_STATIC, TRIGGER_B]
    assert f0["keywords"] == ["double_breaker"]
    assert f1["spell"] == [TAP_OP]
    assert f1["keywords"] == ["s_trigger"]
    assert b["text"] == TEXT_B  # 両面の公式全文の結合形式
    assert not (b.get("source") or {}).get("unsupported")
    # alias は source.aliases に入る（独自行は作られない）
    assert ((b.get("source") or {}).get("aliases") or []) == [ALIAS_B]
    assert _conv_cache.find(CONVERTED, ALIAS_B) is None
    assert canon_id(A) == A and canon_id(B) == B
    assert canon_id(ALIAS_B) == B
    assert aliases_for(b["name"], B) == [ALIAS_B]


# ---------- 実挙動（登録カード） ----------

def test_registered_034_casts_to_deck_bottom(rules):
    """登録カード dm23rp1-034: 出た時、墓地の
    コスト3呪文を唱えて相手のクリーチャーを破壊し、
    呪文は墓地ではなく山札の一番下へ置かれる。"""
    e = scenario.build(rules, {
        "p0": {"hand": [A], "mana": ["T030"] * 4,
               "graveyard": ["T056"], "deck": ["T001"] * 15},
        "p1": {"bz": ["T001"], "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    _play_and_stop(e, f"play:{A}", may_answer="yes")
    assert _tops(e, 0) == [A]
    assert _tops(e, 1) == []                    # 破壊された
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "graveyard", 0) == []      # 墓地には戻らない
    deck = _defns(e, "deck", 0)
    assert deck[-1] == "T056"                   # 山札の一番下
    assert deck.count("T056") == 1


def test_registered_009_sympathy_pay_cost(rules):
    """登録カード dm23ex2-chog009: シンパシーで
    墓地の呪文1枚につき pay_cost −1、下限0。
    参照用の cost は不変、呪文面のコストは無影響。"""
    for nspells, want in ((0, 14), (2, 12), (14, 0)):
        e = scenario.build(rules, {
            "p0": {"hand": [B], "graveyard": ["T056"] * nspells,
                   "deck": ["T001"] * 20},
            "p1": {"deck": ["T001"] * 20},
            "filler": "T002", "seed": 1, "deck_size": 20})
        cid = e.zlist("hand", 0)[0]
        ch = e.chars(cid, face=0)
        assert ch["cost"] == 14
        assert ch["pay_cost"] == want, (nspells, ch["pay_cost"])
        assert e.chars(cid, face=1)["pay_cost"] == 3


def _summon_009(rules, graveyard, opp_bz):
    e = scenario.build(rules, {
        "p0": {"hand": [B], "mana": ["T030"] * 12,
               "graveyard": graveyard, "deck": ["T001"] * 15},
        "p1": {"bz": opp_bz, "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    _play_and_stop(e, f"play:{B}:0")
    return e


def test_registered_009_casts_up_to_three(rules):
    """登録カード dm23ex2-chog009: 出た時、墓地の
    呪文5枚から3枚まで唱えて相手のクリーチャー
    3体を破壊。唱えた3枚は山札の一番下へ、
    残り2枚は墓地に残る。"""
    e = _summon_009(rules, ["T056"] * 5, ["T001"] * 3)
    assert _tops(e, 0) == [B]
    assert _tops(e, 1) == []
    assert sorted(_defns(e, "graveyard", 1)) == ["T001"] * 3
    assert _defns(e, "graveyard", 0) == ["T056"] * 2
    deck = _defns(e, "deck", 0)
    assert deck[-3:] == ["T056"] * 3
    assert deck.count("T056") == 3


def test_registered_009_spell_face_freezes(rules):
    """登録カードの呪文面ハーミット・サークル:
    相手のクリーチャー1体をタップし、次の相手の
    ターンのはじめにはアンタップしない（その次の
    相手のターンにはアンタップする）。"""
    e = scenario.build(rules, {
        "p0": {"hand": [B], "mana": ["T339"] * 3,
               "deck": ["T001"] * 15},
        "p1": {"bz": ["T001"], "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    target = e.bz_tops(1)[0]
    st = {"played": False}
    snaps = {}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and f"play:{B}:1" in keys:
            st["played"] = True
            e.answer([keys.index(f"play:{B}:1")])
            return "ok"
        if st["played"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            snaps[e.s.turn] = e.s.cards[target].tapped
            if e.s.turn >= 4:
                return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]
    assert snaps[2] is True     # 次の相手のターン: 凍結
    assert snaps[4] is False    # その次はアンタップする
    assert _defns(e, "graveyard", 0) == [B]  # 呪文は墓地へ
