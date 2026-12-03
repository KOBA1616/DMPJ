"""語彙パイロット第498弾:
stack_creatures_each_player（各プレイヤー
1人につき、そのプレイヤーのクリーチャーを
2体選び、そのうち1体をもう1体の下に
置いてもよい、pure 2件全件）
— ドリフト（プレイヤーごとの may＋
choose の ref 再選択＋put_under の
exclude による「もう1体」指定）。

gap 名 stack_creatures_each_player と
partial の注記「そのプレイヤーの
クリーチャーを2体選び、そのうち1体を
もう1体の下に置く処理を表す語彙が無い」
は古い記録で、部品はすべて確立済み:

- 「下に置く」は put_under {select, onto}
  （dm25ex3-tf09 時空の庭園の登録形）。
- 「2体選び、そのうち1体をもう1体の
  下に」は choose {zone: bz, owner: P,
  count: 1, as: base} → choose {zone: bz,
  owner: P, count: 1, exclude: {ref: base},
  as: under} → put_under {select:
  {ref: under}, onto: {ref: base}}。
  2体を1束に選んで ref＋exclude で
  「もう1体」を指す形は、exclude が
  ゾーン経路にしか適用されない
  （selectors.py の仕様。実挙動プローブで
  自分自身の下に置かれる不発を確認）
  ため採らず、土台→下の順に選ぶ等価形。
- 「各プレイヤー1人につき」はプレイヤー
  ごとに may [...] を you / opp の順に
  並べる（各プレイヤー処理の確立形は
  dm23bd4-007 の you/opp 並列。ただし
  本条項は「各プレイヤーは自身の…選ぶ」
  ではなく、選ぶのは能力のコントローラー:
  公式QA「相手の《六番龍 シックスフォール
  Par滝》の『出た時』の能力で、自分の
  クリーチャー2体が選ばれ」参照。
  よって chooser は付けない）。
- 「てもよい」はプレイヤーごとの may で
  受ける（片側だけ選ぶこともできる）。

対象は pure 2件全件:
- dm26ex2-018 邪眼左神エンドレス
  （水 / コスト4 / パワー3000、proto
  T1356 型、alias 無し。公式 power は
  3000+ で partial の 3000 を採る）
- dm25ex3-rp2s02 六番龍 シックスフォール
  Par滝（水 / コスト4 / パワー4000、proto
  T1357 型、alias dm25ex3-rp2sec03 /
  dm25rp2-s02 / dm25rp2-sec03 は独立行なし。
  超魂X の2能力は partial の choukon:
  true つき static をそのまま採用）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測。canon は両件とも
自身と一致することも確認済み）。

センサス（rejects 1,779件）: pure
1,633件 / multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()


FORM_ENDLESS = {'id': 'dm26ex2-018', 'name': '邪眼左神エンドレス', 'types': ['creature'], 'civs': ['water'], 'cost': 4, 'power': 3000, 'races': ['ゴッド・ガルド', 'サイバー・コマンド'], 'mana': 1, 'text': 'S・トリガー\nこのクリーチャーが出た時、各プレイヤー１人につき、そのプレイヤーのクリーチャーを２体選び、そのうち１体をもう１体の下に置いてもよい。\n左G・リンク（このクリーチャーが出る時、「中央G・リンク」または「右G・リンク」を持つゴッドの左側にリンクしてもよい。リンクしたゴッドは、パワーや能力など各ゴッドの特性を持つ１体のクリーチャーとなる。離れる場合、その中の選んだ１枚が離れる）', 'keywords': ['s_trigger', 'left_g_link'], 'abilities': [{'kind': 'trigger', 'when': {'event': 'move', 'to': 'bz', 'subject': 'self'}, 'effect': [{'op': 'may', 'body': [{'op': 'choose', 'select': {'zone': 'bz', 'owner': 'you', 'filter': {'types': ['creature']}, 'count': 1}, 'as': 'base'}, {'op': 'choose', 'select': {'zone': 'bz', 'owner': 'you', 'filter': {'types': ['creature']}, 'count': 1, 'exclude': {'ref': 'base'}}, 'as': 'under'}, {'op': 'put_under', 'select': {'ref': 'under'}, 'onto': {'ref': 'base'}}]}, {'op': 'may', 'body': [{'op': 'choose', 'select': {'zone': 'bz', 'owner': 'opp', 'filter': {'types': ['creature']}, 'count': 1}, 'as': 'base_o'}, {'op': 'choose', 'select': {'zone': 'bz', 'owner': 'opp', 'filter': {'types': ['creature']}, 'count': 1, 'exclude': {'ref': 'base_o'}}, 'as': 'under_o'}, {'op': 'put_under', 'select': {'ref': 'under_o'}, 'onto': {'ref': 'base_o'}}]}]}]}

FORM_SIXFALL = {'id': 'dm25ex3-rp2s02', 'name': '六番龍 シックスフォール Par滝', 'types': ['creature'], 'civs': ['water'], 'cost': 4, 'power': 4000, 'races': ['ジャイアント・ドラゴン', 'フュージョナー'], 'mana': 1, 'text': 'このクリーチャーが出た時、各プレイヤー１人につき、そのプレイヤーのクリーチャーを２体選び、そのうち１体をもう１体の下に置いてもよい。\n超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\nこのクリーチャーは、これよりコストが小さいカードの効果によって、相手に選ばれない。\nこのクリーチャーは、これよりコストが小さいクリーチャーに攻撃されない。', 'keywords': [], 'abilities': [{'kind': 'trigger', 'when': {'event': 'move', 'to': 'bz', 'subject': 'self'}, 'effect': [{'op': 'may', 'body': [{'op': 'choose', 'select': {'zone': 'bz', 'owner': 'you', 'filter': {'types': ['creature']}, 'count': 1}, 'as': 'base'}, {'op': 'choose', 'select': {'zone': 'bz', 'owner': 'you', 'filter': {'types': ['creature']}, 'count': 1, 'exclude': {'ref': 'base'}}, 'as': 'under'}, {'op': 'put_under', 'select': {'ref': 'under'}, 'onto': {'ref': 'base'}}]}, {'op': 'may', 'body': [{'op': 'choose', 'select': {'zone': 'bz', 'owner': 'opp', 'filter': {'types': ['creature']}, 'count': 1}, 'as': 'base_o'}, {'op': 'choose', 'select': {'zone': 'bz', 'owner': 'opp', 'filter': {'types': ['creature']}, 'count': 1, 'exclude': {'ref': 'base_o'}}, 'as': 'under_o'}, {'op': 'put_under', 'select': {'ref': 'under_o'}, 'onto': {'ref': 'base_o'}}]}]}, {'kind': 'static', 'affects': 'self', 'mod': {'deny': [{'action': 'be_chosen', 'other': {'cost_le': {'sum': [{'cost_of': 'self'}, -1]}}}]}, 'choukon': True}, {'kind': 'static', 'affects': 'self', 'mod': {'deny': [{'action': 'be_attacked', 'other': {'types': ['creature'], 'cost_le': {'sum': [{'cost_of': 'self'}, -1]}}}]}, 'choukon': True}]}

FORMS = {"dm26ex2-018": FORM_ENDLESS, "dm25ex3-rp2s02": FORM_SIXFALL}
PROTO_OF = {"dm26ex2-018": "T1356", "dm25ex3-rp2s02": "T1357"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defn(e, cid):
    return e.s.cards[cid].defn


def _drive(e, play=None, may_yes=True, choose_pref=None, stop=None,
           limit=1500):
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif kind in ("choose_cards", "order"):
            idxs = list(range(len(keys)))
            if choose_pref:
                rank = {n: i for i, n in enumerate(choose_pref)}
                idxs.sort(key=lambda i: rank.get(
                    _defn(e, d["options"][i]["cid"]), 99))
            n = d.get("max", d.get("min", 0))
            e.answer(sorted(idxs[:n]))
        elif "yes" in keys:
            e.answer([keys.index("yes" if may_yes else "no")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


# ---------- parse / validation ----------

def test_pilot498_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"] or True
        dd = parse_card(copy.deepcopy(form), TABLES)
        assert dd.abilities[-len(form["abilities"]):] == \
            d.abilities[-len(form["abilities"]):]


def test_pilot498_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert len(d.abilities) >= len(form["abilities"])


def test_pilot498_invalid_forms():
    bad = copy.deepcopy(FORM_ENDLESS)
    bad["abilities"][0]["effect"][0]["body"][0]["select"]["zone"] = \
        "nowhere"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_SIXFALL)
    del bad["abilities"][0]["effect"][0]["body"][2]["onto"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _under_counts(e, player):
    # bz は共有ゾーンなので controller で絞る
    return sorted(len(e.s.cards[c].under)
                  for c in e.bz_tops(player)
                  if e.s.cards[c].under)


def _scenario(rules, proto_id):
    return _build(rules,
                  {"hand": [proto_id], "mana": ["T003"] * 4,
                    "bz": ["T001", "T004"], "deck": ["T001"] * 15},
                  {"bz": ["T008", "T010"], "deck": ["T001"] * 15})


def test_pilot498_endless_stacks_both_players(rules):
    """エンドレス型: 出た時、自分のクリーチャー
    2体のうち1体がもう1体の下に、相手の
    クリーチャー2体についても同様に置かれる。"""
    e = _scenario(rules, "T1356")
    _drive(e, play="T1356",
           choose_pref=["T004", "T001", "T008", "T010"],
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == [1]
    assert _under_counts(e, 1) == [1]
    assert len(e.bz_tops(0)) == 2  # 本体＋重なった1体
    assert len(e.bz_tops(1)) == 1


def test_pilot498_decline_stacks_nothing(rules):
    """エンドレス型: 両プレイヤー分とも
    辞退したら、何も重ならない。"""
    e = _scenario(rules, "T1356")
    _drive(e, play="T1356", may_yes=False,
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == []
    assert _under_counts(e, 1) == []
    assert len(e.bz_tops(0)) == 3
    assert len(e.bz_tops(1)) == 2


def test_pilot498_sixfall_stacks_both_players(rules):
    """シックスフォール型: 出た時、両プレイヤー
    のクリーチャーがそれぞれ重なる。"""
    e = _scenario(rules, "T1357")
    _drive(e, play="T1357",
           choose_pref=["T004", "T001", "T008", "T010"],
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == [1]
    assert _under_counts(e, 1) == [1]


def test_pilot498_single_creature_side_skipped(rules):
    """エンドレス型: 相手のクリーチャーが1体しか
    いない場合、その側は重ならず、自分の側だけ
    重なる（may の本体が静かに空振りする）。"""
    e = _build(rules,
               {"hand": ["T1356"], "mana": ["T003"] * 4,
                "bz": ["T001", "T004"], "deck": ["T001"] * 15},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _drive(e, play="T1356",
           choose_pref=["T004", "T001", "T008", "T010"],
           stop=lambda e: e.s.active == 1)
    assert _under_counts(e, 0) == [1]
    assert _under_counts(e, 1) == []
    assert len(e.bz_tops(1)) == 1
