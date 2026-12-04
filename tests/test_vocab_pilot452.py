"""語彙パイロット第452弾: 「相手は自身のターンに
クリーチャーを N 体までしかバトルゾーンに出せない」
（opponent_summon_limit_per_turn、pure 2件全件）。

センサス（rejects 1,877件を取り直し）: pure 1,729件
（971家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下（ロングテール）。第450弾・
第451弾で個別評価して見送った候補（cost_sum_of_revealed /
spell_replay / shield_manipulation / dokindam_gacha /
victory_icon_filter / climax_dorongo / doron_go /
cancel_attack / next_spell_cost_reduction / flying /
dynamic_name_reference_filter / conditional_resummon）は
覆す根拠が無く再提案しない。残置群（dm27-051 の
発生源紐づけ、dmr09-v01 の複合）も避けた。

選定根拠: opponent_summon_limit_per_turn は pure 2件
とも同型の常在型（相手のクリーチャー出場体数の制限）
で、制限の読み取りは第261弾 cast_limit（呪文を唱える
回数の制限）の先例と対になる形に最小の新規語彙
static キー enter_limit {count} を足すだけで成立する。
出場の数えは既存の turn_counters entered:{p}
（このターンにバトルゾーンに出たクリーチャー全件。
効果による出場も数える）を使い、執行点は cast_limit と
同じ _play_options の選択肢フィルタ（第261弾の先例の
範囲: 効果による出場そのものは止めず、出た分は数える）。

対象:
- dm23rp1-027 星姫械 マリハダル / レプリカ・オークション:
  クリーチャー面 static {enter_limit: {count: 2}}。
  partial はクリーチャー面の骨格のみ（faces 無し・
  text は条項のみ）なので **補完あり: faces（両面の
  構築）＋text（両面の公式全文）＋abilities**。
  呪文面レプリカ・オークション（光/コスト5）は既存 op の
  組み合わせ: choose {zone: deck, from_top: 3, look,
  count: all, as: pile} → choose {ref: pile, count: 1,
  as: s} → move {ref: s, to: shield, reason: charge}
  （シールド化。登録済み dm25rp2-056 の move to shield
  reason: charge）→ move {ref: pile, count: all,
  to: deck, reason: put, position: bottom,
  order: choose}（残りを好きな順序で山札の下へ。
  pile 形は登録済み dm22-043、position: bottom は
  move の既定が top のため必須）。
- dmbd15-be8 無双の縛り 達閃 / パシフィック・スパーク:
  クリーチャー面 static {enter_limit: {count: 1}}。
  partial は faces 構築済み（keywords [blocker,
  last_burst]、呪文面 spell 構築済み）で未解決は
  本 gap だけ。**補完あり: abilities のみ**。

文面の読み: マリハダルは「相手のターン中、相手は
クリーチャーを２体までしか出せない」、達閃は「相手は、
自身のターンに１体しかクリーチャーをバトルゾーンに
出せない」。どちらも制限が効くのは制限される側自身の
ターンだけなので、_enter_limit は active == p の時だけ
読む（相手ターン中に効果で出た分は制限しない）。

エンジン変更: dmsim/cards/defs.py（ABILITY_KEYS に
enter_limit を追加＋static 専用 {count: int >= 0} の
検証）、dmsim/engine/turn.py（_enter_limit の新設
〔相手の場の enter_limit 常在型の最小値。cast_limit の
_cast_limit と対〕＋_play_options で entered:{p} が
上限に達したらクリーチャー面の選択肢を出さない）、
data/schema/card.schema.json を再生成（差分は
enter_limit 1行のみ）。新規の状態フィールドは無い
（既存 turn_counters を使う）ため Rust state.rs
ミラーは不要。エンジンを触るため verified_engine の
ハッシュは古くなるが、rust_stamp は第445弾起因で
既に stale（Python のみ動作）で、本弾でも再記録しない。

proto: T1253（dm23rp1-027 型）/ T1254（dmbd15-be8 型）。
判別役: T1255（enter_limit {count: 0} = 1体も出せない）/
T001（コスト2素体クリーチャー。召喚役とマナ役）/
T1252（自然コスト7呪文。上限到達後も呪文は出せる判別）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME_A = "星姫械 マリハダル / レプリカ・オークション"
TEXT_A = ("星姫械 マリハダル: 相手のターン中、相手はクリーチャーを"
          "２体までしか出せない。／レプリカ・オークション: 自分の"
          "山札の上から３枚を見る。そのうちの１枚をシールド化し、"
          "その後、残りを好きな順序で山札の下に置く。")
STATIC_A = {"kind": "static", "enter_limit": {"count": 2}}
SPELL_A = [
    {"op": "choose",
     "select": {"zone": "deck", "owner": "you", "from_top": 3,
                "look": True, "count": "all"},
     "as": "pile"},
    {"op": "choose", "select": {"ref": "pile", "count": 1}, "as": "s"},
    {"op": "move", "select": {"ref": "s", "count": "all"},
     "to": "shield", "reason": "charge"},
    {"op": "move", "select": {"ref": "pile", "count": "all"},
     "to": "deck", "reason": "put", "position": "bottom",
     "order": "choose"},
]
FORM_A = {"id": "dm23rp1-027", "name": NAME_A, "mana": 1,
          "text": TEXT_A,
          "faces": [
              {"name": "星姫械 マリハダル", "types": ["creature"],
               "civs": ["light"], "cost": 2, "power": 2000,
               "races": ["メカ・デル・ステラ"],
               "abilities": [STATIC_A]},
              {"name": "レプリカ・オークション", "types": ["spell"],
               "civs": ["light"], "cost": 5, "spell": SPELL_A},
          ]}

NAME_B = "無双の縛り 達閃 / パシフィック・スパーク"
TEXT_B = ("無双の縛り 達閃: ブロッカー / 相手は、自身のターンに"
          "１体しかクリーチャーをバトルゾーンに出せない。 / "
          "ラスト・バースト / "
          "パシフィック・スパーク: 相手のクリーチャーをすべて"
          "タップする。")
STATIC_B = {"kind": "static", "enter_limit": {"count": 1}}
SPELL_B = [{"op": "tap",
            "select": {"zone": "bz", "owner": "opp",
                       "filter": {"types": ["creature"]},
                       "count": "all"}}]
FORM_B = {"id": "dmbd15-be8", "name": NAME_B, "mana": 1,
          "text": TEXT_B,
          "faces": [
              {"name": "無双の縛り 達閃", "types": ["creature"],
               "civs": ["light"], "cost": 6, "power": 4500,
               "races": ["メタリカ"],
               "keywords": ["blocker", "last_burst"],
               "abilities": [STATIC_B]},
              {"name": "パシフィック・スパーク", "types": ["spell"],
               "civs": ["light"], "cost": 3, "spell": SPELL_B},
          ]}

FORMS = (("T1253", FORM_A), ("T1254", FORM_B))


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _drive(e, on_main, stop_turn, limit=3000):
    """main 判断で on_main(e, d, keys) が答え（index の
    リスト）を返したらそれを答え、他は pass / 最小答えで
    流す汎用ドライバ。stop_turn を超えたら止める。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            ans = on_main(e, d, keys)
            if ans is not None:
                e.answer(ans)
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn > stop_turn:
            break


def _summoner(defn):
    """main で defn の play 選択肢があれば即召喚する
    on_main。提示された main の play 選択肢を記録する。"""
    seen = []

    def on_main(e, d, keys):
        if d.get("player") != 0:
            return None
        seen.append((e.s.turn,
                     [k for k in keys if k.startswith("play:")]))
        hit = [i for i, k in enumerate(keys)
               if k.startswith(f"play:{defn}")]
        return [hit[0]] if hit else None

    return on_main, seen


def _bz_count(e, p, defn):
    return sum(1 for c in e.bz_tops(p) if e.cdef(c).id == defn)


# ---------- parse / validation ----------

def test_pilot452_proto_parse(rules):
    for tid, form in FORMS:
        c = proto_card(tid)
        for k in ("name", "mana", "text", "faces"):
            assert c[k] == form[k], (tid, k)
        d = rules.cards[tid]
        for ab in form["faces"][0]["abilities"]:
            assert ab in d.faces[0].abilities, (tid, ab)
        assert d.faces[1].spell == form["faces"][1]["spell"]
    parse_card(proto_card("T1255"), TABLES)
    parse_card(proto_card("T001"), TABLES)
    parse_card(proto_card("T1252"), TABLES)


def test_pilot452_form_raw_parse():
    for _, form in FORMS:
        d = parse_card(copy.deepcopy(form), TABLES)
        for ab in form["faces"][0]["abilities"]:
            assert ab in d.faces[0].abilities, ab
        assert d.faces[1].spell == form["faces"][1]["spell"]


def test_pilot452_def_errors():
    bad_kind = copy.deepcopy(FORM_B)
    bad_kind["faces"][0]["abilities"] = [
        {"kind": "trigger", "when": {"event": "move", "to": "bz",
                                      "subject": "self"},
         "enter_limit": {"count": 1}, "effect": []}]
    bad_count_type = copy.deepcopy(FORM_B)
    bad_count_type["faces"][0]["abilities"][0]["enter_limit"] = \
        {"count": "1"}
    bad_extra_key = copy.deepcopy(FORM_B)
    bad_extra_key["faces"][0]["abilities"][0]["enter_limit"] = \
        {"count": 1, "zone": "bz"}
    bad_negative = copy.deepcopy(FORM_B)
    bad_negative["faces"][0]["abilities"][0]["enter_limit"] = \
        {"count": -1}
    for bad in (bad_kind, bad_count_type, bad_extra_key, bad_negative):
        with pytest.raises(DefError):
            parse_card(bad, TABLES)


# ---------- 制限の読み取り（単体） ----------

def test_enter_limit_read_and_turn_gating(rules):
    """_enter_limit は相手の場の常在型の最小値を返し、
    制限される側自身のターンにだけ効く。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": ["T1253", "T1255"], "deck": ["T001"] * 15})
    assert e.s.active == 0
    assert e._enter_limit(0) == 0  # T1253 の 2 と T1255 の 0 の最小値
    assert e._enter_limit(1) is None  # 発生源の持ち主自身は制限されない


# ---------- 実挙動 ----------

def test_limit_two_summons_per_turn(rules):
    """dm23rp1-027 型（2体まで）: 自分のターンに3体目は
    提示されず、次の自分のターンには再び出せる。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"bz": ["T1253"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=3)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1 and all("play:T001" in play for play in turn1)
    assert len(turn1) == 2  # 2体で打ち止め（3体目の main は来ない）
    turn3 = [play for t, play in seen if t == 3]
    assert turn3 and "play:T001" in turn3[0]  # 次のターンで回復
    assert _bz_count(e, 0, "T001") >= 3


def test_limit_one_and_spells_still_offered(rules):
    """dmbd15-be8 型（1体まで）: 1体出したらクリーチャーは
    提示されなくなるが、呪文は同じターンに提示され続ける。"""
    e = _build(rules,
               {"hand": ["T001", "T001", "T1252"],
                "mana": ["T001"] * 9, "deck": ["T001"] * 15},
               {"bz": ["T1254"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=1)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1[0] == ["play:T001", "play:T1252"] or \
        set(turn1[0]) == {"play:T001", "play:T1252"}
    assert any(play == ["play:T1252"] for play in turn1[1:])
    assert _bz_count(e, 0, "T001") == 1


def test_limit_zero_no_creature_offered(rules):
    """判別役 T1255（0体まで）: クリーチャーは最初から
    提示されず、呪文だけが提示される。"""
    e = _build(rules,
               {"hand": ["T001", "T1252"], "mana": ["T001"] * 9,
                "deck": ["T001"] * 15},
               {"bz": ["T1255"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=1)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1 and all("play:T001" not in play for play in turn1)
    assert any("play:T1252" in play for play in turn1)
    assert _bz_count(e, 0, "T001") == 0


def test_no_source_no_limit(rules):
    """対照: 発生源が無ければ同じターンに3体出せる。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=1)
    turn1 = [play for t, play in seen if t == 1]
    assert len(turn1) == 3
    assert _bz_count(e, 0, "T001") == 3


def test_source_controller_not_limited(rules):
    """発生源の持ち主自身は制限されない: T1253 を出した
    側は自分のターンに2体とも召喚できる。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": ["T1253"], "hand": ["T001", "T001"],
                "mana": ["T001"] * 4, "deck": ["T001"] * 15})

    def on_main(e, d, keys):
        if d.get("player") != 1 or e.s.turn != 2:
            return None
        hit = [i for i, k in enumerate(keys)
               if k.startswith("play:T001")]
        return [hit[0]] if hit else None

    _drive(e, on_main, stop_turn=2)
    assert _bz_count(e, 1, "T001") == 2


def test_replica_auction_spell_face(rules):
    """T1253 呪文面: 山札の上から3枚を見て1枚をシールド化し、
    残りは山札の下へ。シールドは1枚増え、山札は1枚減る。"""
    e = _build(rules,
               {"hand": ["T1253"],
                "mana": ["T1255"] + ["T001"] * 4,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    state = {}

    def on_main(e, d, keys):
        if d.get("player") != 0 or e.s.turn != 1:
            return None
        hit = [i for i, k in enumerate(keys)
               if k == "play:T1253:1"]
        if not hit:
            return None
        state["top3"] = [e.cdef(c).id
                         for c in e.zlist("deck", 0)][:3]
        state["shields"] = [e.cdef(c).id
                            for c in e.zlist("shield", 0)]
        state["deck"] = len(e.zlist("deck", 0))
        return [hit[0]]

    def drive(limit=600):
        for _ in range(limit):
            d = e.advance()
            if d is None:
                break
            keys = [o["key"] for o in d["options"]]
            if d["kind"] == "main":
                ans = on_main(e, d, keys)
                if ans is not None:
                    e.answer(ans)
                    continue
            if d["kind"] == "choose_cards":
                e.answer([0])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
            if "top3" in state and e.s.turn >= 2:
                break

    drive()
    assert "top3" in state
    shields = [e.cdef(c).id for c in e.zlist("shield", 0)]
    assert len(shields) == len(state["shields"]) + 1
    assert len(e.zlist("deck", 0)) == state["deck"] - 1
    added = list(shields)
    for s in state["shields"]:
        added.remove(s)
    assert len(added) == 1 and added[0] in state["top3"]
    rest = list(state["top3"])
    rest.remove(added[0])
    bottom2 = [e.cdef(c).id for c in e.zlist("deck", 0)][-2:]
    assert sorted(bottom2) == sorted(rest)
    assert [e.cdef(c).id for c in e.zlist("graveyard", 0)] == ["T1253"]
