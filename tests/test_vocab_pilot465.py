"""語彙パイロット第465弾: entering_replacement_dynamic_cost
（pure 2件・同一カード2版）— ドリフト（登録済み
26-s003 / dm26sd1-i011 の出場置換の確立形＋replace
の if での動的比較）。

センサス（rejects 1,851件を取り直し）: pure
1,705件（959家族）/ multi 128件 / 空 gaps 18件。
範囲外の内訳: gr_summon 147 / aura 108（範囲外の
指定あり）/ hyperdimensional_zone 105 / dragheart
45 / psychic_filter 45 / hyperdimensional_summon
41 / out_of_game 23 / duelist_link 20 /
outside_game 12 / pandora_shift 4。在範囲の pure
家族はすべて4件以下のロングテール。第450〜464弾で
個別評価して見送った候補群と残置群（dm27-051 の
発生源紐づけ、dmr09-v01 の複合、
broken_shields_no_s_trigger＝発生源紐づけ系）は
覆す根拠が無く再提案しない。本弾で新たに個別評価
して見送った候補:
- fortress_type（dmr16g-030 / dmr16s-031、同一
  カード2版、partial 骨格完備）: 数える対象の
  カードタイプ「フォートレス」は公式データ上
  ドラグハート・フォートレス（範囲外）のみが持ち、
  エンジンの型体系にフォートレス型は無い（g_castle
  は城の別マーカー、第176弾）。登録しても条項が
  恒常的に死ぬ＝近似になるため見送り。
- trigger_when_tapped_by_mugen_climb
  （dmrp16-073 / dmrp16-091）: ムゲンクライムの
  支払いタップはイベント化されていない直接の状態
  変更で、原因（cause）の照合機構も無い。新機構が
  要るため見送り。
- discard_replacement_summon（dm23sd1-004 /
  dm24ex3-rp1s08）: partial が骨格完備でない／
  同型でない。
- zone_lock 系（graveyard_lock / mana_zone_lock /
  zone_lock）: 全体ロックは新機構、partial は
  大半が素行、sasageru 併用行あり。
- player_attack_protection（dmrp21-7a /
  dm23rp1-2b）: 片行は partial 空の素行で、
  誘発・フィルタも異なる。
- opponent_hand_play_limit_once_per_turn
  （dmsd20-007 / promoy20-cp04）: gap 名が両行の
  文面と全く対応しない誤ラベル（未構築条項は
  行ごとに別機構）。両行とも素行。
- reveal_top_conditional_put: partial が使えず
  超次元隣接。

選定: entering_replacement_dynamic_cost
（pure 2件 = PP-「P」の2版）。partial の注記
「cost_of が event.subject を引けないため表せない」
は古い記録で、selectors._expr_refs は
「event.<キー>」参照に正式対応済み（expr-event-ref
基盤）。出場置換の骨格 replace {when: {event:
move, to: bz, subject: {owner: opp, filter:
{types: [creature]}}}} は登録済み 26-s003
聖鎧亜キング・アルカディアス / dm26sd1-i011
単騎連射 マグナムの確立形で、replace の if 自体も
先例あり（dm06-041 等）。本弾の条件は
cmp [{cost_of: event.subject}, '>',
{count: {zone: mana, owner: opp}}] を if に
置くだけ＝第455〜457・462〜464弾と同じ
「注記が古いドリフト」の型。
対象2件（同一カード PP-「P」: 自然 / コスト3 /
パワー3000 / 種族 ハンター, エイリアン,
テクノ・サムライ、mana 1、keywords なし。
種族の表記順は版ごとの公式順で partial も
それに従う〔正本: ハンター/エイリアン/
テクノ・サムライ、alias 版: エイリアン/
ハンター/テクノ・サムライ〕。提出形は正本
partial の順を使う）:
- dm26ex4-cho027（**正本**。identity 実測で
  canon は自身、aliases_for は
  [dm25ex3-rp3006, dm25rp3-006, promoy25-116]）
- dm25ex3-rp3006（alias 行。canon は
  dm26ex4-cho027、aliases_for は []。partial の
  source.aliases は [dm25rp3-006, promoy25-116]）
両行とも partial は骨格完備（text は公式全文、
超魂X の付与 trigger が構築済みで、本 gap の
replace だけが未解決）。補完は abilities のみ
（replace を文面順どおり trigger の前に挿入）。
ラウンド499は正本 dm26ex4-cho027 のみ提出し、
dm25ex3-rp3006 は alias 畳み込みになる見込み
（+1新規 +1畳み込み）。

結論はドリフト（追加語彙・エンジン・defs・
スキーマ変更なし。新規の状態フィールドも無い）。
置換は任意ではない（文面に「てもよい」が無い）
ため optional は付けない（26-s003 と同じ）。
rust_stamp は第445弾起因で stale のまま据え置き
＝Python のみ動作。

identity 実測: 上記のとおり。rule_convert.split:
両行とも None（定型所有なし＝登録ブロッカー
なし）。対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml の
いずれにも未登録（選定段階で照合済み。
第456弾の教訓）。

proto: T1286（正本型）。判別役は既存 proto を
流用: T004（コスト3クリーチャー）/ T001
（コスト2クリーチャー兼マナ・デッキの詰め物）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    DefError, load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

# ---------- 形（登録済み 26-s003 / dm26sd1-i011 と同骨格） ----------

REPLACE = {
    "kind": "replace",
    "when": {"event": "move", "to": "bz",
             "subject": {"owner": "opp",
                         "filter": {"types": ["creature"]}}},
    "if": {"cmp": [{"cost_of": "event.subject"}, ">",
                   {"count": {"zone": "mana", "owner": "opp"}}]},
    "instead": [{"op": "move", "select": {"ref": "event.subject"},
                 "to": "mana", "reason": "put"}]}

# partial で構築済みの超魂X 付与 trigger（そのまま使う）
TRIGGER = {
    "kind": "trigger",
    "when": {"event": "turn_end", "player": "opp"},
    "effect": [{"op": "if",
                "cond": {"not": {"exists": {
                    "zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"],
                               "tapped": True}}}},
                "then": [{"op": "may", "body": [
                    {"op": "mana_put",
                     "select": {"zone": "deck", "owner": "you",
                                "from_top": 2, "count": "all"}},
                    {"op": "move",
                     "select": {"zone": "mana", "owner": "you",
                                "count": 1},
                     "to": "hand", "reason": "put"}]}]}],
    "choukon": True}

NAME = "PP-「P」"
TEXT = ("相手のマナゾーンにあるカードの枚数よりコストが大きい"
        "相手のクリーチャーが出る時、相手はかわりにその"
        "クリーチャーをマナゾーンに置く。\n"
        "超魂X（これがクリーチャーの下にあれば、その"
        "クリーチャーにも以下の能力を与える）\n"
        "相手のターンの終わりに、相手のタップしている"
        "クリーチャーがなければ、自分の山札の上から２枚を"
        "マナゾーンに置いてもよい。そうしたら、カードを"
        "１枚、自分のマナゾーンから手札に戻す。")
FORM = {"name": NAME, "types": ["creature"], "civs": ["nature"],
        "cost": 3, "power": 3000,
        "races": ["ハンター", "エイリアン", "テクノ・サムライ"],
        "mana": 1, "text": TEXT,
        "abilities": [REPLACE, TRIGGER]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot465_proto_parse(rules):
    a = proto_card("T1286")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "abilities"):
        assert a[k] == FORM[k], ("T1286", k)
    assert "keywords" not in a
    parse_card(copy.deepcopy(a), TABLES)


def test_pilot465_form_parse():
    for cid in ("dm26ex4-cho027", "dm25ex3-rp3006"):
        d = parse_card(copy.deepcopy({"id": cid, **FORM}), TABLES)
        assert REPLACE in d.abilities
        trigs = [a for a in d.abilities if a["kind"] == "trigger"]
        assert len(trigs) == 1
        assert trigs[0]["choukon"] is True
        assert trigs[0]["when"] == {"event": "turn_end",
                                    "player": "opp"}
        assert d.keywords == []


def test_pilot465_def_errors():
    cases = []

    def bad(mutate):
        form = {"id": "dmx-x", **copy.deepcopy(FORM)}
        mutate(form)
        cases.append(form)

    # when の event は既知のイベントだけ
    bad(lambda f: f["abilities"][0]["when"].update(
        {"event": "explode"}))
    # when の to は既知のゾーンだけ
    bad(lambda f: f["abilities"][0]["when"].update(
        {"to": "sideboard"}))
    # instead の op は既知の op だけ
    bad(lambda f: f["abilities"][0]["instead"][0].update(
        {"op": "explode"}))
    # instead の move の行き先は既知のゾーンだけ
    bad(lambda f: f["abilities"][0]["instead"][0].update(
        {"to": "sideboard"}))
    # cmp の演算子は既知のものだけ
    bad(lambda f: f["abilities"][0]["if"].update(
        {"cmp": [{"cost_of": "event.subject"}, "><",
                 {"count": {"zone": "mana", "owner": "opp"}}]}))
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- ドライバ ----------

def _drive(e, on_dec, limit=4000):
    for _ in range(limit):
        if e.s.result is not None:
            return "result"
        d = e.advance()
        if d is None:
            return "done"
        r = on_dec(e, d)
        if r == "stop":
            return "stopped"
        if r == "ok":
            continue
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            e.answer(list(range(min(d.get("max", 1),
                                    len(d["options"])))))
        elif d["kind"] in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("driver limit reached")


# ---------- 出場シナリオ ----------

def _entry_scenario(rules, source, entering, enter_player,
                    opp_mana):
    """source が真なら p0 の bz に T1286 を置く。
    構築直後（判断が何も保留されていない時点）に、
    enter_player の手札の entering を bz へ ev_task
    で注入する（第128弾の作法＝支払いを介さない
    出場。コストと相手マナ枚数を独立に振れる）。
    main 判断の保留中に push すると、保留判断への
    回答がイベントタスクの answer 枠に書かれて
    置換の ask と混線するため、この形にする。
    opp_mana は p1 のマナ枚数。
    戻り値: (engine, entering の cid)。"""
    p0 = {"deck": ["T001"] * 15}
    p1 = {"deck": ["T001"] * 15, "mana": ["T001"] * opp_mana}
    if source:
        p0["bz"] = ["T1286"]
    if enter_player == 0:
        p0["hand"] = [entering]
    else:
        p1["hand"] = [entering]
    e = scenario.build(rules, {"p0": p0, "p1": p1,
                               "filler": "T001", "seed": 1,
                               "deck_size": 20})
    card = next(c for c in e.zlist("hand", enter_player)
                if e.s.cards[c].defn == entering)
    e._push(e.ev_task([{"ev": "move",
                        "subject": e.s.ref(card),
                        "to": "bz", "reason": "summon"}]))

    def on_dec(e, d):
        if e.s.cards[card].zone in ("bz", "mana"):
            return "stop"
        if d["kind"] == "choose_replacement":
            keys = [o["key"] for o in d["options"]]
            hit = [i for i, k in enumerate(keys)
                   if k.startswith("replace:")]
            if hit:
                e.answer([hit[0]])
                return "ok"
        return None

    _drive(e, on_dec)
    assert e.s.cards[card].zone in ("bz", "mana")
    return e, card


def test_1286_cost_above_opp_mana_goes_to_mana(rules):
    """本ケース: 相手のマナ2枚の時にコスト3の相手
    クリーチャーが出る時（3 > 2）、かわりに相手の
    マナゾーンに置かれる。"""
    e, card = _entry_scenario(rules, True, "T004", 1, 2)
    assert e.s.cards[card].zone == "mana"
    assert card in e.zlist("mana", 1)   # 出した側のマナ
    assert card not in e.zlist("bz", 1)
    assert len(e.zlist("mana", 1)) == 3


def test_1286_small_cost_above_opp_mana_goes_to_mana(rules):
    """本ケース（別コスト）: 相手のマナ1枚の時に
    コスト2が出る時（2 > 1）も置換される。"""
    e, card = _entry_scenario(rules, True, "T001", 1, 1)
    assert e.s.cards[card].zone == "mana"
    assert card in e.zlist("mana", 1)
    assert card not in e.zlist("bz", 1)


def test_1286_cost_equal_opp_mana_enters(rules):
    """判別: コスト == 相手のマナ枚数（3 == 3）は
    「より大きい」ではないので置換されず出る。"""
    e, card = _entry_scenario(rules, True, "T004", 1, 3)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 1)


def test_1286_cost_below_opp_mana_enters(rules):
    """判別: コスト < 相手のマナ枚数（3 < 5）は
    置換されず出る。"""
    e, card = _entry_scenario(rules, True, "T004", 1, 5)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 1)


def test_no_source_enters_normally(rules):
    """判別: 発生源が無ければ、コスト > マナ枚数
    でも通常どおり出る。"""
    e, card = _entry_scenario(rules, False, "T004", 1, 2)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 1)


def test_1286_own_creature_enters_normally(rules):
    """判別: subject {owner: opp} — 持ち主自身の
    クリーチャーが出る時は、相手のマナ枚数より
    コストが大きくても置換されない。"""
    e, card = _entry_scenario(rules, True, "T004", 0, 2)
    assert e.s.cards[card].zone == "bz"
    assert card in e.zlist("bz", 0)
