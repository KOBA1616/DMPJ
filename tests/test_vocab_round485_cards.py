"""再変換ラウンド485（第451弾 shield_grant）の記録テスト。

- 新規登録3件（ファミリー完全解消）:
  - dmx11-003 ガイアール・ディエス（提出形は partial
    の骨格〔火 / コスト7 / パワー6000 / 種族 レッド・
    コマンド・ドラゴン/ハンター、keywords
    [speed_attacker, double_breaker]、text 公式全文、
    abilities 無し〕に static {affects: {zone:
    shield, owner: you, filter: {civs: [fire],
    races: [ハンター], cost_le: 5}}, mod: {grant:
    [s_trigger]}} 1件を足し、unsupported を外した
    もの。alias promoy10-033）
  - dmx18-024 純白の翼 キグナシオン（骨格〔光 /
    コスト2 / パワー2000 / 種族 ジャスティス・
    ウイング、keywords [blocker,
    cannot_attack_player]〕に trigger {when:
    {event: move, to: graveyard, reason: destroy,
    subject: self}, if: {is_turn: opp}, effect:
    [modify {select: {zone: shield, owner: you,
    count: all}, mod: {grant: [s_trigger]},
    dynamic: true, duration: end_of_turn}]} 1件。
    alias dmr12-021 / dmr12-021m）
  - dmx19-s38 仰天無双 鬼セブン「勝」（骨格〔火 /
    コスト6 / パワー6000 / 種族 レッド・コマンド・
    ドラゴン/ハンター/エイリアン、keywords
    [double_breaker]〕に static {affects: {zone:
    shield, owner: you, filter: {types: [creature],
    cost_ge: 7}}, mod: {grant: [s_trigger]}} ＋
    trigger {when: {event: attack, subject: self},
    effect: [may [choose {select: {zone: shield,
    owner: you, chooser: opp, count: 1}, as: s},
    move {select: {ref: s, count: all}, to: hand,
    reason: break}]]} の2件。alias dmr07-s04）
  3件とも登録形は提出形と完全一致〔source 以外の
  全フィールド〕、alias は source.aliases に入った。
- 補完あり: 3件とも abilities のみ（text・keywords
  は partial の時点で公式全文・完備）。
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象3件ちょうど）。
- converted 10,431→10,434 / rejects 1,880→1,877、
  canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する。ドライバは
第451弾本体と同形（対象を proto T1243/T1244/T1245
から登録カードに差し替えたもの）で、tests.conftest
は import しない（第319弾以降の作法）。判別役は
既存 proto の T1246〜T1252・T1107・T005・T001。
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
from tests.test_vocab_pilot451 import (  # noqa: E402
    FORM_A, FORM_B, FORM_C, NAME_A, NAME_B, NAME_C,
    _build, _defns, _find, _play)
from tests.test_vocab_pilot451_cards import CASES  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "shield_grant"
FORMS = {"dmx11-003": FORM_A, "dmx18-024": FORM_B, "dmx19-s38": FORM_C}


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


def test_round485_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [shield_grant] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target, form, name, text, tid, aliases, product, \
            abilities, keywords in CASES:
        assert target not in rej         # 対象行は登録で解消（漏れ0）
        c = _conv_cache.find(CONVERTED, target)
        assert c is not None
        reg = {k: v for k, v in c.items() if k != "source"}
        assert reg == FORMS[target]      # 登録形 == 提出形
        assert c["abilities"] == abilities
        assert c["keywords"] == keywords
        assert c["text"] == text         # text は公式全文
        assert not (c.get("source") or {}).get("unsupported")
        # alias は source.aliases に入る（独自行は作られない）
        assert (c.get("source") or {}).get("aliases") == aliases
        assert canon_id(target) == target
        assert aliases_for(name, target) == aliases


# ---------- 特性レベル（登録カードの付与範囲） ----------

def test_chars_gariel_registered_grants_only_matching(rules):
    """登録カード dmx11-003: 火・ハンター・コスト5以下の
    盾だけが S・トリガーを得る。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["dmx11-003"],
                "shield": ["T1246", "T1247", "T1248", "T1249",
                           "T001"]})
    for defn, granted in (("T1246", True), ("T1247", False),
                          ("T1248", False), ("T1249", False),
                          ("T001", False)):
        ch = e.chars(_find(e, "shield", 1, defn))
        assert ("s_trigger" in ch["allow"]) is granted, defn
        assert ("s_trigger" in ch["keywords"]) is granted, defn


def test_chars_oniseven_registered_grants_only_matching(rules):
    """登録カード dmx19-s38: コスト7以上のクリーチャーの
    盾だけが得る。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["dmx19-s38"],
                "shield": ["T1250", "T1251", "T1252", "T001"]})
    for defn, granted in (("T1250", True), ("T1251", False),
                          ("T1252", False), ("T001", False)):
        ch = e.chars(_find(e, "shield", 1, defn))
        assert ("s_trigger" in ch["allow"]) is granted, defn
        assert ("s_trigger" in ch["keywords"]) is granted, defn


# ---------- 実挙動（宣言窓、登録カード） ----------

def test_gariel_registered_break_matching_declares(rules):
    """登録カード: 付与された盾がブレイクされると宣言
    判断が出て、使えば召喚される。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["dmx11-003"],
                "shield": ["T1246", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1107:player", 0)], breaks=[["T1246"]],
                use_strigger=True,
                until=lambda e, log: "T1246" in _defns(e, "bz", 1))
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 1 and "strigger:T1246" in st[0][2]
    assert "T1246" in _defns(e, "bz", 1)


def test_gariel_registered_break_nonmatching_no_declare(rules):
    """登録カード: コスト6の火ハンター盾は付与されず、
    宣言判断は出ずに手札へ行く。"""
    e = _build(rules, {"bz": ["T1107"]},
               {"bz": ["dmx11-003"],
                "shield": ["T1247", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1107:player", 0)], breaks=[["T1247"]],
                use_strigger=True,
                until=lambda e, log: "T1247" in _defns(e, "hand", 1))
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert "T1247" in _defns(e, "hand", 1)


def test_kigunashion_registered_destroyed_on_opp_turn_grants(rules):
    """登録カード: 相手ターンにブロックで破壊されると、
    そのターンの付与が働き、S・トリガーを持たない盾
    でも宣言できる。"""
    e = _build(rules, {"bz": ["T005", "T1107"]},
               {"bz": ["dmx18-024"],
                "shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T005:player", 0), (0, "attack:T1107:player", 0)],
                blocks=["dmx18-024"], breaks=[["T001"]],
                use_strigger=True,
                until=lambda e, log: "T001" in _defns(e, "bz", 1))
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 1 and "strigger:T001" in st[0][2]
    assert "dmx18-024" in _defns(e, "graveyard", 1)
    assert "T001" in _defns(e, "bz", 1)


def test_kigunashion_registered_destroyed_on_own_turn_no_grant(rules):
    """登録カード: 自分のターンに破壊されても付与は
    働かず、宣言判断は出ない（第451弾本体の対照と
    同形: 相手ターンにタップした T1107 へ攻撃して
    相討ちで自ターン破壊を再現）。"""
    e = _build(rules, {"bz": ["T1107", "T005"]},
               {"bz": ["dmx18-024"],
                "shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:T1107:player", 0),
                            (1, "attack:dmx18-024:T1107", 0),
                            (0, "attack:T005:player", 0)],
                breaks=[["T001"], ["T001", "T001"]],
                use_strigger=True,
                until=lambda e, log:
                    "dmx18-024" in _defns(e, "graveyard", 1)
                    and len(e.zlist("shield", 1)) == 0)
    assert "dmx18-024" in _defns(e, "graveyard", 1)
    assert "T1107" in _defns(e, "graveyard", 0)
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert _defns(e, "hand", 1).count("T001") == 3


def test_oniseven_registered_attack_clause(rules):
    """登録カード: 攻撃時、相手が選んだ自分の盾が手札に
    加わり、付与により宣言窓が開く。"""
    e = _build(rules, {"bz": ["dmx19-s38"],
                       "shield": ["T1250", "T001", "T001"]},
               {"shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:dmx19-s38:player", 0)], may=True,
                opp_pick="T1250", use_strigger=False,
                until=lambda e, log:
                    "T1250" in _defns(e, "hand", 0)
                    and len(e.zlist("shield", 1)) == 1)
    st = [x for x in log if x[0] == "declare_strigger"]
    assert st and st[0][1] == 0 and "strigger:T1250" in st[0][2]
    assert "T1250" in _defns(e, "hand", 0)
    assert len(e.zlist("shield", 0)) == 2
    assert len(e.zlist("shield", 1)) == 1


def test_oniseven_registered_attack_clause_decline(rules):
    """登録カード: 「選ばせてもよい」を断ると選択自体が
    起きず、自分の盾は減らない。"""
    e = _build(rules, {"bz": ["dmx19-s38"],
                       "shield": ["T1250", "T001", "T001"]},
               {"shield": ["T001", "T001", "T001"]})
    log = _play(e, attacks=[(0, "attack:dmx19-s38:player", 0)], may=False,
                use_strigger=False,
                until=lambda e, log: len(e.zlist("shield", 1)) == 1)
    assert not [x for x in log if x[0] == "declare_strigger"]
    assert len(e.zlist("shield", 0)) == 3
    assert len(e.zlist("shield", 1)) == 1
