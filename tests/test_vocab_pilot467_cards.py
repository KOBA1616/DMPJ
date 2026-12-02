"""語彙パイロット第467弾（cards 側）:
opponent_creature_entry_limit_two_per_turn
（pure 2件全件）— 対象:
- dm26ex1-n017 冥土人形クリン・ラビィ（水 /
  コスト3 / パワー3000 / 種族 デスパペット、
  mana 1、keywords なし）
- dm26ex2-019 ワダエビノミコト（水 / コスト3 /
  パワー4000 / 種族 ミズガミ, ロスト・
  クルセイダー、mana 1、keywords [g_strike]）

形（全面構築。第452弾の確立形へのドリフト。
追加語彙・エンジン・defs・スキーマ変更なし）:
- 制限条項「各ターン、相手はクリーチャーを
  ２体までしか出せない」= static {enter_limit:
  {count: 2}}（第452弾、登録済み dm23rp1-027 の
  クリーチャー面と同形。執行は制限される側自身の
  ターンでのみ効くため「各ターン、相手は」の
  文面と意味論は一致）。
- ジャストダイバー = 定型変換（rule_convert.
  split）が作る確立形 trigger {when: {event:
  move, to: bz, subject: self}, effect:
  [modify {select: {ref: self}, mod: {deny:
  [be_chosen, be_attacked]}, duration:
  until_next_own_turn_start}]}（登録済み
  dm22rp1-056 と同形。split 実測で両行とも
  生成済み）。
- n017 のみ「各ターンに１度、自分のデスパ
  ペットが出た時、カードを１枚引いてもよい」=
  trigger {once_per_turn: true, when: {event:
  move, to: bz, subject: {owner: you, filter:
  {types: [creature], race_has: デスパペット}}},
  effect: [may [draw 1]]}（登録済み dm23sd2-004
  星姫械 シリエスの確立形、種族のみ差し替え）。

disposition: 両行とも partial の無い未試行
raw 行（reason 無し）。identity 実測で canon は
両件とも自身、dm26ex1-n017 の aliases は
[dm26ex1-secn017]（rejects に独自行なし）、
dm26ex2-019 は aliases なし。stale 行ではない
（第466弾の教訓で選定段階に実測済み）。

ラウンド501で登録済み（新規登録2件、
ファミリー完全解消。+2 → converted 10,460 /
rejects 1,846。登録形は提出形と完全一致
〔source 以外の全フィールド〕、n017 は
abilities 3件・keywords なし・source.aliases に
[dm26ex1-secn017] が入った。019 は書かれた形で
abilities 2件・keywords [g_strike]・alias
なし）。対象行は reason が無いため reopen の
出力は0件が正常（ラウンド423・428・450・451の
実測どおり）で、submit が登録成功時に rejects
から両行を除去した。本ファイルは登録形に
書き換え済み。

登録ブロッカーの確認: rule_convert.split は
n017 が ([], 残り2条項, [ジャストダイバー
trigger])、019 が ([g_strike], 残り1条項,
[ジャストダイバー trigger])＝定型所有は
019 の g_strike のみで、残りは本弾の形で
すべて表せる。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので _conv_cache を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests._conv_cache import PROTO, find, proto_card  # noqa: E402
from tests.test_vocab_pilot467 import (  # noqa: E402
    FORM_A, FORM_B, JUST_DIVER)

CONVERTED = cardstore.converted_path(DATA)

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
GAP = "opponent_creature_entry_limit_two_per_turn"
TARGETS = ("dm26ex1-n017", "dm26ex2-019")
ALIAS_A = "dm26ex1-secn017"
FORMS = ((TARGETS[0], FORM_A), (TARGETS[1], FORM_B))


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def _official(cid, product_file):
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product" / product_file)
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    return next(r for r in rows if r["id"] == cid)


def test_targets_registered():
    rows = _reject_rows()
    ids = {r["id"] for r in rows}
    # ラウンド501で登録済み: ファミリーは完全解消
    fam = sorted(r["id"] for r in rows
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    for cid, form in FORMS:
        assert cid not in ids  # 漏れ0
        a = find(CONVERTED, cid)
        assert a is not None
        # 登録形 == 提出形（source 以外の全フィールド）
        assert {k: v for k, v in a.items() if k != "source"} == \
            {"id": cid, **form}
        assert a["abilities"] == form["abilities"]
        assert a["text"] == form["text"]  # text は公式全文
        assert not (a.get("source") or {}).get("unsupported")
    # n017: abilities 3件・keywords なし・alias は
    # validate が source.aliases に自動付与
    a = find(CONVERTED, TARGETS[0])
    assert len(a["abilities"]) == 3
    assert "keywords" not in a
    assert (a.get("source") or {}).get("aliases") == [ALIAS_A]
    # 019: 書かれた形で abilities 2件・keywords
    # [g_strike]・alias なし
    b = find(CONVERTED, TARGETS[1])
    assert len(b["abilities"]) == 2
    assert b["keywords"] == ["g_strike"]
    assert not (b.get("source") or {}).get("aliases")


def test_identity_not_stale():
    for cid, form in FORMS:
        assert canon_id(cid) == cid  # 正本は自身（stale 行でない）
    assert aliases_for(FORM_A["name"], TARGETS[0]) == [ALIAS_A]
    assert aliases_for(FORM_B["name"], TARGETS[1]) == []
    # alias に独自行は無い（登録後も rejects に残らない）
    assert ALIAS_A not in {r["id"] for r in _reject_rows()}


def test_not_registered_anywhere_else():
    for tid in TARGETS + (ALIAS_A,):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_identity_and_split():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "rule_convert", str(ROOT / "tools/rule_convert.py"))
    rc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc)

    def norm(s):
        return s.replace(" ", "").replace("\n", "").replace("/", "")

    kw, rest, abilities = rc.split(_official(TARGETS[0], "26ex1.jsonl"))
    assert kw == []                       # 定型所有キーワードなし
    assert abilities == [JUST_DIVER]      # ジャストダイバーは定型変換
    # rest は残り2条項（出場ドロー＋制限）
    assert norm(rest) == norm(FORM_A["text"].split("\n", 1)[1])

    kw, rest, abilities = rc.split(_official(TARGETS[1], "26ex2.jsonl"))
    assert kw == ["g_strike"]             # 定型所有は G・ストライクのみ
    assert abilities == [JUST_DIVER]
    # rest は制限条項のみ
    assert norm(rest) == norm(FORM_B["text"].rsplit("\n", 1)[1])


def test_submit_form_parse_and_match_proto():
    for tid, form in (("T1288", FORM_A), ("T1289", FORM_B)):
        d = parse_card(copy.deepcopy(form), TABLES)
        kinds = [a["kind"] for a in d.abilities]
        # g_strike は parse で trigger 1件に展開される
        # （キーワード展開。ラウンド491の double_breaker
        # 展開と同じ扱い）
        expand = 1 if "g_strike" in (form.get("keywords") or []) else 0
        assert len(d.abilities) == len(form["abilities"]) + expand
        for ab in form["abilities"]:
            assert ab in d.abilities, ab
        assert d.keywords == (form.get("keywords") or [])
        proto = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities"):
            assert proto[k] == form[k], (tid, k)
        assert proto.get("keywords") == form.get("keywords"), tid
        assert kinds[-1] == "static"  # 制限条項は末尾の常在型


def test_official_row_consistency():
    for cid, form, pf in ((TARGETS[0], FORM_A, "26ex1.jsonl"),
                          (TARGETS[1], FORM_B, "26ex2.jsonl")):
        off = _official(cid, pf)
        assert off["name"] == form["name"]
        assert off["text"].rstrip("\n") == form["text"]
        assert int(off["cost"]) == form["cost"]
        assert int(off["power"]) == form["power"]
        assert int(off["mana"]) == form["mana"]
        assert off["card_type"] == "クリーチャー"
        assert off["civilization"] == "水"
        assert off["race"] == "/".join(form["races"])
