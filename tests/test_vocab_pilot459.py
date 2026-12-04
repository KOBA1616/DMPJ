"""語彙パイロット第459弾: turn_wide_attack_restriction
（pure 2件全件）。

「そのターン、相手（の他の）クリーチャーは
攻撃できない」というターン全体への攻撃制限が
表せないとして残っていた2件:
- dmr09-037 高飛車姫プリン: 相手のクリーチャー
  が攻撃する時、そのターン、相手の他の
  クリーチャーは攻撃できない。
- dm26ex4-cho033 終止の時計 ザ・ミュート:
  {x+} このクリーチャーが出た時、このターン、
  相手はクリーチャーで攻撃できない。

センサス（rejects 1,863件を取り直し）: pure
1,715件（964家族）/ multi 130件 / 空 gaps 18件。
在範囲の pure 家族はすべて4件以下のロング
テール。第450〜458弾で個別評価して見送った
候補と残置群（dm27-051 の発生源紐づけ、
dmr09-v01 の複合、broken_shields_no_s_trigger
＝発生源紐づけ系）は覆す根拠が無く再提案
しない。

選定根拠: 2件とも未解決が「そのターンの攻撃
制限」条項に収まる。dm26ex4-cho033 は partial
が骨格完備（text 公式全文・keywords
[s_trigger_plus]・ドロー誘発構築済み）で
未解決は本 gap 1件だけ。dmr09-037 は partial
に abilities が無く text も断片のみだが、
条項はこの1件だけで他に未構築の条項は無い。
そして制限の形は登録済みの確立形である:
「このターン、クリーチャーは攻撃できない」は
登録済み dm26ex3-045（スローリー・チェーン）が
modify {select: {zone: bz, filter: {types:
[creature]}, count: all}, mod: {deny:
[attack_player, attack_creature]}, duration:
end_of_turn} で表し、同名カードの登録済み
dm26sd1-f007（終止の時計 ザ・ミュート）も
{x+} 条項を stp: true の出た時誘発＋同形の
modify deny（owner: opp）で登録済みである。
よって結論は**ドリフト**（追加語彙・エンジン・
defs・スキーマ変更なし）。

形:
- dmr09-037: trigger {when: {event: attack,
  subject: {owner: opp}}, effect: [modify
  {select: {zone: bz, owner: opp, filter:
  {types: [creature]}, count: all, exclude:
  {ref: subject}}, mod: {deny: [attack_player,
  attack_creature]}, duration: end_of_turn}]}
  **補完あり: text（公式全文。partial は断片
  のみ）＋abilities**
- dm26ex4-cho033: partial のドロー誘発の前へ
  trigger {stp: true, when: {event: move,
  to: bz, subject: self}, effect: [modify
  （同形、exclude 無し）]} を挿入（登録済み
  dm26sd1-f007 と同形）。**補完あり:
  abilities のみ**（trigger 1件の挿入）

読みの固定:
- 制限の範囲は解決時に固定する（エンジンの
  継続的効果の既定＝110.2e。dm26ex3-045 /
  dm26sd1-f007 の登録形も dynamic を付けない
  同形）。解決後にバトルゾーンに出た
  クリーチャーには及ばない。
- dmr09-037 の「他の」は select の exclude
  {ref: subject}（攻撃中のクリーチャー＝
  イベントの subject を除外）で表す。攻撃した
  本人は制限されず、アンタップして同じターン
  に再び攻撃することも妨げない（action_limit
  の回数形では本人も数えてしまうため採用
  しない）。
- dm26ex4-cho033 の制限条項は {x+} 能力なので
  stp: true を付け、S・トリガー・プラスで
  印を得た時だけ働く（登録済み dm26sd1-f007
  と同じ）。ドロー条項は本体能力で stp を
  付けない。

alias: dmr09-037 は dmr09-037m / promoy12-069、
dm26ex4-cho033 は13件（dm23rp2-015 ほか。
うち dm26sd1-f007 は同名カードの登録済み
canon で、cho033 はその source.aliases に
含まれない別バージョンとして identity 上も
canon は対象自身）。rule_convert.split は
dmr09-037 で None、dm26ex4-cho033 で
（['s_trigger_plus'], 条項文, []）＝定型所有は
キーワードのみ＝ツール側ブロッカーなし。
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
converted.yaml / proto.yaml のいずれにも
未登録（選定段階で照合済み。第456弾の教訓）。

proto: T1275（dmr09-037 型）/ T1276
（dm26ex4-cho033 型）。判別役は既存 proto を
流用: T001（自然のバニラ＝攻撃役A）/
T008（闇のバニラ＝攻撃役B）/ T874（水マナ役）。

注意: 第455弾の作法で tests.conftest の setup を
使う（DMSIM_SKIP_CONVERTED を立て、proto
だけで測る）。
"""
import copy
import os

os.environ.setdefault("DMSIM_SKIP_CONVERTED", "1")

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

DENY_ATTACK = ["attack_player", "attack_creature"]

RESTRICT_MODIFY = {
    "op": "modify",
    "select": {"zone": "bz", "owner": "opp",
               "filter": {"types": ["creature"]},
               "count": "all"},
    "mod": {"deny": DENY_ATTACK},
    "duration": "end_of_turn"}

NAME_A = "高飛車姫プリン"
TEXT_A = ("相手のクリーチャーが攻撃する時、そのターン、"
          "相手の他のクリーチャーは攻撃できない。")
TRIGGER_A = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": {"owner": "opp"}},
    "effect": [
        {"op": "modify",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]},
                    "count": "all",
                    "exclude": {"ref": "subject"}},
         "mod": {"deny": DENY_ATTACK},
         "duration": "end_of_turn"}]}
FORM_A = {"name": NAME_A, "types": ["creature"],
          "civs": ["nature"], "cost": 5, "power": 4000,
          "races": ["ハンター", "エイリアン"], "mana": 1,
          "text": TEXT_A, "abilities": [TRIGGER_A]}

NAME_B = "終止の時計 ザ・ミュート"
TEXT_B = ("{STP} S・トリガー・プラス\n"
          "{x+} このクリーチャーが出た時、このターン、"
          "相手はクリーチャーで攻撃できない。\n"
          "このクリーチャーが出た時、カードを２枚引いて"
          "もよい。そうしたら、自分の手札を１枚捨てる。")
TRIGGER_B_RESTRICT = {
    "kind": "trigger", "stp": True,
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [RESTRICT_MODIFY]}
TRIGGER_B_DRAW = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [
        {"op": "may",
         "body": [{"op": "draw", "count": 2},
                  {"op": "discard",
                   "select": {"zone": "hand", "owner": "you",
                              "count": 1}}]}]}
FORM_B = {"name": NAME_B, "types": ["creature"],
          "civs": ["water"], "cost": 3, "power": 3000,
          "races": ["マジック・アウトレイジMAX"], "mana": 1,
          "text": TEXT_B, "keywords": ["s_trigger_plus"],
          "abilities": [TRIGGER_B_RESTRICT, TRIGGER_B_DRAW]}

CASES = (("T1275", FORM_A), ("T1276", FORM_B))


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot459_proto_parse():
    for tid, form in CASES:
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "mana",
                  "text"):
            assert c[k] == form[k], (tid, k)
        for k in ("power", "races", "keywords", "abilities"):
            assert c.get(k) == form.get(k), (tid, k)
        parse_card(copy.deepcopy(c), TABLES)


def test_pilot459_form_parse():
    da = parse_card(copy.deepcopy({"id": "dmr09-x", **FORM_A}),
                    TABLES)
    trigs = [ab for ab in da.abilities if ab["kind"] == "trigger"]
    assert trigs == [TRIGGER_A]
    db = parse_card(copy.deepcopy(
        {"id": "dm26ex4-x", **FORM_B}), TABLES)
    trigs_b = [ab for ab in db.abilities
               if ab["kind"] == "trigger"]
    # 書かれた形は trigger 2件。パース後は s_trigger_plus の
    # キーワード展開 static が先行し、discard は move
    # {to: graveyard, reason: discard} に正規化される
    # （書き手の形とパース形の区別は従来どおり）。
    parsed_draw = {
        "kind": "trigger",
        "when": {"event": "move", "to": "bz", "subject": "self"},
        "effect": [
            {"op": "may",
             "body": [{"op": "draw", "count": 2},
                      {"op": "move",
                       "select": {"zone": "hand", "owner": "you",
                                  "count": 1},
                       "to": "graveyard",
                       "reason": "discard"}]}]}
    assert trigs_b == [TRIGGER_B_RESTRICT, parsed_draw]
    assert {"kind": "static", "zone": "shield",
            "affects": "self", "mod": {"allow": ["s_trigger"]},
            "keyword": "s_trigger_plus"} in db.abilities
    assert db.keywords == ["s_trigger_plus"]


def test_pilot459_def_errors():
    def bad_a(mutate):
        form = {"id": "dmr09-x", **copy.deepcopy(FORM_A)}
        mutate(form)
        return form

    def bad_b(mutate):
        form = {"id": "dm26ex4-x", **copy.deepcopy(FORM_B)}
        mutate(form)
        return form

    cases = [
        # when の未知イベント
        bad_a(lambda f: f["abilities"][0]["when"]
              .update({"event": "attackk"})),
        # modify select の未知キー
        bad_a(lambda f: f["abilities"][0]["effect"][0]
              ["select"].update({"zonee": "bz"})),
        # exclude はセレクタでなければならない
        bad_a(lambda f: f["abilities"][0]["effect"][0]
              ["select"].update({"exclude": 5})),
        # deny の未知アクション
        bad_a(lambda f: f["abilities"][0]["effect"][0]
              ["mod"].update({"deny": ["attack_everything"]})),
        # duration の不正値
        bad_a(lambda f: f["abilities"][0]["effect"][0]
              .update({"duration": "end_of_game"})),
        # 未知の op
        bad_b(lambda f: f["abilities"][0]["effect"][0]
              .update({"op": "modifyy"})),
    ]
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- ドライバ（第445弾の作法） ----------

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
    """play（手札から出す対象）を1回だけ出し、attacks を
    順に実行する。攻撃判断は st["attack_options"] に
    (player, turn, keys) で記録する。declare に defn を
    渡すと declare_strigger でそのカードを宣言する
    （第27弾の作法）。stop(e, d, st) が True を返した
    時点で止める。"""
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
    """場に置かれたクリーチャーの召喚酔いを外す
    （第27弾の作法）。"""
    e.s.cards[_cid(e, p, defn)].entered_turn = -1


def _atk_keys(st, player, turn, attacker):
    out = []
    for p, t, keys in st["attack_options"]:
        if p == player and t == turn:
            out += [k for k in keys
                    if k and k.startswith(f"attack:{attacker}:")]
    return out


def _stop_after_attack(player, turn):
    def stop(e, d, st):
        return d["kind"] == "attack" \
            and d.get("player") == player \
            and e.s.turn == turn and len(st["done"]) >= 1
    return stop


# ---------- 実挙動: dmr09-037 型（T1275） ----------

def _purin_setup(rules, with_purin=True):
    p0 = {"bz": ["T1275"]} if with_purin else {}
    e = _build(rules, p0, {"bz": ["T001", "T008"]})
    _unweary(e, 1, "T001")
    _unweary(e, 1, "T008")
    return e


def _stop_right_after_attack(e, d, st):
    """攻撃が宣言され誘発が解決した直後の判断で止める
    （実測: 次に来るのは choose_shields 判断で、この
    時点で modify は既に適用されている）。"""
    return len(st["done"]) >= 1


def _stop_turn3(e, d, st):
    return e.s.turn == 3


def test_a_other_creature_cannot_attack(rules):
    """本ケース: 相手の T001 が攻撃すると誘発し、
    他の T008 はそのターン攻撃できない。攻撃した
    本人 T001 は制限されない（exclude の判別）。"""
    e = _purin_setup(rules)
    st = _drive(e, attacks=["attack:T001:player"],
                stop=_stop_right_after_attack)
    assert st["done"] == ["attack:T001:player"]
    # 特性レベルで T008 は禁止、本人 T001 は不変
    assert not e.permits(_cid(e, 1, "T008"), "attack_player")
    assert not e.permits(_cid(e, 1, "T008"), "attack_creature")
    assert e.permits(_cid(e, 1, "T001"), "attack_player")
    assert e.permits(_cid(e, 1, "T001"), "attack_creature")
    # ターン2の残りで T008 の攻撃判断は二度と現れない
    st = _drive(e, stop=_stop_turn3)
    assert _atk_keys(st, 1, 2, "T008") == []


def test_a_control_without_purin(rules):
    """対照: プリンがいなければ、T001 の攻撃の後も
    T008 は同じターンに攻撃できる。"""
    e = _purin_setup(rules, with_purin=False)
    st = _drive(e, attacks=["attack:T001:player"],
                stop=_stop_right_after_attack)
    assert st["done"] == ["attack:T001:player"]
    assert e.permits(_cid(e, 1, "T008"), "attack_player")
    st = _drive(e, stop=_stop_turn3)
    assert "attack:T008:player" in _atk_keys(st, 1, 2, "T008")


def test_a_restriction_expires_next_turn(rules):
    """判別: 制限はそのターン限り。次の相手のターン
    （ターン4）には T008 は攻撃できる。"""
    e = _purin_setup(rules)

    def stop(e, d, st):
        return d["kind"] == "attack" and d.get("player") == 1 \
            and e.s.turn == 4

    st = _drive(e, attacks=["attack:T001:player"], stop=stop)
    assert st["done"] == ["attack:T001:player"]
    assert "attack:T008:player" in _atk_keys(st, 1, 4, "T008")
    assert e.permits(_cid(e, 1, "T008"), "attack_player")


def test_a_own_attack_does_not_trigger(rules):
    """判別: subject は owner: opp。自分の
    クリーチャーが攻撃しても誘発せず、自分の他の
    クリーチャーは制限されない。"""
    e = _build(rules, {"bz": ["T1275", "T001"]},
               {"bz": ["T008"]})
    _unweary(e, 0, "T1275")
    _unweary(e, 0, "T001")
    st = _drive(e, attacks=["attack:T001:player"],
                stop=_stop_after_attack(0, 1))
    assert st["done"] == ["attack:T001:player"]
    assert "attack:T1275:player" in _atk_keys(st, 0, 1, "T1275")
    assert e.permits(_cid(e, 0, "T1275"), "attack_player")


# ---------- 実挙動: dm26ex4-cho033 型（T1276） ----------

def _mute_setup(rules):
    return _build(rules,
                  {"hand": ["T1276"], "mana": ["T874"] * 3},
                  {"bz": ["T001"]})


def _stop_turn2(e, d, st):
    """プレイが完全に解決しターンが進んだ最初の判断で
    止める（出した本体は召喚酔いでターン1に攻撃判断が
    現れないため）。"""
    return e.s.turn == 2


def test_b_without_stamp_no_restriction(rules):
    """判別: 手札から普通に出した（印が無い）場合は
    {x+} 条項は働かない（制限は付かない）。ドロー
    条項は本体能力として別に働く
    （test_b_draw_and_discard で確認）。"""
    e = _mute_setup(rules)
    _unweary(e, 1, "T001")
    st = _drive(e, play="T1276", stop=_stop_turn2)
    assert st["played"]
    opp = _cid(e, 1, "T001")
    assert e.permits(opp, "attack_player")
    assert e.permits(opp, "attack_creature")


def test_b_draw_and_discard(rules):
    """本ケース: ドロー条項（may）に yes と答える
    と2枚引いて1枚捨てる。"""
    e = _mute_setup(rules)
    deck_n = len(e.zlist("deck", 0))
    st = _drive(e, play="T1276", stop=_stop_turn2,
                may_yes=True)
    assert st["played"]
    assert len(e.zlist("hand", 0)) == 1       # 2枚引いて1枚捨てた
    assert len(e.zlist("deck", 0)) == deck_n - 2
    assert len(e.zlist("graveyard", 0)) == 1


def _mute_shield_setup(rules):
    """S・トリガー・プラス宣言の実経路（第27弾の作法）:
    p0 のシールドに T1276、p1 の W・ブレイカー T005 が
    2枚割る。もう1体の T001 が同ターンの二人目。"""
    e = _build(rules,
               {"shield": ["T1276", "T001"]},
               {"bz": ["T005", "T001"]})
    _unweary(e, 1, "T005")
    _unweary(e, 1, "T001")
    return e


def test_b_stp_declaration_restricts(rules):
    """本ケース＋判別: W・ブレイカーに2枚割られて
    S・トリガー・プラスで宣言すると {x+} の印つきで
    出て、そのターン相手の残りのクリーチャーは
    攻撃できない。制限はターン限りで、相手の次の
    ターン（ターン4）には攻撃できる。"""
    e = _mute_shield_setup(rules)

    def stop_declared(e, d, st):
        # 宣言→誘発の解決順判断（order_pending）を経て、
        # ドロー条項の may 判断に来た時点で、制限条項は
        # 既に解決されている（実測で確認した順序）。
        return st["declared"] and d["kind"] == "yes_no"

    st = _drive(e, attacks=["attack:T005:player"],
                declare="T1276", stop=stop_declared)
    assert st["done"] == ["attack:T005:player"]
    assert st["declared"]
    # T1276 は印つきでバトルゾーンに出ている
    mute = _cid(e, 0, "T1276")
    assert e.s.cards[mute].stp
    # 相手の残りの T001 はそのターン攻撃できない
    opp = _cid(e, 1, "T001")
    assert not e.permits(opp, "attack_player")
    assert not e.permits(opp, "attack_creature")
    # ターン2の残りで T001 の攻撃判断は現れない
    st = _drive(e, stop=_stop_turn3)
    assert _atk_keys(st, 1, 2, "T001") == []

    def stop4(e, d, st):
        return d["kind"] == "attack" and d.get("player") == 1 \
            and e.s.turn == 4

    st = _drive(e, stop=stop4)
    assert "attack:T001:player" in _atk_keys(st, 1, 4, "T001")
    assert e.permits(opp, "attack_player")


def test_b_decline_control(rules):
    """対照: 割られても宣言しなければ T1276 は手札に
    加わるだけで、相手の残りのクリーチャーは同じ
    ターンに攻撃できる。"""
    e = _mute_shield_setup(rules)
    st = _drive(e, attacks=["attack:T005:player"],
                stop=_stop_after_attack(1, 2))
    assert st["done"] == ["attack:T005:player"]
    assert not st["declared"]
    assert "attack:T001:player" in _atk_keys(st, 1, 2, "T001")
    assert e.permits(_cid(e, 1, "T001"), "attack_player")
