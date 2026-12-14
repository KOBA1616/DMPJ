# -*- coding: utf-8 -*-
"""第896弾: op become（選んだクリーチャーになる。特性コピー）— 新規語彙。

選定（rejects 626件を再センサス。統合作業ブランチ、HEAD aa3c850b 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 106、aura 109、
  dragheart 45、hyperdimensional_summon 42、psychic_filter 27、
  out_of_game 23、duelist_link 20、outside_game 12、pandora_shift 4、
  reversal_strike_hyperdimensional 2、dragheart_equip 2、
  hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、dragheart_from_hyperspatial 1、aura_filter 1、
  outside_game_pack 1、outside_game_music 1。
- victory_icon_filter / climax_dorongo は rejects から消滅済み。
- copy_abilities (2): 非均一で見送り継続。
- master_j_tornado (2): 同一カード2行だが GR召喚3回を含むため範囲外。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- venue_reference (2): partial null・text 空で見送り。
- ignore_spell_effects + infinite_cost_power (2行、多重): partial null・
  名前無しで見送り。
- ore_evolution (1): 物理ギミックで見送り。
- soul_evolution (1): ソウル共有の進化照合は別機構のため見送り。
- trigger_negation (1) / effect_negation (1) /
  cancel_spell_effect_on_cast (1): negate 系は非均一のため見送り継続。
- shield_deck_swap (1): ゾーン交換の新 op が要るため見送り。
- enters_replacement (1): 超次元条項を含むため範囲外。
- wd_field (1): WDフィールドの反転機構のため見送り継続。
- cast_via_named (1): 詠唱経路の記録が要るため見送り。
- double_power (1): 第2条項が他カードのテキスト改変のため見送り。
- battle_power_external_count (1): 実在のチャンネル登録者数のため見送り。
- janken_text_filter (1): ガチンコ・ジャッジのみ解禁の方針のため見送り。
- oni_time (1): 鬼タイム自体が未実装の上に pure 1 のため見送り。
- next_kirifudash_cost_reduction (1): 次回キリフダッシュ軽減の単発機構
  のため見送り。
- keep_selection_destroy_rest (1): dm25rp4-025。選んで残りを動かす新選択形
  だが pure 1のため見送り。候補として残す。
- 第894・895弾の copy_creature 却下（「特性コピーで重い」）を覆す新証拠:
  (1) op_reveal_until が既存、(2) 期間 end_of_turn／until_next_opp_turn_end
  が既存（converted 内 18件）、(3) ce カスタムキーの先例 op_no_lose、
  (4) abilities() の gain／add_from（ダイナモ）先例、(5) chars の
  テンプレートキャッシュは s.continuous が非空なら迂回され、chars_scope は
  読取専用区間のため陳腐化しない、(6) 接点は2箇所のみ（特性の基本
  テンプレート＋能力の基本列）で、1つの _copy_of ヘルパーに集約できる。

結論（新規語彙）:
- op `become {select, duration?}`（@op 登録で OP_ARGS→defs 検証→schema
  生成へ自動反映。defs Checker で select の count は 1 か省略のみ）。
- 解決時にモデルの印刷特性をスナップショットする（fdef の name／power／
  cost／civs／types／races／keywords／abilities 深いコピー／crystal_soul。
  生成時固定。モデルの継続的効果は写さない）。ce は {"copy": snapshot,
  "mod": {}, "affected": [self の ref], duration, controller, src}
  （op_no_lose と同形）。
- core._copy_of(cid) は bz にある間だけスナップショットを返し、_chars_calc_body
  の先頭で基本テンプレートの各欄を置き換えてから own statics を集める＋
  abilities() で印刷能力の基本列をスナップショットの能力に置き換える
  （ゲートはコピー側の状態で評価。gain／超魂X の付与はそのまま上乗せ）。
- filter_match は通常経路で chars を読むため、名前・種族・タイプの絞り込みは
  コピー後の特性で照合される（base=True の再帰回避経路だけ印刷値のまま）。
- 新規 state フィールドなし。Rust は従来どおり stale（ce は既存の list
  フィールド）。
- proto T1925（become 誘発型）/T1926（モデルA：power 5000・ブロッカー・
  攻撃時ドロー）/T1927（モデルB：power 1000・常在型 power +2000）/
  T1928（めくり become 型）/T1929（モデルC：power 3000）/
  T1930（呪文型めくり外れ）。
  次の番号: パイロット897 / プロト T1931。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

BECOME_A = [{
    "op": "become",
    "select": {"zone": "bz", "owner": "opp",
               "filter": {"types": ["creature"]}},
    "duration": "until_next_opp_turn_end",
}]

FORM_1925 = {
    "id": "T1925", "name": "試験・become誘発型",
    "types": ["creature"], "civs": ["water"],
    "cost": 4, "power": 1000, "races": ["サイバーロード"], "mana": 1,
    "abilities": [{
        "kind": "trigger",
        "when": {"event": "move", "to": "bz", "subject": "self"},
        "effect": copy.deepcopy(BECOME_A),
    }],
    "text": ("このクリーチャーが出た時、相手のクリーチャーを１体選ぶ。次の相手の"
             "ターンの終わりまで、このクリーチャーはその選んだクリーチャーになる。"
             "（第896弾）"),
}

FORM_1926 = {
    "id": "T1926", "name": "試験・モデルA",
    "types": ["creature"], "civs": ["fire"],
    "cost": 5, "power": 5000, "races": ["テスト"], "mana": 1,
    "keywords": ["blocker"],
    "abilities": [{
        "kind": "trigger",
        "when": {"event": "block", "subject": "self"},
        "effect": [{"op": "draw", "count": 1}],
    }],
    "text": "ブロッカー。このクリーチャーがブロックした時、カードを１枚引く。（第896弾）",
}

FORM_1927 = {
    "id": "T1927", "name": "試験・モデルB",
    "types": ["creature"], "civs": ["nature"],
    "cost": 2, "power": 1000, "races": ["テスト2"], "mana": 1,
    "abilities": [{
        "kind": "static", "affects": "self", "mod": {"power": 2000},
    }],
    "text": "このクリーチャーのパワーを＋2000する。（第896弾）",
}

FORM_1928 = {
    "id": "T1928", "name": "試験・めくりbecome型",
    "types": ["creature"], "civs": ["water", "nature"],
    "cost": 2, "power": 1000,
    "races": ["サイバーロード", "ビーストフォーク"], "mana": 1,
    "abilities": [{
        "kind": "trigger",
        "when": {"event": "battle", "subject": "self"},
        "effect": [
            {"op": "reveal_until", "filter": {"types": ["creature"]},
             "as": "revealed"},
            {"op": "become", "select": {"ref": "revealed"},
             "duration": "end_of_turn"},
            {"op": "move", "select": {"ref": "revealed"},
             "to": "graveyard", "reason": "discard"},
            {"op": "move", "select": {"ref": "revealed_rest"},
             "to": "graveyard", "reason": "discard"},
        ],
    }],
    "text": ("このクリーチャーがバトルする時、自分の山札の上から、クリーチャーが"
             "出るまでカードを表向きにする。そのターンの終わりまで、このクリーチャー"
             "は、表向きにされたクリーチャーになる。表向きにしたカードをすべて墓地に"
             "置く。（第896弾）"),
}

FORM_1929 = {
    "id": "T1929", "name": "試験・モデルC",
    "types": ["creature"], "civs": ["fire"],
    "cost": 3, "power": 3000, "races": ["テスト"], "mana": 1,
    "text": "",
}

FORM_1930 = {
    "id": "T1930", "name": "試験・めくり外れ呪文型",
    "types": ["spell"], "civs": ["water"], "cost": 1,
    "spell": [{"op": "draw", "count": 1}],
    "text": "カードを１枚引く。（第896弾）",
}

FORMS = {"T1925": FORM_1925, "T1926": FORM_1926, "T1927": FORM_1927,
         "T1928": FORM_1928, "T1929": FORM_1929, "T1930": FORM_1930}


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _cid(e, defn):
    return next(i for i, c in enumerate(e.s.cards) if c.defn == defn)


def _play_choosing(e, play_key, substr, player=0, limit=500):
    """play_key をメインで選び、選ぶ決定では substr を含む選択肢を選ぶ
    （複数候補がある時の become の選択用）。次の main/attack/charge
    決定で止める。"""
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] in ("main", "attack", "charge"):
            return d
        if play_key and d["kind"] == "main" and d["player"] == player \
                and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
            continue
        if "choose" in d["kind"]:
            pick = [i for i, k in enumerate(keys) if substr in k]
            assert pick, f"no {substr} option in {keys}"
            e.answer([pick[0]])
            continue
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{play_key} not offered")


def _drive(e, want_key=None, player=0, limit=500):
    """want_key をメインで選ぶまで進め、選んだら解決後の決定で止める
    （第771弾の _drive と同型）。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if want_key and d["kind"] == "main" and d["player"] == player \
                and want_key in keys:
            e.answer([keys.index(want_key)])
            return e.advance()
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError(f"{want_key} not offered")


def _settle(e, limit=300):
    for _ in range(limit):
        d = e.advance()
        if d is None or d["kind"] in ("main", "attack", "charge"):
            return d
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return None


def _pass_turns(e, n, limit=800):
    """n ターン分だけ進める（自分のターン→相手のターン→…）。"""
    start = e.s.turn
    for _ in range(limit):
        if e.s.turn >= start + n:
            return
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("turns did not pass")


def _to_attack(e, limit=300):
    for _ in range(limit):
        d = e.advance()
        if d is None:
            return None
        if d["kind"] == "attack":
            return d
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("attack not offered")


def _do_battle(e, key):
    """第122弾の do_battle と同型。攻撃を宣言し、ブロックされずに戦闘まで進める。"""
    d = _to_attack(e)
    keys = [o["key"] for o in d["options"]]
    e.answer([keys.index(key)])
    d = e.advance()
    if d is not None and d["kind"] == "block":
        keys = [o["key"] for o in d["options"]]
        e.answer([keys.index("no_block")])
        d = e.advance()
    while d is not None and d["kind"] not in ("charge", "main", "attack"):
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        d = e.advance()
    return d


# ---------- 形 ----------

def test_pilot896_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot896_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot896_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot896_bad_become_rejected():
    bad = copy.deepcopy(FORM_1925)
    bad["abilities"][0]["effect"][0]["select"]["count"] = 2
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1925)
    del bad["abilities"][0]["effect"][0]["select"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1925)
    bad["abilities"][0]["effect"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1925)
    bad["abilities"][0]["effect"][0]["extra"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot896_become_copies_characteristics(rules):
    """T1925 が出て T1926 を選ぶと、パワー・名前・種族・ブロッカーが写る。"""
    e = setup(rules, {"hand": ["T1925"],
                      "mana": ["T1930"] * 4},
              {"bz": ["T1926"]}, seed=896)
    _drive(e, "play:T1925")
    _settle(e)
    ch = e.chars_ro(_cid(e, "T1925"))
    assert ch["power"] == 5000
    assert ch["name"] == "試験・モデルA"
    assert ch["races"] == ["テスト"]
    assert "blocker" in ch["keywords"]
    assert ch["cost"] == 5


def test_pilot896_become_copies_static_power(rules):
    """モデルの常在型（power +2000）も写る。T1927 は 1000＋2000＝3000。"""
    e = setup(rules, {"hand": ["T1925"],
                      "mana": ["T1930"] * 4},
              {"bz": ["T1927"]}, seed=896)
    _drive(e, "play:T1925")
    _settle(e)
    ch = e.chars_ro(_cid(e, "T1925"))
    assert ch["power"] == 3000
    assert ch["name"] == "試験・モデルB"
    assert ch["races"] == ["テスト2"]


def test_pilot896_become_copied_trigger_fires(rules):
    """コピーしたブロック時ドローが、相手ターンのブロックで誘発する。
    （until_next_opp_turn_end のコピーは自分の次の攻撃まで残らないため、
    相手ターンに発火するブロック誘発で検証する。abilities() に写った
    能力があることも直接確認する。）"""
    e = setup(rules, {"hand": ["T1925"],
                      "mana": ["T1930"] * 4},
              {"bz": ["T1926", "T001"]}, seed=896)
    _play_choosing(e, "play:T1925", "T1926")
    _settle(e)
    c = _cid(e, "T1925")
    assert any(ab["kind"] == "trigger" and ab["when"] == {"event": "block", "subject": "self"}
               for _, ab in e.abilities(c, "trigger"))
    assert e.chars_ro(c)["power"] == 5000
    # 相手ターン：T001 がプレイヤーを攻撃し、T1925 でブロックする。
    # ターン3の charge 決定が出たところで止める（手札はその時点で
    # ターン3のドロー1枚＋ブロック誘発のドロー1枚＝2枚）。
    for _ in range(300):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        if e.s.turn >= 3 and d["kind"] in ("main", "attack", "charge"):
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 1 and "attack:T001:player" in keys:
            e.answer([keys.index("attack:T001:player")])
            continue
        if d["kind"] == "block":
            blk = [i for i, k in enumerate(keys) if "T1925" in k]
            assert blk, f"no T1925 block option in {keys}"
            e.answer([blk[0]])
            continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
            continue
        e.answer(list(range(d.get("min", 0))))
    # 手札はターン3のドロー1枚＋ブロック誘発のドロー1枚＝2枚。
    assert len(e.zlist("hand", 0)) == 2
    assert _zone_defns(e, "bz", 0) == ["T1925"]
    # 攻撃した T001 はバトルで破壊され、モデル T1926 は残る。
    assert _zone_defns(e, "bz", 1) == ["T1926"]
    assert _zone_defns(e, "graveyard", 1) == ["T001"]


def test_pilot896_become_name_filter(rules):
    """コピー後は名前での絞り込みがモデルの名前に一致し、自分の名前には一致しない。"""
    e = setup(rules, {"hand": ["T1925"],
                      "mana": ["T1930"] * 4},
              {"bz": ["T1926"]}, seed=896)
    _drive(e, "play:T1925")
    _settle(e)
    c = _cid(e, "T1925")
    assert e.filter_match(c, {"name_has": "モデルA"})
    assert not e.filter_match(c, {"name_has": "become誘発型"})


def test_pilot896_become_no_target_noop(rules):
    """相手のクリーチャーが無ければ何も起きず、自分のまま残る。"""
    e = setup(rules, {"hand": ["T1925"],
                      "mana": ["T1930"] * 4},
              {}, seed=896)
    _drive(e, "play:T1925")
    _settle(e)
    ch = e.chars_ro(_cid(e, "T1925"))
    assert ch["power"] == 1000
    assert ch["name"] == "試験・become誘発型"


def test_pilot896_become_expires_next_opp_turn_end(rules):
    """until_next_opp_turn_end: 相手ターンの終わりでコピーが解ける。"""
    e = setup(rules, {"hand": ["T1925"],
                      "mana": ["T1930"] * 4},
              {"bz": ["T1926"]}, seed=896)
    _drive(e, "play:T1925")
    _settle(e)
    assert e.chars_ro(_cid(e, "T1925"))["power"] == 5000
    _pass_turns(e, 2)
    ch = e.chars_ro(_cid(e, "T1925"))
    assert ch["power"] == 1000
    assert ch["name"] == "試験・become誘発型"


def test_pilot896_reveal_become(rules):
    """T1928 がバトルすると、めくりのクリーチャーになり、めくった札は
    すべて墓地へ行く。コピー前（1000）では T001（2000）に負けるが、
    コピー後（3000）では勝つ。コピーは end_of_turn で切れるため、
    バトル中のパワーは勝敗で観測する（_do_battle 復帰時はターン2で
    既に期限切れ）。"""
    e = setup(rules, {"bz": ["T1928"],
                      "deck": ["T1930", "T1929"]},
              {"bz": ["T001"]}, seed=896)
    # new_game は山札をシャッフルするため、上2枚を手で固定する（第147弾と同型）。
    z = e.s.zones["deck"][0]
    tops = []
    for defn in ("T1930", "T1929"):
        cid = next(c for c in z if e.s.cards[c].defn == defn)
        z.remove(cid)
        tops.append(cid)
    e.s.zones["deck"][0] = tops + z
    e.s.cards[e.bz_tops(1)[0]].tapped = True
    _do_battle(e, "attack:T1928:T001")
    # バトルに勝った（コピー後の 3000 で T001 の 2000 を上回った）証拠：
    # T1928 が残り、T001 が破壊され、めくった2枚が墓地にある。
    assert _zone_defns(e, "bz", 0) == ["T1928"]
    assert _zone_defns(e, "bz", 1) == []
    assert _zone_defns(e, "graveyard", 0) == ["T1929", "T1930"]
    assert _zone_defns(e, "graveyard", 1) == ["T001"]
    # コピーはそのターンの終わりで切れている（復帰時はターン2）。
    ch = e.chars_ro(_cid(e, "T1928"))
    assert ch["power"] == 1000
    assert ch["name"] == "試験・めくりbecome型"
