"""語彙パイロット第466弾（cards 側）:
play_free_resolve_position（pure 1件）— 対象:
- 28-sec002 邪眼皇ロマノフI世（闇 / コスト7 /
  パワー8000 / 種族 ダークロード, ドラゴン・
  ゾンビ, ナイト、mana 1、keywords
  [double_breaker]）

形（partial そのまま＋resolve_position:
bottom。第200弾の確立形へのドリフト。追加
語彙・エンジン・defs・スキーマ変更なし）:
- CIP「自分の山札を見る。その中から闇の
  カードを１枚選び、自分の墓地に置いてもよい。
  その後、山札をシャッフルする」= partial で
  構築済みの move {select: {zone: deck,
  look: true, filter: {civs: [darkness]},
  count: 1, up_to: true}, to: graveyard} ＋
  shuffle（そのまま使う）。
- 攻撃時「自分の墓地にある闇のコストが６以下
  の呪文を１枚、コストを支払わずに唱えても
  よい。その後、その呪文を自分の山札の一番下
  に置く」= play_free {select: {zone:
  graveyard, filter: {types: [spell], civs:
  [darkness], cost_le: 6}, count: 1,
  up_to: true}, resolve_to: deck,
  resolve_position: bottom}。partial は
  resolve_to: deck まで構築済みで、注記
  「位置指定は play_free に無い」は古い記録
  （第200弾で確立済み。第462弾・ラウンド496の
  dm23rp1-034 照明魚が同文面で登録済み）。

**disposition（実測・ラウンド500で処理済み）**:
対象行の正本 dmpcd03-b03 は converted.yaml に
登録済みで、28-sec002 はその source.aliases の
1件（identity 実測: canon_id は dmpcd03-b03。
aliases 全件は [28-sec002, dm28-s06,
dmc54-008, dmc58-007, dmd25-003, dmex15-a025,
dmpcd02-b06] で、rejects に独自行があったのは
28-sec002 だけ）。よって本行は stale 行で、
**ラウンド500は提出せず、reopen で行を
取り除いただけ**（stale クリーンアップ1件、
新規登録0件 → converted 10,458 不変 /
rejects 1,849 → 1,848、ファミリー完全解消。
第456弾・ラウンド490の dmx11-082 と同型）。
本ファイルはラウンド500でクリーンアップ
済みの形に書き換え済み。

**登録済み正本の実測（潜在的なデータ債務）**:
登録済み dmpcd03-b03 の攻撃時 play_free は
resolve_to / resolve_position を持たず
up_to も無い。本ファイルの実測テストで:
(1) 唱えた呪文は山札の下ではなく墓地に戻る、
(2) 候補2枚では選択が min=1 の強制唱えに
なる、の2点が公式全文と食い違うことを
固定する（第463弾の dm21-006 等 bare 形の
記録と同じ扱い。修正は修復ステージの領分で、
ラウンド500では登録形を直さない）。

登録ブロッカーの確認: rule_convert.split は
(['double_breaker'], 公式全文, [])＝定型所有は
キーワードのみで partial の keywords と一致。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot466 import FORM, PLAY_FREE  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "play_free_resolve_position"
TARGET = "28-sec002"
CANON = "dmpcd03-b03"
ALIASES = ["28-sec002", "dm28-s06", "dmc54-008", "dmc58-007",
           "dmd25-003", "dmex15-a025", "dmpcd02-b06"]


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_target_row_removed_in_round500():
    rows = _reject_rows()
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    # ラウンド500で stale クリーンアップ済み:
    # ファミリー完全解消、対象行は rejects に無い
    assert fam == []
    assert TARGET not in {r["id"] for r in rows}


def test_canon_already_registered():
    assert canon_id(TARGET) == CANON
    a = find(CONVERTED, CANON)
    assert a is not None
    assert a["name"] == FORM["name"]
    assert (a.get("source") or {}).get("aliases") == ALIASES
    # ラウンド500のクリーンアップ後は、alias のうち
    # rejects に独自行を持つものは無い
    ids = {r["id"] for r in _reject_rows()}
    assert [x for x in ALIASES if x in ids] == []


def test_not_registered_anywhere_else():
    for tid in (TARGET, CANON):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
    assert find(str(PROTO), TARGET) is None
    assert find(str(PROTO), CANON) is None


def test_identity_and_split():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "rule_convert", str(ROOT / "tools/rule_convert.py"))
    rc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc)
    # 対象行はラウンド500で rejects から除去済みのため、
    # 原文行（by_product）で split を確認する
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/28.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    row = next(r for r in rows if r["id"] == TARGET)
    kw, rest, abilities = rc.split(row)
    assert kw == ["double_breaker"]   # 定型所有はキーワードのみ
    assert abilities == []
    def norm(s):
        return s.replace(" ", "").replace("\n", "").replace("/", "")
    # rest は定型所有キーワード（W・ブレイカー）の条項を
    # 除いた残り＝CIP と攻撃時の2条項
    assert norm(rest) == norm(FORM["text"].rsplit("\n", 1)[0])


def test_submit_form_parse_and_match_proto():
    d = parse_card(copy.deepcopy({"id": TARGET, **FORM}), TABLES)
    trigs = [a for a in d.abilities if a["kind"] == "trigger"]
    assert len(trigs) == 2
    assert PLAY_FREE in trigs[1]["effect"]
    assert d.keywords == ["double_breaker"]
    proto = proto_card("T1287")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text", "keywords", "abilities"):
        assert proto[k] == FORM[k], ("T1287", k)


def test_official_row_consistency():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/28.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == TARGET)
    assert off["name"] == FORM["name"]
    assert off["text"].rstrip("\n") == FORM["text"]
    assert int(off["cost"]) == FORM["cost"]
    assert int(off["power"]) == FORM["power"]
    assert int(off["mana"]) == FORM["mana"]
    assert off["card_type"] == "クリーチャー"
    assert off["civilization"] == "闇"
    assert off["race"] == "/".join(FORM["races"])


# ---------- 登録済み正本の実測（データ債務） ----------

def _registered_attack(rules, graveyard):
    """登録済み dmpcd03-b03 で攻撃し、攻撃時
    trigger の解決後に相手のチャージで止める。
    選択判断の min を返す。"""
    e = scenario.build(rules, {
        "p0": {"bz": [CANON], "graveyard": graveyard,
               "deck": ["T001"] * 15},
        "p1": {"bz": ["T001"], "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    st = {"attacked": False, "select_min": None}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["attacked"] and d["kind"] == "attack" \
                and d.get("player") == 0 \
                and f"attack:{CANON}:player" in keys:
            st["attacked"] = True
            e.answer([keys.index(f"attack:{CANON}:player")])
            return "ok"
        if st["attacked"] and d["kind"] == "choose_cards" \
                and d.get("player") == 0:
            st["select_min"] = d.get("min")
            e.answer([0])
            return "ok"
        if st["attacked"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            return "stop"
        return None

    for _ in range(4000):
        if e.s.result is not None:
            break
        d = e.advance()
        if d is None:
            break
        r = on_dec(e, d)
        if r == "stop":
            break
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
    assert st["attacked"]
    return e, st


def test_registered_canon_cast_spell_returns_to_graveyard():
    """実測（データ債務1）: 登録済み正本は墓地の
    T056 を唱えて相手の T001 を破壊するが、唱えた
    呪文は公式の「山札の一番下」ではなく墓地に
    戻る（play_free に resolve_to /
    resolve_position が無い。grave_cast は
    play_free には付かない）。"""
    rules = load_rules()
    e, st = _registered_attack(rules, ["T056"])
    tops1 = [e.cdef(c).id for c in e.bz_tops(1)]
    assert tops1 == []                          # T056 で破壊された
    gy0 = [e.s.cards[c].defn for c in e.zlist("graveyard", 0)]
    assert gy0 == ["T056"]                      # 墓地に戻る（債務）
    deck = [e.s.cards[c].defn for c in e.zlist("deck", 0)]
    assert "T056" not in deck                   # 山札の下ではない


def test_registered_canon_cast_is_forced():
    """実測（データ債務2）: 登録済み正本は候補が
    2枚あると選択が min=1（断れない）。公式は
    「唱えてもよい」で、提出形（partial）は
    up_to: true で min=0 になる（本体テストの
    test_1287_may_decline_with_two_candidates と
    対）。"""
    rules = load_rules()
    e, st = _registered_attack(rules, ["T056", "T118"])
    assert st["select_min"] == 1
