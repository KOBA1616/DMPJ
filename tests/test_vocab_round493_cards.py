"""再変換ラウンド493（第459弾
turn_wide_attack_restriction）の記録テスト。

- 新規登録2件:
  - dmr09-037 高飛車姫プリン（**補完あり:
    text〔公式全文。partial は断片のみ〕＋
    abilities**〔trigger {when: {event: attack,
    subject: {owner: opp}}, effect: [modify
    {select: {..., exclude: {ref: subject}},
    mod: {deny: [attack_player, attack_creature]},
    duration: end_of_turn}]} 1件〕。登録形は
    提出形と完全一致〔source 以外の全フィールド〕、
    書かれた形の abilities は trigger 1件ちょうど、
    keywords は付かない、text は公式全文、
    alias dmr09-037m / promoy12-069 が
    source.aliases に付く）
  - dm26ex4-cho033 終止の時計 ザ・ミュート
    （**補完あり: abilities のみ**〔partial の
    ドロー誘発の前へ stp: true の制限誘発を
    挿入〕。登録形は提出形と完全一致、書かれた
    形の abilities は trigger 2件ちょうど
    〔制限→ドローの順〕、keywords
    [s_trigger_plus]、text は公式全文、alias
    13件が source.aliases に付く）
- **alias 競合の扱い**: cho033 の alias 13件には
  登録済みカード dm26sd1-f007 自身が含まれる。
  提出時に確認した結果、validate
  （convert_cards.validate）は aliases_for の
  結果をそのまま source.aliases に付ける標準
  機構であり、付けられない理由は無かった
  （登録済み id が alias に入る状態は converted
  内に既存先例が多数あり、AliasDict は実キーで
  ある alias を引かないため f007 の解決は
  従来どおり）。よって alias を除かずに登録し、
  f007 は独立エントリのまま無変更で残った。
  差し戻しは発生しなかった。submit は安全のため
  dmr09-037 → cho033 の順に個別に行い、各1回で
  両件とも合格。
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど＝
  巻き込みなし）。
- converted 10,446→10,448 / rejects 1,863→1,861、
  canonical 重なり0・漏れ0。
  turn_wide_attack_restriction は完全解消。

登録形 == 提出形の完全照合は
tests/test_vocab_pilot459_cards.py の登録形テストが
担う。本ファイルは disposition と登録カード自身の
実挙動を固定する。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使い、ドライバは
自前で持ち scenario.build を直接使う（第319弾以降
の作法）。ドライバは第459弾本体のものを複製した
もの（本体は DMSIM_SKIP_CONVERTED を立てるため
import しない）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot459 import FORM_A, FORM_B  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = (Path(__file__).parent.parent / "data" / "cards"
           / "raw" / "rejects.jsonl")
GAP = "turn_wide_attack_restriction"
ALIASES_A = ["dmr09-037m", "promoy12-069"]
ALIASES_B = ["dm23rp2-015", "dm23rp2-13a", "dm23rp2-15b",
             "dm23rp2x-015", "dm23rp2x-13a", "dm23rp2x-15b",
             "dm25ex3-td20", "dm26rp1-std003",
             "dm26rp1-stdchosec003", "dm26rp1-stdsec003",
             "dm26sd1-f007", "dmart17-003", "promoy22-081"]


@pytest.fixture(scope="module")
def rules():
    # 収集時の import で DMSIM_SKIP_CONVERTED が戻るため、
    # 読む間だけ外す full_rules を使う（_conv_cache の作法）
    return _conv_cache.full_rules()


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round493_disposition(rules):
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    # 新規登録2件
    for tid, form in (("dmr09-037", FORM_A),
                      ("dm26ex4-cho033", FORM_B)):
        assert tid not in rej            # 漏れ0
        c = _conv_cache.find(CONVERTED, tid)
        assert c is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in c.items()
                if k not in ("id", "source")} == form
        assert not (c.get("source") or {}).get("unsupported")
    ca = _conv_cache.find(CONVERTED, "dmr09-037")
    assert [a["kind"] for a in ca["abilities"]] == ["trigger"]
    assert not ca.get("keywords")
    assert (ca.get("source") or {}).get("aliases") == ALIASES_A
    cb = _conv_cache.find(CONVERTED, "dm26ex4-cho033")
    assert [a["kind"] for a in cb["abilities"]] == \
        ["trigger", "trigger"]
    assert cb["keywords"] == ["s_trigger_plus"]
    assert (cb.get("source") or {}).get("aliases") == ALIASES_B
    # alias 競合: f007 は独立エントリのまま残り、
    # その aliases に cho033 は入らない。Rules 上でも
    # f007 は f007 自身に、cho033 は cho033 自身に
    # 解決される（実キーが alias に勝つ）
    f007 = _conv_cache.find(CONVERTED, "dm26sd1-f007")
    assert f007 is not None
    assert "dm26ex4-cho033" not in \
        ((f007.get("source") or {}).get("aliases") or [])
    assert rules.cards["dm26sd1-f007"].id == "dm26sd1-f007"
    assert rules.cards["dm26ex4-cho033"].id == \
        "dm26ex4-cho033"


# ---------- ドライバ（第459弾本体の複製） ----------

def _keys(d):
    return [o.get("key") for o in d["options"]]


def _answer_default(e, d, may_yes=False):
    keys = _keys(d)
    if d["kind"] == "block":
        e.answer([keys.index("no_block")])
    elif d["kind"] in ("declare_strigger", "declare_sback"):
        e.answer([])
    elif d["kind"] == "pay_mana":
        e.answer([0])
    elif d["kind"] == "yes_no":
        want = "yes" if may_yes else "no"
        e.answer([keys.index(want)] if want in keys else [0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _drive(e, play=None, attacks=(), stop=None, may_yes=False,
           declare=None, limit=3000):
    st = {"played": False, "attack_options": [], "done": [],
          "declared": False}
    queue = list(attacks)
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        keys = _keys(d)
        if d["kind"] == "attack":
            st["attack_options"].append(
                (d.get("player"), e.s.turn, keys))
        if stop and stop(e, d, st):
            return st
        if play and not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            st["played"] = True
            continue
        if declare and d["kind"] == "declare_strigger":
            hit = [i for i, k in enumerate(keys)
                   if k and declare in k]
            if hit:
                e.answer([hit[0]])
                st["declared"] = True
                continue
        if queue and d["kind"] == "attack" and queue[0] in keys:
            e.answer([keys.index(queue[0])])
            st["done"].append(queue.pop(0))
            continue
        _answer_default(e, d, may_yes)
    raise AssertionError("driver limit reached")


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _cid(e, p, defn):
    # bz は共有ゾーンなのでコントローラーまで見て引く
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].controller == p)


def _unweary(e, p, defn):
    e.s.cards[_cid(e, p, defn)].entered_turn = -1


def _atk_keys(st, player, turn, attacker):
    out = []
    for p, t, keys in st["attack_options"]:
        if p == player and t == turn:
            out += [k for k in keys
                    if k and k.startswith(f"attack:{attacker}:")]
    return out


def _stop_right_after_attack(e, d, st):
    return len(st["done"]) >= 1


def _stop_turn3(e, d, st):
    return e.s.turn == 3


def _stop_turn2(e, d, st):
    return e.s.turn == 2


# ---------- 実挙動（登録カード） ----------

def test_registered_purin_restricts_others(rules):
    """登録カード dmr09-037: 相手の T001 が攻撃すると
    誘発し、他の T008 はそのターン攻撃できない。
    攻撃した本人 T001 は制限されない。"""
    e = _build(rules, {"bz": ["dmr09-037"]},
               {"bz": ["T001", "T008"]})
    _unweary(e, 1, "T001")
    _unweary(e, 1, "T008")
    st = _drive(e, attacks=["attack:T001:player"],
                stop=_stop_right_after_attack)
    assert st["done"] == ["attack:T001:player"]
    assert not e.permits(_cid(e, 1, "T008"), "attack_player")
    assert not e.permits(_cid(e, 1, "T008"), "attack_creature")
    assert e.permits(_cid(e, 1, "T001"), "attack_player")
    assert e.permits(_cid(e, 1, "T001"), "attack_creature")
    st = _drive(e, stop=_stop_turn3)
    assert _atk_keys(st, 1, 2, "T008") == []


def test_registered_mute_stp_declaration_restricts(rules):
    """登録カード dm26ex4-cho033: W・ブレイカーに
    2枚割られて S・トリガー・プラスで宣言すると
    印つきで出て、そのターン相手の残りの
    クリーチャーは攻撃できない。"""
    e = _build(rules,
               {"shield": ["dm26ex4-cho033", "T001"]},
               {"bz": ["T005", "T001"]})
    _unweary(e, 1, "T005")
    _unweary(e, 1, "T001")

    def stop_declared(e, d, st):
        return st["declared"] and d["kind"] == "yes_no"

    st = _drive(e, attacks=["attack:T005:player"],
                declare="dm26ex4-cho033", stop=stop_declared)
    assert st["done"] == ["attack:T005:player"]
    assert st["declared"]
    mute = _cid(e, 0, "dm26ex4-cho033")
    assert e.s.cards[mute].stp
    opp = _cid(e, 1, "T001")
    assert not e.permits(opp, "attack_player")
    assert not e.permits(opp, "attack_creature")
    st = _drive(e, stop=_stop_turn3)
    assert _atk_keys(st, 1, 2, "T001") == []


def test_registered_mute_draw_and_discard(rules):
    """登録カード dm26ex4-cho033: 手札から普通に
    出した場合、ドロー条項（may）に yes と答えると
    2枚引いて1枚捨てる（{x+} 条項は印が無いので
    働かない）。"""
    e = _build(rules,
               {"hand": ["dm26ex4-cho033"],
                "mana": ["T874"] * 3},
               {"bz": ["T001"]})
    _unweary(e, 1, "T001")
    deck_n = len(e.zlist("deck", 0))
    st = _drive(e, play="dm26ex4-cho033", stop=_stop_turn2,
                may_yes=True)
    assert st["played"]
    assert len(e.zlist("hand", 0)) == 1
    assert len(e.zlist("deck", 0)) == deck_n - 2
    assert len(e.zlist("graveyard", 0)) == 1
    # 印が無いので相手は制限されない
    assert e.permits(_cid(e, 1, "T001"), "attack_player")
