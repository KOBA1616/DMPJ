"""語彙パイロット第466弾: play_free_resolve_position
（pure 1件）— ドリフト（play_free の resolve_to /
resolve_position は第200弾の確立形）＋対象行は
正本登録済みの stale 行という実測。

センサス（rejects 1,849件を取り直し）: pure
1,703件 / multi 128件 / 空 gaps 18件。範囲外の
内訳: gr_summon 147 / aura 108（範囲外の指定あり）/
hyperdimensional_zone 105 / dragheart 45 /
psychic_filter 45 / hyperdimensional_summon 41 /
out_of_game 23 / duelist_link 20 / outside_game 12 /
pandora_shift 4。在範囲の pure 家族はすべて
4件以下のロングテール。第450〜465弾で個別評価
して見送った候補群と残置群（dm27-051 の発生源
紐づけ、dmr09-v01 の複合、broken_shields_no_s_trigger
＝発生源紐づけ系）は覆す根拠が無く再提案しない。
本弾で新たに個別評価して見送った候補:
- bazurenda_use_count（pure 2。dmex19-s10 /
  dmrp13-s02。両件とも partial 骨格完備で未解決は
  「[OL]能力の使用回数」条項のみだが、dmex19-s10 の
  「このターン中3回目」は使用の途中に割り込む誘発で、
  解決の順序（3回目の使用直後に解決するか、全使用の
  後か）で手札の呪文の集合が変わり得る。dmrp13-s02 の
  「4回以上使った場合」は出場時点の回数条件で別形。
  同型ではなく、本弾の最小ではない）
- majibomber（pure 3。dmrp14-020 / dmex14-s03 の
  partial にはマジボンバー条項の形が既に書かれて
  いるが、dmrp14-020 は第2条項〔マジボンバーで
  出した時のバトル〕が abilities にも unsupported
  にも無く partial に欠落がある。dmex19-m4 は
  W・マジボンバー6〔2枚見て2体まで〕で形が異なる）
- play_reaction（pure 2。「相手がカードを実行した
  時」の誘発イベント自体が未確立で、dm26ex4-022 は
  第3条項〔手札13枚以上でターン1度水カードを無償
  実行〕も partial に欠落）
- w_mekurade（pure 2。op mekurade は「3枚見て
  1枚まで」の固定形で、W〔6枚見て2枚まで〕への
  一般化は op の意味論変更が要る）
- final_revolution_game_history（pure 2。
  ゲーム単位の履歴が要る新規状態）、
  g_link_five_god_chain（pure 2。5体チェーンは
  現行の左/中央/右3位置では表せない）、
  end_of_turn_bounce_total_cost_play_self
  （同一カード2版。partial に CIP 条項と再利用
  条項の欠落がある）。

選定: play_free_resolve_position（pure 1件、
multi にも現れない）: 28-sec002 邪眼皇ロマノフI世
（闇 / コスト7 / パワー8000 / 種族 ダークロード,
ドラゴン・ゾンビ, ナイト、mana 1、keywords
[double_breaker]）。partial は骨格完備（text は
公式全文、CIP・攻撃時 trigger とも構築済み）で、
未解決は攻撃時 trigger の play_free の行き先の
位置指定のみ。partial の注記「『山札の一番下』の
位置指定は play_free に無いため未対応」は古い
記録で、play_free {resolve_to: deck,
resolve_position: bottom} は第200弾で確立済み
（proto T504。ops.py の play_free が
resolve_position を正式に受ける）で、第462弾・
ラウンド496で dm23rp1-034 照明魚が同文面
「唱えた後、墓地に置くかわりに山札の下に置く」で
登録済み＝第455〜457・462〜465弾と同じ
「注記が古いドリフト」の型。partial は
resolve_to: deck まで構築済みで、
resolve_position: bottom を足すだけで完成する。
補完なし（partial の形に resolve_position を
足すのみ。text・骨格・keywords・他の abilities は
partial のまま）。

**選定段階の実測（重要）**: identity 実測で
canon_id('28-sec002') = **dmpcd03-b03** で、
正本は converted.yaml に登録済み、28-sec002 は
その source.aliases の1件（aliases は
[28-sec002, dm28-s06, dmc54-008, dmc58-007,
dmd25-003, dmex15-a025, dmpcd02-b06]。このうち
rejects に独自行があるのは 28-sec002 だけ）。
つまり本行は **stale 行**で、ラウンド500は
28-sec002 を提出してはならず、行の除去のみ
（第456弾・ラウンド490の dmx11-082 と同型。
ラウンド203の記録でも本行は「既存 stale 重なり」
として既知だった）。対象 id は real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml のいずれにも無い
（converted.yaml には alias としてのみ現れる）。
rule_convert.split: (['double_breaker'], 公式全文,
[])＝定型所有はキーワードのみで partial の
keywords と一致（登録ブロッカーなし）。

**登録済み正本の実測（潜在的なデータ債務）**:
登録済み dmpcd03-b03 の攻撃時 play_free は
resolve_to / resolve_position を持たず、select に
up_to も無い（notes は「唱えた呪文の山札の下への
移動はエンジン委ねとした」）。本弾の実測では:
(1) 墓地の T056 を唱えて相手の T001 を破壊した後、
呪文は山札の下ではなく**墓地に戻る**（grave_cast
〔第226弾〕は墓地から通常コストで唱えるカードの
性質で、play_free には付かない）。
(2) 候補が2枚あると選択は min=1 の**強制唱え**に
なり、公式の「唱えてもよい」を断れない。
いずれも公式全文と食い違うため、潜在的なデータ
債務として docs に記録する（第463弾の dm21-006 等
bare 形の記録と同じ扱い。本弾・ラウンド500では
converted の登録形は直さない＝修正は修復ステージの
領分。実測テストは cards 側に置いた）。

結論はドリフト（追加語彙・エンジン・defs・
スキーマ変更なし。新規の状態フィールドも無い）。
rust_stamp は第445弾起因で stale のまま据え置き
＝Python のみ動作。

proto: T1287（28-sec002 型）。判別役は既存 proto
を流用: T056（闇・コスト3破壊呪文＝唱え対象）/
T118（闇・コスト2自捨呪文＝候補2枚目）/
T091（闇・コスト8呪文＝コスト上限で選べない）/
T003（水・コスト2ドロー呪文＝文明で選べない）/
T001（破壊対象）/ T004（別アタッカー＝
subject: self の判別）。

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

# ---------- 形（partial そのまま＋resolve_position） ----------

NAME = "邪眼皇ロマノフI世"
TEXT = ("このクリーチャーをバトルゾーンに出した時、自分の山札を見る。"
        "その中から闇のカードを１枚選び、自分の墓地に置いてもよい。"
        "その後、山札をシャッフルする。\n"
        "このクリーチャーが攻撃する時、自分の墓地にある闇のコストが"
        "６以下の呪文を１枚、コストを支払わずに唱えてもよい。その後、"
        "その呪文を自分の山札の一番下に置く。\n"
        "W・ブレイカー（このクリーチャーはシールドを２枚ブレイクする）")
CIP = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "move",
         "select": {"zone": "deck", "owner": "you",
                    "filter": {"civs": ["darkness"]},
                    "count": 1, "up_to": True, "look": True},
         "to": "graveyard", "reason": "put"},
        {"op": "shuffle"}]}
PLAY_FREE = {
    "op": "play_free",
    "select": {"zone": "graveyard", "owner": "you",
               "filter": {"types": ["spell"], "civs": ["darkness"],
                          "cost_le": 6},
               "count": 1, "up_to": True},
    "resolve_to": "deck", "resolve_position": "bottom"}
ATTACK = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": "self"},
    "effect": [PLAY_FREE]}
FORM = {"name": NAME, "types": ["creature"], "civs": ["darkness"],
        "cost": 7, "power": 8000,
        "races": ["ダークロード", "ドラゴン・ゾンビ", "ナイト"],
        "mana": 1, "text": TEXT, "keywords": ["double_breaker"],
        "abilities": [CIP, ATTACK]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot466_proto_parse(rules):
    a = proto_card("T1287")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "abilities"):
        assert a[k] == FORM[k], ("T1287", k)
    parse_card(copy.deepcopy(a), TABLES)


def test_pilot466_form_parse():
    d = parse_card(copy.deepcopy({"id": "28-sec002", **FORM}),
                   TABLES)
    assert CIP in d.abilities
    assert ATTACK in d.abilities
    assert d.keywords == ["double_breaker"]


def test_pilot466_def_errors():
    def bad(mutate):
        form = {"id": "dmx-x", **copy.deepcopy(FORM)}
        mutate(form["abilities"][1]["effect"][0])
        return form

    cases = [
        # resolve_position は既知の位置だけ
        bad(lambda op: op.update({"resolve_position": "middle"})),
        # resolve_to は既知のゾーンだけ
        bad(lambda op: op.update({"resolve_to": "sideboard"})),
        # select の zone は既知のゾーンだけ
        bad(lambda op: op["select"].update({"zone": "sideboard"})),
    ]
    form = {"id": "dmx-x", **copy.deepcopy(FORM)}
    form["abilities"][1]["when"].update({"event": "explode"})
    cases.append(form)   # when の event は既知のイベントだけ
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


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _tops(e, p):
    return [e.cdef(c).id for c in e.bz_tops(p)]


# ---------- 攻撃時: 墓地の呪文を唱えて山札の下へ ----------

def _attack_scenario(rules, graveyard, attacker="T1287",
                     extra_bz=(), spell_pick="first"):
    """p0 の bz の attacker でプレイヤーを攻撃し、
    攻撃時 trigger の解決後に相手のチャージで止める。
    spell_pick: "first"＝候補の先頭を選ぶ /
    "decline"＝空で答える（up_to の辞退）/ None＝
    既定（上限まで）。選択判断の min は st に残す。"""
    bz = ["T1287"] + list(extra_bz)
    e = scenario.build(rules, {
        "p0": {"bz": bz, "graveyard": graveyard,
               "deck": ["T001"] * 15},
        "p1": {"bz": ["T001"], "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    st = {"attacked": False, "select_min": None}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["attacked"] and d["kind"] == "attack" \
                and d.get("player") == 0 \
                and f"attack:{attacker}:player" in keys:
            st["attacked"] = True
            e.answer([keys.index(f"attack:{attacker}:player")])
            return "ok"
        if st["attacked"] and d["kind"] == "choose_cards" \
                and d.get("player") == 0:
            st["select_min"] = d.get("min")
            if spell_pick == "decline":
                e.answer([])
            elif spell_pick == "first":
                e.answer([0])
            else:
                e.answer(list(range(min(d.get("max", 1),
                                        len(keys)))))
            return "ok"
        if st["attacked"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["attacked"]
    return e, st


def test_1287_casts_graveyard_spell_to_deck_bottom(rules):
    """本ケース: 攻撃時、墓地の闇・コスト3呪文
    T056 を唱えて相手のクリーチャーを破壊し、
    呪文は墓地ではなく山札の一番下へ置かれる
    （resolve_to: deck ＋ resolve_position:
    bottom）。"""
    e, st = _attack_scenario(rules, ["T056"])
    assert _tops(e, 1) == []                    # 破壊された
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "graveyard", 0) == []      # 墓地には戻らない
    deck = _defns(e, "deck", 0)
    assert deck[-1] == "T056"                   # 山札の一番下
    assert deck.count("T056") == 1
    assert _tops(e, 0) == ["T1287"]


def test_1287_may_decline_with_two_candidates(rules):
    """判別（任意性）: 候補が2枚ある時は選択を
    断れる（up_to。select の min は 0）。断ると
    どちらの呪文も墓地に残り、相手のクリーチャー
    も破壊されない。登録済み正本の形（up_to なし）
    では min=1 の強制唱えになることと対になる
    （cards 側で実測）。"""
    e, st = _attack_scenario(rules, ["T056", "T118"],
                              spell_pick="decline")
    assert st["select_min"] == 0
    assert sorted(_defns(e, "graveyard", 0)) == ["T056", "T118"]
    assert _tops(e, 1) == ["T001"]
    assert "T056" not in _defns(e, "deck", 0)


def test_1287_picks_one_of_two_candidates(rules):
    """本ケース（選択）: 候補2枚から T056 を
    選んで唱えれば、T118 は墓地に残り、T056 は
    山札の一番下へ。"""
    e, st = _attack_scenario(rules, ["T056", "T118"],
                              spell_pick="first")
    assert _tops(e, 1) == []
    assert _defns(e, "graveyard", 0) == ["T118"]
    assert _defns(e, "deck", 0)[-1] == "T056"


def test_1287_cost_limit_excludes_cost8(rules):
    """判別: 闇でもコスト8の呪文 T091 は
    cost_le: 6 で選べず、墓地に残る。"""
    e, st = _attack_scenario(rules, ["T091"])
    assert st["select_min"] is None             # 選択自体が出ない
    assert _defns(e, "graveyard", 0) == ["T091"]
    assert _tops(e, 1) == ["T001"]


def test_1287_civ_filter_excludes_water_spell(rules):
    """判別: コスト2でも水の呪文 T003 は文明
    フィルタで選べない（唱えれば手札が増える
    はずが、増えない）。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1287"], "graveyard": ["T003"],
               "deck": ["T001"] * 15},
        "p1": {"bz": ["T001"], "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    hand_before = len(e.zlist("hand", 0))
    st = {"attacked": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["attacked"] and d["kind"] == "attack" \
                and d.get("player") == 0 \
                and "attack:T1287:player" in keys:
            st["attacked"] = True
            e.answer([keys.index("attack:T1287:player")])
            return "ok"
        if st["attacked"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["attacked"]
    assert _defns(e, "graveyard", 0) == ["T003"]
    # ドローしていない（手札はターン開始の1枚だけ増）
    assert len(e.zlist("hand", 0)) <= hand_before + 1
    assert _tops(e, 1) == ["T001"]


def test_1287_other_creature_attack_does_not_cast(rules):
    """判別: subject: self — 他のクリーチャー
    （T004）の攻撃では trigger は発火せず、
    墓地の呪文は唱えられない。"""
    e, st = _attack_scenario(rules, ["T056"], attacker="T004",
                              extra_bz=("T004",))
    assert _defns(e, "graveyard", 0) == ["T056"]
    assert _tops(e, 1) == ["T001"]              # 破壊されない
    assert len(e.zlist("shield", 1)) == 4       # 攻撃自体は通る


# ---------- CIP: 山札を見て闇を1枚墓地へ ----------

def _summon_scenario(rules, pick_defn):
    """T1287 を手札から出し、CIP の選択で
    pick_defn を含む選択肢を1つ選ぶ（None なら
    辞退）。相手のチャージで止める。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1287"], "mana": ["T056"] * 7,
               "deck": ["T003", "T056", "T118"] + ["T001"] * 12},
        "p1": {"deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    st = {"played": False, "picked": False, "pick_min": None}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and "play:T1287" in keys:
            st["played"] = True
            e.answer([keys.index("play:T1287")])
            return "ok"
        if st["played"] and not st["picked"] \
                and d["kind"] == "choose_cards" \
                and d.get("player") == 0:
            st["picked"] = True
            st["pick_min"] = d.get("min")
            if pick_defn is None:
                e.answer([])
            else:
                hit = [i for i, k in enumerate(keys)
                       if pick_defn in k]
                assert hit, keys
                e.answer(hit[:1])
            return "ok"
        if st["played"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]
    return e, st


def test_1287_cip_moves_darkness_card_from_deck(rules):
    """本ケース: 出た時、山札を見て闇のカード
    T056 を1枚選び墓地に置く（その後シャッフル。
    順序は見ない）。"""
    e, st = _summon_scenario(rules, "T056")
    assert st["picked"]
    assert _defns(e, "graveyard", 0) == ["T056"]
    assert "T056" not in _defns(e, "deck", 0)
    assert _tops(e, 0) == ["T1287"]


def test_1287_cip_may_decline(rules):
    """判別: CIP は「置いてもよい」＝辞退でき、
    その場合は山札の闇も墓地へ動かない。"""
    e, st = _summon_scenario(rules, None)
    assert st["picked"] and st["pick_min"] == 0
    assert _defns(e, "graveyard", 0) == []
    assert "T056" in _defns(e, "deck", 0)
