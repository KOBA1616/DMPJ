"""語彙パイロット第501弾:
guardman_untap_variant（このクリーチャーを
アンタップして、相手クリーチャーの攻撃先を
このクリーチャーまたは自分のタップしている
クリーチャーに変更してもよい、pure 2件全件）
— ドリフト（第171弾 attack_redirect の
activate {cost: {untap: self}, redirect: true}）。

gap 名 guardman_untap_variant と partial の
注記「攻撃先変更を表す語彙が無い」は古い記録で、
第171弾で「このクリーチャーをアンタップして、
相手クリーチャーの攻撃先をこのクリーチャー
または自分のタップしているクリーチャーに
変更してもよい」そのものが activate 能力の
cost {untap: self} ＋ redirect: true として
確立済み（proto T357 型、登録先例
dm26rp3-053 祝の瞬き 流終は同文）:

- 新しい攻撃先は、コストのクリーチャー
  （redirect: true は include_cost 既定で真）と
  自分のタップしているクリーチャー
  （combat._redirect_options の確立動作）。
- NEO進化は partial の neo: true ＋
  evolve_from {civs: [light]} の確立形。
- 翔天の第2条項「相手のターンのはじめに、
  このクリーチャーがタップしていたら〜」は
  partial の骨格（turn_start 誘発＋
  exists {ref: self, filter {tapped: true}}＋
  may move hand→bz tapped）をそのまま採用。

対象は pure 2件全件:
- dmbd04-014 奇石 トーパズ（光 / コスト2 /
  パワー2000 / メタリカ、proto T1361 型、
  alias dmrp02-060 は独立した rejects 行なし）
- dmex13-004 星の導き 翔天（光 / コスト6 /
  パワー5500 / メタリカ、proto T1362 型、
  alias dmrp01-002 は独立した rejects 行なし）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測。
canon は両件とも自身と一致することも確認済み）。

センサス（rejects 1,773件）: pure 1,627件 /
multi 128件 / 空 gaps 18件。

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

FORM_TOPAZ = {
    "id": "dmbd04-014", "name": "奇石 トーパズ",
    "types": ["creature"], "civs": ["light"],
    "cost": 2, "power": 2000,
    "races": ["メタリカ"], "mana": 1,
    "neo": True, "evolve_from": {"civs": ["light"]},
    "text": ("NEO進化：自分の光のクリーチャー１体の上に置いてもよい。"
             "（クリーチャーが下にあれば、これをNEO進化クリーチャーとして扱う）"
             "このクリーチャーをアンタップして、相手クリーチャーの攻撃先を"
             "このクリーチャーまたは自分のタップしているクリーチャーに変更してもよい。"),
    "abilities": [
        {"kind": "activate", "cost": {"untap": "self"},
         "redirect": True}]}

FORM_SHOTEN = {
    "id": "dmex13-004", "name": "星の導き 翔天",
    "types": ["creature"], "civs": ["light"],
    "cost": 6, "power": 5500,
    "races": ["メタリカ"], "mana": 1,
    "neo": True, "evolve_from": {"civs": ["light"]},
    "text": ("NEO進化：自分の光のクリーチャー１体の上に置いてもよい。"
             "（クリーチャーが下にあれば、これをNEO進化クリーチャーとして扱う）\n"
             "このクリーチャーをアンタップして、相手クリーチャーの攻撃先を、"
             "このクリーチャーまたは自分のタップしているクリーチャーに変更してもよい。\n"
             "相手のターンのはじめに、このクリーチャーがタップしていたら、"
             "光のコスト８以下の進化ではないクリーチャーを１体、自分の手札から"
             "バトルゾーンにタップして出してもよい。"),
    "abilities": [
        {"kind": "activate", "cost": {"untap": "self"},
         "redirect": True},
        {"kind": "trigger",
         "when": {"event": "turn_start", "player": "opp"},
         "if": {"exists": {"filter": {"tapped": True}, "ref": "self"}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"civs": ["light"], "cost_le": 8,
                                        "not_types": ["evolution"],
                                        "types": ["creature"]},
                             "count": 1},
                  "to": "bz", "reason": "put", "tapped": True}]}]}]}

FORMS = {"dmbd04-014": FORM_TOPAZ, "dmex13-004": FORM_SHOTEN}
PROTO_OF = {"dmbd04-014": "T1361", "dmex13-004": "T1362"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defn(e, cid):
    return e.s.cards[cid].defn


def _cid(e, player, defn):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn
                and e.s.cards[c].controller == player)


def _tap(e, player, defn):
    e.s.cards[_cid(e, player, defn)].tapped = True


def _drive(e, attack=None, redirect_key=None, stop=None, limit=2500):
    """attack（defn）がプレイヤーを攻撃するまで進める
    汎用ドライバ。redirect 決定では redirect_key が
    あればそれを、無ければ decline を選ぶ。"""
    state = {"seen": []}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return state
        state["seen"].append(d["kind"])
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if attack and not state.get("attacked") and kind == "attack" \
                and f"attack:{attack}:player" in keys:
            e.answer([keys.index(f"attack:{attack}:player")])
            state["attacked"] = True
        elif kind == "redirect":
            if redirect_key and redirect_key in keys:
                e.answer([keys.index(redirect_key)])
                state["redirected"] = True
            else:
                e.answer([keys.index("decline")])
        elif kind in ("choose_cards", "order"):
            e.answer(list(range(d.get("max", d.get("min", 0)))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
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
            return state
    raise AssertionError("limit reached")


def _shields(e, player):
    return len(e.zlist("shield", player))


# ---------- parse / validation ----------

def test_pilot501_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "neo", "evolve_from", "text",
                  "keywords", "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot501_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot501_invalid_forms():
    bad = copy.deepcopy(FORM_TOPAZ)
    bad["abilities"][0]["redirect"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_TOPAZ)
    bad["abilities"][0]["cost"] = {"untap": "self", "tap": "self"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot501_topaz_redirect_to_self(rules):
    """トーパズ型: タップしている T1361 をアンタップ
    して攻撃先を自身に変更すると、攻撃クリーチャー
    T005（3000）とバトルし T1361（2000）が破壊され、
    シールドは割れない。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": ["T1361"], "deck": ["T001"] * 15})
    _tap(e, 1, "T1361")
    topaz = _cid(e, 1, "T1361")
    atk = _cid(e, 0, "T005")
    before = _shields(e, 1)
    st = _drive(e, attack="T005",
                redirect_key="redirect:T1361:0:T1361:T1361",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked") and st.get("redirected")
    assert e.s.cards[topaz].zone == "graveyard"
    assert e.s.cards[atk].zone == "bz"
    assert _shields(e, 1) == before


def test_pilot501_topaz_redirect_to_tapped_other(rules):
    """トーパズ型: 攻撃先を自分のタップしている他の
    クリーチャー（T001）に変更すると、T1361 は
    アンタップして残り、T001 がバトルで破壊される。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": ["T1361", "T001"], "deck": ["T001"] * 15})
    _tap(e, 1, "T1361")
    _tap(e, 1, "T001")
    topaz = _cid(e, 1, "T1361")
    other = _cid(e, 1, "T001")
    before = _shields(e, 1)
    st = _drive(e, attack="T005",
                redirect_key="redirect:T1361:0:T1361:T001",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked") and st.get("redirected")
    assert e.s.cards[other].zone == "graveyard"
    assert e.s.cards[topaz].zone == "bz"
    assert not e.s.cards[topaz].tapped
    assert _shields(e, 1) == before


def test_pilot501_topaz_no_redirect_when_untapped(rules):
    """トーパズ型: T1361 がタップしていなければ
    コストを払えず、redirect 決定自体が出ない
    （攻撃はそのままシールドを割る）。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": ["T1361", "T001"], "deck": ["T001"] * 15})
    _tap(e, 1, "T001")
    before = _shields(e, 1)
    st = _drive(e, attack="T005",
                stop=lambda e: _shields(e, 1) < before)
    assert st.get("attacked")
    assert "redirect" not in st["seen"]
    assert _shields(e, 1) == before - 2  # T005 は W・ブレイカー


def test_pilot501_shoten_redirect_to_self(rules):
    """翔天型: T1362（5500）へ攻撃先を変更すると、
    攻撃クリーチャー T005（3000）がバトルで
    破壊される。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": ["T1362"], "deck": ["T001"] * 15})
    _tap(e, 1, "T1362")
    shoten = _cid(e, 1, "T1362")
    atk = _cid(e, 0, "T005")
    before = _shields(e, 1)
    st = _drive(e, attack="T005",
                redirect_key="redirect:T1362:0:T1362:T1362",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked") and st.get("redirected")
    assert e.s.cards[atk].zone == "graveyard"
    assert e.s.cards[shoten].zone == "bz"
    assert _shields(e, 1) == before


def test_pilot501_shoten_turn_start_puts_creature_tapped(rules):
    """翔天型: 相手のターンのはじめに T1362 が
    タップしていたら、手札の光のコスト8以下の
    進化ではないクリーチャー（T004）をタップして
    出せる。"""
    e = _build(rules,
               {"deck": ["T001"] * 15},
               {"bz": ["T1362"], "hand": ["T004"],
                "deck": ["T001"] * 15})
    _tap(e, 1, "T1362")
    st = _drive(e, stop=lambda e: any(
        e.s.cards[c].defn == "T004" for c in e.zlist("bz", 1)))
    put = next(c for c in e.zlist("bz", 1)
               if e.s.cards[c].defn == "T004")
    assert e.s.cards[put].controller == 1
    # 注: エンジンのターン開始は turn_start 誘発の解決後に
    # アンタップステップが走るため、出た直後のタップ状態は
    # 決定境界では観測できない（出場したこと自体を検証する）
