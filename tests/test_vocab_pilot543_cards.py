"""語彙パイロット第543弾の実カード parse テスト（ラウンド577で登録）。

self_break_own_shield 家族1件:
- dmrp06-007 龍装車 マグマジゴク/地獄スクラッパー（ツインパクト。
  クリーチャー面: 出た時/スクラッパー呪文を唱えた時に相手のシールドを
  1つブレイクし、その後自分のシールドを1つブレイクする。呪文面:
  合計パワー5000以下の破壊）
実挙動は full_rules で実カード同士（在場のマグマジゴクが
dmd20-017 スーパー炎獄スクラッパーの詠唱に誘発する）で固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_BREAKS = [{"op": "break", "player": "opp", "count": 1},
           {"op": "break", "player": "you", "count": 1}]

FORM_MAGMAJIGOKU = {
    "id": "dmrp06-007", "name": "龍装車 マグマジゴク/地獄スクラッパー",
    "faces": [
        {"name": "龍装車 マグマジゴク",
         "types": ["creature"], "civs": ["fire"], "cost": 7, "power": 6000,
         "races": ["ドラゴンギルド", "ビートジョッキー"], "mana": 1,
         "keywords": ["speed_attacker", "double_breaker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": _BREAKS},
             {"kind": "trigger",
              "when": {"event": "cast",
                       "subject": {"owner": "you",
                                   "filter": {"types": ["spell"],
                                              "name_has": "スクラッパー"}}},
              "effect": _BREAKS}]},
        {"name": "地獄スクラッパー",
         "types": ["spell"], "civs": ["fire"], "cost": 7, "mana": 1,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "total_power_le": 5000}}]},
    ],
    "text": ("龍装車 マグマジゴク： スピードアタッカー\n"
             "W・ブレイカー\n"
             "このクリーチャーがバトルゾーンに出た時あるいは自分が"
             "名前に《スクラッパー》とある呪文を唱えた時、この"
             "クリーチャーは相手のシールドを１つブレイクする。"
             "その後、自分のシールドを１つブレイクする。"
             "／地獄スクラッパー： S・トリガー\n"
             "相手のクリーチャーを、パワーの合計が5000以下になるように"
             "好きな数選び、破壊する。"),
}


def test_magmajigoku_registered_form():
    d = find(CONV, "dmrp06-007")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_MAGMAJIGOKU
    assert "aliases" not in d["source"]


# ---------- 実挙動（唱えた時誘発） ----------

def _drive(e, hook, limit=900):
    """hook(e, d, keys) は答えのリスト / None（既定） / "stop" を返す。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        ans = hook(e, d, keys)
        if ans == "stop":
            return
        if ans is not None:
            e.answer(ans)
            continue
        kind = d["kind"]
        if kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def _owners(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player)
                  if zone != "bz" or e.s.cards[c].controller == player)


def test_cast_scrapper_spell_triggers_breaks():
    """在場のマグマジゴクが、自分の唱えたスクラッパー呪文
    （dmd20-017 スーパー炎獄スクラッパー）に誘発し、相手のシールドを
    1つブレイクした後、自分のシールドを1つブレイクする。"""
    e = setup(full_rules(),
              {"bz": ["dmrp06-007"], "hand": ["dmd20-017"],
               "mana": ["T005", "T001", "T001", "T001", "T001", "T001"]},
              {"bz": []})
    st = {}

    def hook(e, d, keys):
        if st.get("cast") and len(e.zlist("shield", 0)) == 4 \
                and len(e.zlist("shield", 1)) == 4:
            return "stop"
        if d["kind"] == "main" and not st.get("cast"):
            if "play:dmd20-017" in keys:
                st["cast"] = True
                return [keys.index("play:dmd20-017")]
            return None
        if d["kind"] == "choose_cards":
            return [0]
        return None

    _drive(e, hook)
    assert st.get("cast")
    assert len(e.zlist("shield", 1)) == 4
    assert len(e.zlist("shield", 0)) == 4
    assert "T001" in _owners(e, "hand", 1)
    assert "T001" in _owners(e, "hand", 0)
    assert _owners(e, "graveyard", 0) == ["dmd20-017"]
