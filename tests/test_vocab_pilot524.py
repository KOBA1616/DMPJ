"""第524弾: name_restriction（選んだ／破壊した／戻したクリーチャーと
同じ名前のクリーチャーへの制限）

■ 家族の原文（2件）
- dmex15-b024 「殺した人間の名くらい、おぼえているよ!!」
  （闇・コスト7の呪文）: 相手のクリーチャーを１体破壊する。
  次の自分のターンのはじめまで、相手はそのクリーチャーと同じ
  名前のクリーチャーを出せず、同じ名前のクリーチャーで攻撃も
  ブロックもできない。
- dmrp21-032 シャッフの海幻（水・コスト3のタマシード）:
  出た時、相手のクリーチャーを１体選び手札に戻す。それが多色
  なら、次の自分のターンのはじめまで、相手は戻したクリーチャーと
  同じ名前のクリーチャーを出せない。

■ 設計（新規語彙なし・既存部品の組み合わせ＋第523弾の基盤）
- 名前の固定: フィルタ {name: {name_of: {ref: t}}}。name_of は
  第140弾の「同じ名前の〜」フィルタ用 expr で、参照先の gen を
  見ないため破壊・バウンス後でも名前が取れる。dynamic modify の
  生成時に _bake_refs が name_of を実文字列へ畳む。
- 出すことの禁止: dynamic modify を手札・山札・墓地・マナの
  4ゾーンに張り {deny: [summon, enter_bz]}。summon は
  turn.py の許可判定、enter_bz は events.py の着地判定で
  deny が効く。
- 攻撃・ブロックの禁止: バトルゾーンへの dynamic modify で
  {deny: [attack_player, attack_creature, block]}。block は
  既定 false だが、deny は許可より優先される（101.2）。
- 期間はどちらも until_next_own_turn_start（自分の次のターン
  のはじめまで）。

■ プロト
- T1402 名札呪文型（dmex15-b024 の写し。相手 T004 ×2＋手札 T004
  で、破壊・召喚禁止・ブロック禁止を観測）
- T1403 海幻型（dmrp21-032 の写し。多色 T030 を戻すと同名が
  出せなくなり、単色 T001 を戻しても制限は付かない）
"""

import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()


def test_parse():
    for tid in ("T1402", "T1403"):
        card = find(PROTO, tid)
        assert card is not None
        parse_card(card, TABLES)


def test_invalid_forms():
    card = find(PROTO, "T1402")
    bad = copy.deepcopy(card)
    bad["spell"][2]["select"]["filter"]["name"] = {"bogus_expr": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(card)
    bad2["spell"][3]["mod"]["deny"] = ["fly"]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for tid in ("T1402", "T1403"):
        errs = list(v.iter_errors(find(PROTO, tid)))
        assert not errs, [str(e)[:200] for e in errs]


def _keys(d):
    return [o["key"] for o in d["options"]]


def _drive(e, cast=None, choose_defn=None, attack_with=None, stop=None,
           log=None):
    """汎用ドライバ。cast=(player, defn) を main で唱え/出し、
    choose 系の決定では choose_defn を含む選択肢を選び、攻撃決定
    では attack_with の player 攻撃を選ぶ。ブロックは常にしない。
    log に (turn, player, kind, keys) を残す。"""
    for _ in range(1500):
        if stop and stop(e):
            return
        d = e.advance()
        assert d is not None, "対戦が想定外に終了した"
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if log is not None:
            log.append((e.s.turn, pl, kind, list(keys)))
        if kind == "main" and cast and pl == cast[0] \
                and f"play:{cast[1]}" in keys:
            e.answer([keys.index(f"play:{cast[1]}")])
        elif kind == "pay_mana":
            e.answer(list(range(len(keys))))
        elif kind == "attack" and attack_with \
                and f"attack:{attack_with}:player" in keys:
            e.answer([keys.index(f"attack:{attack_with}:player")])
        elif kind == "block":
            idx = next((i for i, k in enumerate(keys)
                        if "no_block" in k or k == "pass"), None)
            e.answer([idx] if idx is not None else [0])
        elif choose_defn and kind not in ("main", "charge", "attack",
                                          "block", "pay_mana"):
            hit = [i for i, k in enumerate(keys) if choose_defn in k]
            if hit:
                e.answer([hit[0]])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def test_spell_name_lockdown(rules):
    """呪文型: 破壊した T004 と同名は出せず・攻撃できず・
    ブロックできない。期限切れ後は出せる。"""
    e = setup(rules,
              {"hand": ["T1402"], "mana": ["T008"] * 7, "bz": ["T142"]},
              {"bz": ["T004", "T004"], "hand": ["T004", "T339"],
               "mana": ["T339"] * 3, "shield": ["T001"] * 3},
              seed=524)
    log = []
    # 第1段階: 相手ターン（turn 2）の main まで進め、制限中の状態を見る
    _drive(e, cast=(0, "T1402"), choose_defn="T004",
           attack_with="T142",
           stop=lambda e: any(t == 2 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    # 破壊された1体は墓地、残り1体は場
    assert len([c for c in e.zlist("graveyard", 1)
                if e.s.cards[c].defn == "T004"]) == 1
    assert len([c for c in e.bz_tops(1)
                if e.s.cards[c].defn == "T004"]) == 1
    # 継続効果の名前フィルタは実名に畳まれている
    ces = [ce for ce in e.s.continuous if ce.get("filter")]
    assert ces and all(
        ce["filter"]["filter"]["name"] == "迎撃の盾兵" for ce in ces)
    # 制限中（turn 1）はブロック決定自体が提示されない（唯一の
    # ブロッカーが deny されているため。提示されるのは期限切れ後）
    assert not [1 for t, pl, k, _ in log if k == "block" and t == 1]
    # 相手ターン（turn 2）の main に play:T004 は無い（play:T339 はある）
    main2 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 2]
    assert main2 and all("play:T004" not in ks for ks in main2)
    assert any("play:T339" in ks for ks in main2)
    # 制限中は相手の攻撃決定も提示されない（唯一のクリーチャーが deny）
    assert not [1 for t, pl, k, _ in log
                if k == "attack" and pl == 1 and t == 2]
    # 第2段階: 期限切れ後（turn 4）の main では出せ、turn 3 の
    # ブロック決定には T004 が戻っている
    _drive(e, cast=(0, "T1402"), choose_defn="T004",
           attack_with="T142",
           stop=lambda e: any(t >= 4 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    main4 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 4]
    assert main4 and any("play:T004" in ks for ks in main4)
    blocks3 = [ks for t, pl, k, ks in log if k == "block" and t == 3]
    assert blocks3 and any(any("T004" in key for key in ks)
                           for ks in blocks3)


def test_tamaseed_multicolor_lockdown(rules):
    """タマシード型: 多色 T030 を戻すと同名が出せなくなる。"""
    e = setup(rules,
              {"hand": ["T1403"], "mana": ["T079"] * 3},
              {"bz": ["T030"], "mana": ["T339", "T487", "T001"]},
              seed=525)
    log = []
    _drive(e, cast=(0, "T1403"), choose_defn="T030",
           stop=lambda e: any(t >= 4 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    assert any(e.s.cards[c].defn == "T030"
               for c in e.zlist("hand", 1))  # 手札に戻った
    main2 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 2]
    assert main2 and all("play:T030" not in ks for ks in main2)
    main4 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 4]
    assert main4 and any("play:T030" in ks for ks in main4)


def test_tamaseed_singlecolor_no_lockdown(rules):
    """タマシード型: 単色 T001 を戻しても制限は付かない。"""
    e = setup(rules,
              {"hand": ["T1403"], "mana": ["T079"] * 3},
              {"bz": ["T001"], "mana": ["T001", "T001"]},
              seed=526)
    log = []
    _drive(e, cast=(0, "T1403"), choose_defn="T001",
           stop=lambda e: any(t == 2 and pl == 1 and k == "main"
                              for t, pl, k, _ in log),
           log=log)
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("hand", 1))
    main2 = [ks for t, pl, k, ks in log
             if k == "main" and pl == 1 and t == 2]
    assert main2 and any("play:T001" in ks for ks in main2)
