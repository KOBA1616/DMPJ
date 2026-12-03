"""語彙パイロット第545弾の実カード parse テスト（ラウンド579で登録）。

opponent_hand_play_limit_once_per_turn 家族（gap ラベルの誤記録を是正し、
各カードの実際の未表現条項で解決）2件:
- dmsd20-007 オヴ・シディア ＜サザン.Star＞: 攻撃時「自分のコスト4以下の
  クリーチャー1体につき1枚引く」（dm24ex4-006 の確立形）
- promoy20-cp04 ブランド ＜ガイアール・ゼロ.Star＞: マスターB・A・D 変種の
  opt_reduce（式 min の二値追加軽減＋then: attack_destroy。本弾の拡張）
実挙動は full_rules で実カード同士で固定する。攻撃後破壊の実挙動は
proto 形テスト（T1443、SA 付き型）で固定済み（ブランド自身は SA を
持たないため実カードでは同ターン攻撃ができない）。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_OV = {
    "id": "dmsd20-007", "name": "オヴ・シディア ＜サザン.Star＞",
    "types": ["creature", "evolution"], "civs": ["light"], "cost": 4,
    "power": 6000,
    "races": ["メタリカ", "エンジェル・コマンド・ドラゴン", "レクスターズ"],
    "mana": 1, "keywords": ["double_breaker"], "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["light"]}]},
    "abilities": [
        {"kind": "trigger", "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "repeat",
              "times": {"count": {"zone": "bz", "owner": "you",
                                  "filter": {"types": ["creature"],
                                             "cost_le": 4}}},
              "body": [{"op": "draw", "count": 1}]}]}],
    "text": "スター進化：レクスターズまたは光のクリーチャー１体の上に置く。（このクリーチャーが離れる時、かわりに一番上のカードが離れる）\nW・ブレイカー（このクリーチャーはシールドを２つブレイクする）\nこのクリーチャーが攻撃する時、自分のコスト４以下のクリーチャー１体につき、カードを１枚引く。",
}

AMOUNT_EXPR = {"sum": [3, {"mul": [3, {"min": [
    {"turn_count": {"kind": "summon", "owner": "you",
                    "filter": {"types": ["creature"], "civs": ["fire"]}}},
    1]}]}]}

FORM_BRAND = {
    "id": "promoy20-cp04", "name": "ブランド ＜ガイアール・ゼロ.Star＞",
    "types": ["creature", "evolution"], "civs": ["fire"], "cost": 10,
    "power": 8000,
    "races": ["ビートジョッキー", "レクスターズ"], "mana": 1,
    "keywords": ["double_breaker"], "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["fire"]}]},
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"opt_reduce": {"amount": AMOUNT_EXPR,
                                "then": "attack_destroy",
                                "floor": 0}}}],
    "text": "このクリーチャーを、コストを３少なくし、さらに、このターン自分の他の火のクリーチャーを召喚していれば、追加で３少なくして召喚してもよい。そうしたら、このターンこのクリーチャーが攻撃する時、その攻撃の後でこのクリーチャーを破壊する。ただし、コストは０以下にはならない。\nスター進化：レクスターズまたは火のクリーチャー１体の上に置く。（このクリーチャーが離れる時、かわりに一番上のカードが離れる）\nW・ブレイカー（このクリーチャーはシールドを２つブレイクする）",
}


def test_ov_registered_form():
    d = find(CONV, "dmsd20-007")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_OV
    assert d["source"]["aliases"] == ["dmrp17-012", "dmrp17-coro06"]


def test_brand_registered_form():
    d = find(CONV, "promoy20-cp04")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_BRAND
    assert "aliases" not in d["source"]


def test_ov_attack_draws_per_small_creature():
    """実カードのオヴ・シディアが攻撃する時、自分のコスト4以下の
    クリーチャー（自身＋コダマンマGS×2＝3体）につき3枚引く。
    コスト5のパルフェル・トリセラティは数えない。"""
    e = setup(full_rules(),
              {"bz": ["dmsd20-007", "dm24ex3-tf44", "dm24ex3-tf44",
                      "dm24ex4-006"],
               "hand": [], "shield": ["T001"]},
              {"shield": ["T001"] * 3, "bz": []})
    hand_before = None
    attacked = False
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if attacked and e.s.active == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" \
                and "attack:dmsd20-007:player" in keys:
            hand_before = len(e.zlist("hand", 0))
            e.answer([keys.index("attack:dmsd20-007:player")])
            attacked = True
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert attacked and hand_before is not None
    assert len(e.zlist("hand", 0)) == hand_before + 3


def _drive_brand(e, want_play):
    """charge は pass し続け、最初の main 決定で play:promoy20-cp04 の
    有無を判定する。want_play なら reduce 召喚まで進める。"""
    played = False
    saw_main = False
    for _ in range(900):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and e.s.active == 0 and not saw_main:
            saw_main = True
            if want_play:
                assert "play:promoy20-cp04" in keys
                e.answer([keys.index("play:promoy20-cp04")])
                played = True
            else:
                assert "play:promoy20-cp04" not in keys
                e.answer([keys.index("pass")])
                break
        elif d["kind"] == "choose_cards" and "reduce" in keys:
            e.answer([keys.index("reduce")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif played and any(e.s.cards[c].defn == "promoy20-cp04"
                            for c in e.zlist("bz", 0)):
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return saw_main, played


def test_brand_reduce_summon_with_seven_mana():
    """実カードのブランドは火マナ7つで軽減召喚できる
    （履歴なしの基本軽減3で実コスト7）。"""
    e = setup(full_rules(),
              {"hand": ["promoy20-cp04"], "bz": ["dm24ex3-tf44"],
               "mana": ["dm24ex3-tf44"] * 7,
               "shield": ["T001"]},
              {"shield": ["T001"] * 3}, deck_size=40)
    saw_main, played = _drive_brand(e, want_play=True)
    assert saw_main and played
    assert any(e.s.cards[c].defn == "promoy20-cp04"
               for c in e.zlist("bz", 0))


def test_brand_not_playable_with_six_mana():
    """対照: 火マナ6つでは軽減後コスト7に届かず召喚できない。
    main 決定を出現させるため、プレイ可能なコダマンマGSも手札に置く
    （ブランドがプレイ不可だと main の選択肢から外れる）。"""
    e = setup(full_rules(),
              {"hand": ["promoy20-cp04", "dm24ex3-tf44"],
               "bz": ["dm24ex3-tf44"],
               "mana": ["dm24ex3-tf44"] * 6,
               "shield": ["T001"]},
              {"shield": ["T001"] * 3}, deck_size=40)
    saw_main, played = _drive_brand(e, want_play=False)
    assert saw_main and not played
