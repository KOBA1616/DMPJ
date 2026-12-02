"""再変換ラウンド489（第455弾 first_time_tap）の
記録テスト。

- 新規登録2件（ファミリー完全解消）:
  - dmr06-015 偽りの名 シデン・ラゴン（**補完あり:
    abilities のみ**〔trigger {first_time: true,
    when: {event: tap, subject: self}, effect:
    [choose {from_top: 1, as: top, reveal: true},
    if {exists アンノウン} then: [move to hand
    (reason: draw), may [untap self]]]} 1件〕。
    登録形は提出形と完全一致〔source 以外の
    全フィールド〕、abilities は書かれた形で
    trigger 1件ちょうど、keywords [double_breaker]、
    text は公式全文）
  - dmr08-017 真実の名 ニドギリ・ラゴン（**補完
    あり: abilities のみ**〔trigger {first_time:
    true, when: {event: tap, subject: self},
    effect: [untap self]} 1件。第105弾の形
    そのまま〕。登録形は提出形と完全一致、
    abilities は trigger 1件ちょうど、keywords
    [guardman, double_breaker]、text は公式全文）
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（reopen の出力は対象2件ちょうど＝
  巻き込みなし。alias はどちらも無し）。
- converted 10,439→10,441 / rejects 1,871→1,869、
  canonical 重なり0・漏れ0。

登録形 == 提出形の完全照合は
tests/test_vocab_pilot455_cards.py の登録形テストが
担う。本ファイルは disposition と登録カード自身の
実挙動を固定する。

注意: 第455弾本体は DMSIM_SKIP_CONVERTED を立てる
作法（setdefault）なので import せず、ドライバは
自前で持ち scenario.build を直接使う（第319弾以降
の作法。tests.conftest も import しない）。
山札の指定リストは末尾が山札の上（第223弾の作法）。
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

CONVERTED = cardstore.converted_path(DATA)
REJECTS = (Path(__file__).parent.parent / "data" / "cards"
           / "raw" / "rejects.jsonl")
GAP = "first_time_tap"
TARGETS = ("dmr06-015", "dmr08-017")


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


def test_round489_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for target in TARGETS:
        assert target not in rej         # 漏れ0
        c = _conv_cache.find(CONVERTED, target)
        assert c is not None
        # abilities は書かれた形で trigger 1件ちょうど
        assert [a["kind"] for a in c["abilities"]] == ["trigger"]
        assert c["abilities"][0]["first_time"] is True
        assert not (c.get("source") or {}).get("unsupported")
        # alias は付かない
        assert not (c.get("source") or {}).get("aliases")
    a = _conv_cache.find(CONVERTED, "dmr06-015")
    assert a["keywords"] == ["double_breaker"]
    b = _conv_cache.find(CONVERTED, "dmr08-017")
    assert b["keywords"] == ["guardman", "double_breaker"]


# ---------- 実挙動（登録カード） ----------

def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _card(e, p, defn):
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].controller == p
                and e.s.cards[c].top_of < 0)


def _answer_default(e, d, yes_no):
    """既定の答え方: ブロックしない・マナは最小・
    選択は先頭から最小枚数・yes_no は yes_no リスト
    から順に消費（尽きたら no）。
    第455弾本体の _answer_default と同じ作法。"""
    kind = d["kind"]
    keys = [o["key"] for o in d["options"]]
    if kind == "yes_no":
        a = yes_no.pop(0) if yes_no else "no"
        e.answer([keys.index(a)])
    elif kind == "block":
        e.answer([keys.index("no_block")])
    elif kind in ("pay_mana", "choose_shields"):
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _attack_and_settle(e, defn, yes_no, max_steps=500):
    """defn でプレイヤー攻撃し、次の自分の判断
    （攻撃判断の再提示）か相手ターン開始まで進める。
    (yes_no の提示回数) を返す。
    第455弾本体の _attack_and_settle と同じ作法。"""
    seen = {"yes_no": 0, "attacked": False}
    for _ in range(max_steps):
        d = e.advance()
        if d is None or e.s.turn > 1:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack":
            if seen["attacked"]:
                break    # 攻撃が片付いて次の攻撃判断に戻った
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{defn}:player"]
            if hit:
                seen["attacked"] = True
                e.answer([hit[0]])
                continue
        if kind == "yes_no":
            seen["yes_no"] += 1
        _answer_default(e, d, yes_no)
    assert seen["attacked"]
    return seen["yes_no"]


def test_registered_b_first_tap_untaps_second_stays(rules):
    """登録カード dmr08-017: 1回目のタップで誘発して
    アンタップし同じターンに再攻撃できる。2回目の
    タップでは誘発せずタップしたまま。"""
    e = _build(rules, {"bz": ["dmr08-017"]},
               {"shield": ["T001"] * 5})
    src = _card(e, 0, "dmr08-017")
    _attack_and_settle(e, "dmr08-017", [])
    assert not e.s.cards[src].tapped      # 1回目: 誘発してアンタップ
    _attack_and_settle(e, "dmr08-017", [])
    assert e.s.cards[src].tapped          # 2回目: タップしたまま


def test_registered_a_unknown_to_hand_and_may_untap(rules):
    """登録カード dmr06-015: 山札の上がアンノウン
    （T1267）なら手札に加わり、「アンタップしても
    よい」に yes と答えるとアンタップする。"""
    e = _build(rules, {"bz": ["dmr06-015"],
                       "deck": ["T002", "T1267"]},
               {"shield": ["T001"] * 5})
    src = _card(e, 0, "dmr06-015")
    yes_no = _attack_and_settle(e, "dmr06-015", ["yes"])
    assert yes_no == 1                     # may は1回だけ提示される
    assert "T1267" in _defns(e, "hand", 0)  # 見せたカードが手札へ
    assert not e.s.cards[src].tapped       # yes でアンタップ


def test_registered_a_non_unknown_revealed_only(rules):
    """登録カード dmr06-015（判別）: 山札の上が
    非アンノウン（T1268）なら見せるだけで、手札には
    加わらず may 自体が提示されずタップしたまま。"""
    e = _build(rules, {"bz": ["dmr06-015"],
                       "deck": ["T002", "T1268"]},
               {"shield": ["T001"] * 5})
    src = _card(e, 0, "dmr06-015")
    yes_no = _attack_and_settle(e, "dmr06-015", ["yes"])
    assert yes_no == 0                     # may は提示されない
    assert "T1268" not in _defns(e, "hand", 0)
    assert "T1268" in _defns(e, "deck", 0)  # 山札の上に残る
    assert e.s.cards[src].tapped          # タップしたまま
