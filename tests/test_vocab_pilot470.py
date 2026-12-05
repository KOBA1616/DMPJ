"""語彙パイロット第470弾: cast_from_mana（この呪文を
自分のマナゾーンから唱えてもよい、pure 2件）— 新語彙
mana_cast（第226弾 grave_cast の姉妹）。

センサス（rejects 1,842件を取り直し）: pure 1,696件 /
multi 128件 / 空 gaps 18件。範囲外は第469弾の記録と
同じ。在範囲の pure 家族はすべて4件以下。

精査の結果: 第386・469弾の見送り理由は「マナゾーン
からの詠唱許可の常在形が無い」ことだったが、これは
第226弾 grave_cast（面項目＋_play_options の墓地
スキャン＋解決後は山札の下）の姉妹形として実装できる
（第469弾 summon_from_mana が seen_m 塊で実装済みで
あることと同型）。もう1つの見送り理由「dmrp11-s12 は
モーダル呪文の全面構築が残る」は、モーダル2回選択
（同じもの可）が登録済み dm26ex2-mc004 の modal
{count: 2, repeat: true} で確立済みのため崩れる。
よって pure 2件全件を対象とする。

形（新語彙・エンジン変更あり）:
- 面項目 mana_cast: true — 自分のマナゾーンから
  通常コストで唱える。_play_options に seen_cm 塊を
  追加し play:<defn>:mcast 選択肢を出す。支払いに
  自分自身は使えない（_mana_choices が cid を除外
  する既定、第191弾と同じ）。解決後は通常どおり
  墓地へ（dm25ex3-rp4s11 型）。
- 面項目 mana_cast_bottom: true — マナゾーンから
  唱えた時だけ、解決後に墓地に置くかわりに山札の
  一番下に置く（dmrp11-s12 型。「そうしたら」=
  マナ詠唱への条件付け。手札から唱えた時は通常
  どおり墓地へ）。
- defs.py（Face / CardDef / 検証 / 読込）・
  schema.py＋card.schema.json 再生成・dataaudit の
  _STRUCT_FIELDS・base/types.py の Option / PlayTask
  をセットで変更。

対象:
- dm25ex3-rp4s11 究極の魔誕（闇/火/自然 / コスト5 /
  呪文、keywords [g_strike]、partial 骨格完備で
  未解決は本 gap 1件だけ）。「墓地またはマナゾーン
  から出してもよい」は登録済み dmex15-b052 の
  modal 2択（ゾーンごとの play_free）に up_to: true
  を足した形。canon は自身、aliases は
  [dm25ex3-rp4sec12, dm25rp4-chosec07, dm25rp4-s11,
  dm25rp4-sec12]（rejects に独自行なし）。
- dmrp11-s12 生命と大地と轟破の決断（自然 /
  コスト5 / 呪文、partial は text 断片のみで全面
  構築）。モードは (1) 山札の上1枚をタップして
  マナへ (2) コスト5以下のクリーチャーをマナから
  出す (3) 自分のクリーチャー1体にパワー+3000と
  第139弾の確立形 allow attack_creature
  {other: {tapped: false}} をこのターン付与。
  canon は自身、aliases は [dmart04-002]（rejects
  に独自行なし）。
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
実測）。rule_convert.split は dm25ex3-rp4s11 で
kw [g_strike] のみ消費（rest は3条項）、dmrp11-s12
で None ＝ツール側ブロッカーなし。

proto: T1292（dm25ex3-rp4s11 型）/ T1293
（dmrp11-s12 型）/ T1294（判別役: コスト4の
デーモン・コマンド素体）。判別役は既存 proto も
流用: T001（自然素体）/ T008（闇マナ役）/
T277（火マナ役）/ T003（水の呪文＝マナ役・
mana_cast 無しの判別）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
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

TEXT_A = ("{GS} G・ストライク\n"
          "この呪文を自分のマナゾーンから唱えてもよい。\n"
          "コスト４以下のデーモン・コマンドを１つ、自分の、墓地またはマナゾーンから出してもよい。\n"
          "コスト６以下のデーモン・コマンドを１つ、自分の、墓地またはマナゾーンから出してもよい。")


def _clause(n):
    f = {"types": ["creature"], "races": ["デーモン・コマンド"],
         "cost_le": n}
    return {"op": "modal", "count": 1, "modes": [
        [{"op": "play_free",
          "select": {"zone": "graveyard", "owner": "you",
                     "filter": f, "count": 1, "up_to": True}}],
        [{"op": "play_free",
          "select": {"zone": "mana", "owner": "you",
                     "filter": f, "count": 1, "up_to": True}}]]}


FORM_A = {"id": "dm25ex3-rp4s11", "name": "究極の魔誕",
          "types": ["spell"], "civs": ["darkness", "fire", "nature"],
          "cost": 5, "mana": 1, "text": TEXT_A,
          "keywords": ["g_strike"], "mana_cast": True,
          "spell": [_clause(4), _clause(6)]}

TEXT_B = ("この呪文を自分のマナゾーンから唱えてもよい。そうしたら、唱えた後、墓地に置くかわりに自分の山札の一番下に置く。\n"
          "次の中から２回選ぶ。（同じものを選んでもよい）\n"
          "→自分の山札の上から１枚目を、タップしてマナゾーンに置く。\n"
          "→コスト５以下のクリーチャーを１体、自分のマナゾーンからバトルゾーンに出す。\n"
          "→このターン、自分のクリーチャー１体はパワーを+3000され、タップまたはアンタップしているクリーチャーを攻撃できる。")
MODAL_B = {"op": "modal", "count": 2, "repeat": True, "modes": [
    [{"op": "move",
      "select": {"zone": "deck", "owner": "you", "from_top": 1},
      "to": "mana", "reason": "put", "tapped": True}],
    [{"op": "play_free",
      "select": {"zone": "mana", "owner": "you",
                 "filter": {"types": ["creature"], "cost_le": 5},
                 "count": 1}}],
    [{"op": "modify",
      "select": {"zone": "bz", "owner": "you",
                 "filter": {"types": ["creature"]}, "count": 1},
      "mod": {"power": 3000,
              "allow": [{"action": "attack_creature",
                         "other": {"tapped": False}}]},
      "duration": "end_of_turn"}]]}
FORM_B = {"id": "dmrp11-s12", "name": "生命と大地と轟破の決断",
          "types": ["spell"], "civs": ["nature"], "cost": 5,
          "mana": 1, "text": TEXT_B, "mana_cast": True,
          "mana_cast_bottom": True, "spell": [MODAL_B]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive(e, play_key=None, modes=(), stop=None, limit=800):
    """汎用ドライバ。play_key が main に現れたら1回だけ
    選び、choose_mode は modes の列を順に答え（尽きたら
    mode:0）、choose_cards は先頭1件を選ぶ。"""
    modes = list(modes)
    played = []
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if stop is not None and stop(e):
            return played
        if kind == "main" and play_key and play_key in keys \
                and not played:
            played.append(play_key)
            e.answer([keys.index(play_key)])
        elif kind == "choose_mode":
            m = modes.pop(0) if modes else 0
            e.answer([keys.index(f"mode:{m}")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer([0] if d.get("max", 1) >= 1 and keys else [])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop is not None and stop(e):
            return played
    return played


def _main_keys(e, player=0, limit=400):
    seen = []
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == player:
            seen.append(keys)
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if seen and e.s.turn > 1:
            break
    return seen


# ---------- parse / validation ----------

def test_pilot470_proto_parse(rules):
    a = proto_card("T1292")
    for k in ("name", "types", "civs", "cost", "mana", "text",
              "keywords", "spell"):
        assert a[k] == FORM_A[k], k
    assert a["mana_cast"] is True
    assert "mana_cast_bottom" not in a
    da = rules.cards["T1292"]
    assert da.mana_cast is True and da.mana_cast_bottom is False
    b = proto_card("T1293")
    for k in ("name", "types", "civs", "cost", "mana", "text",
              "spell"):
        assert b[k] == FORM_B[k], k
    assert b["mana_cast"] is True and b["mana_cast_bottom"] is True
    db = rules.cards["T1293"]
    assert db.mana_cast is True and db.mana_cast_bottom is True
    h = proto_card("T1294")
    assert h["races"] == ["デーモン・コマンド"] and h["cost"] == 4


def test_pilot470_form_raw_parse():
    for form in (FORM_A, FORM_B):
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.mana_cast is True
        assert d.spell == form["spell"]
    assert parse_card(copy.deepcopy(FORM_A), TABLES) \
        .mana_cast_bottom is False
    assert parse_card(copy.deepcopy(FORM_B), TABLES) \
        .mana_cast_bottom is True


def test_pilot470_bad_flag_rejected():
    for key in ("mana_cast", "mana_cast_bottom"):
        f = copy.deepcopy(FORM_A)
        f[key] = "yes"
        with pytest.raises(DefError):
            parse_card(f, TABLES)


# ---------- 実挙動: T1292（究極の魔誕型） ----------

def test_mana_cast_offered_and_resolves_to_graveyard(rules):
    """T1292 がマナゾーンにあれば :mcast が提示され、
    支払って唱えると第1条項で墓地の T1294、第2条項で
    マナの T1294 が出て、呪文自身は墓地へ行く。"""
    e = _build(rules,
               {"mana": ["T1292", "T1294", "T008", "T277",
                         "T001", "T001", "T001"],
                "graveyard": ["T1294"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T1292:mcast", modes=[0, 1],
                    stop=lambda e: len(_defns(e, "bz")) >= 2
                    and "T1292" in _defns(e, "graveyard"))
    assert played == ["play:T1292:mcast"]
    assert _defns(e, "bz").count("T1294") == 2
    assert "T1292" in _defns(e, "graveyard")  # 解決後は墓地
    assert "T1292" not in _defns(e, "mana")


def test_no_mcast_without_flag(rules):
    """判別: mana_cast の無い呪文 T003 がマナゾーンに
    あっても :mcast 選択肢は出ない。"""
    e = _build(rules,
               {"mana": ["T003", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    seen = _main_keys(e)
    assert seen
    for keys in seen:
        assert not any(k.endswith(":mcast") for k in keys), keys


def test_no_mcast_from_hand(rules):
    """判別: T1292 が手札にあるだけでは :mcast は
    出ない（通常の play:T1292 は出る）。"""
    e = _build(rules,
               {"hand": ["T1292"],
                "mana": ["T008", "T277", "T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    seen = _main_keys(e)
    assert seen
    flat = [k for keys in seen for k in keys]
    assert "play:T1292" in flat
    assert not any(k.endswith(":mcast") for k in flat)


# ---------- 実挙動: T1293（轟破の決断型） ----------

def test_mana_cast_bottom_when_cast_from_mana(rules):
    """T1293 をマナゾーンから唱えると、モード1を2回
    選んで山札の上2枚がタップしてマナに置かれ、
    呪文自身は墓地ではなく山札の一番下へ行く。"""
    e = _build(rules,
               {"mana": ["T1293", "T001", "T001", "T001",
                         "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    before_mana = len(_defns(e, "mana"))
    played = _drive(e, play_key="play:T1293:mcast", modes=[0, 0],
                    stop=lambda e: "T1293" in _defns(e, "deck"))
    assert played == ["play:T1293:mcast"]
    assert _defns(e, "deck")[-1] == "T1293"      # 山札の一番下
    assert "T1293" not in _defns(e, "graveyard")
    assert len(_defns(e, "mana")) == before_mana - 1 + 2


def test_hand_cast_goes_to_graveyard_and_mode2(rules):
    """判別: T1293 を手札から唱えた時は通常どおり
    墓地へ行く。モード2でマナの T001 が出る。"""
    e = _build(rules,
               {"hand": ["T1293"],
                "mana": ["T001", "T003", "T003", "T003", "T003"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive(e, play_key="play:T1293", modes=[1, 0],
                    stop=lambda e: "T1293" in _defns(e, "graveyard")
                    and len(_defns(e, "bz")) >= 1)
    assert played == ["play:T1293"]
    assert "T1293" in _defns(e, "graveyard")     # 手札詠唱は墓地
    assert "T1293" not in _defns(e, "deck")
    assert _defns(e, "bz").count("T001") >= 1    # モード2で出た
