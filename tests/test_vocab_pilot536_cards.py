"""語彙パイロット第536弾の実カード parse テスト（第570弾で登録）。

w_mekurade 家族2件:
- dm26sd1-l001 「勝利」の頂カイザー「刃鬼」（W・シンパシー：ハンター＋
  ジャストダイバー＋召喚／攻撃時ハンター・W・メクレイド10＋SA付与）
- dm26sd1-m003f 邪闘 シス（CIP パワー−∞＋攻撃時 may アビス・W・メクレイド5）

登録形は partial の既存能力を先頭に、原文の順で W・メクレイド誘発が続く。
"""
from pathlib import Path

from tests._conv_cache import find

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_JINKI = {'id': 'dm26sd1-l001',
 'name': '「勝利」の頂カイザー「刃鬼」',
 'types': ['creature'],
 'civs': ['water', 'fire', 'nature'],
 'cost': 11,
 'power': 17000,
 'races': ['レッド・コマンド・ドラゴン', 'ジャイアント・ハンター', 'ゼニス'],
 'mana': 1,
 'keywords': ['triple_breaker'],
 'abilities': [{'kind': 'static',
                'zone': 'hand',
                'affects': 'self',
                'mod': {'cost': {'amount': -1,
                                 'count': {'zone': 'bz',
                                           'owner': 'you',
                                           'filter': {'types': ['creature'],
                                                      'race_has': 'ハンター'}}}}},
               {'kind': 'trigger',
                'when': {'event': 'move', 'to': 'bz', 'subject': 'self'},
                'effect': [{'op': 'modify',
                            'select': {'ref': 'self'},
                            'mod': {'deny': ['be_chosen', 'be_attacked']},
                            'duration': 'until_next_own_turn_start'}]},
               {'kind': 'trigger',
                'when': {'event': 'move', 'to': 'bz', 'subject': 'self', 'reason': 'summon'},
                'effect': [{'op': 'mekurade',
                            'filter': {'types': ['creature'], 'race_has': 'ハンター'},
                            'cost_le': 10,
                            'look': 6,
                            'count': 2}]},
               {'kind': 'trigger',
                'when': {'event': 'attack', 'subject': 'self'},
                'effect': [{'op': 'mekurade',
                            'filter': {'types': ['creature'], 'race_has': 'ハンター'},
                            'cost_le': 10,
                            'look': 6,
                            'count': 2}]},
               {'kind': 'static',
                'affects': 'self',
                'if': {'cmp': [{'count': {'zone': 'shield', 'owner': 'opp'}}, '>=', 5]},
                'mod': {'grant': ['speed_attacker']}}],
 'text': 'シンパシー：自分のハンター・クリーチャー（このカードの実行コストを、自分のハンター・クリーチャー１体につき１少なくする。ただしコストは０以下にならない）\n'
         'ジャストダイバー\n'
         'T・ブレイカー （このクリーチャーはシールドを３つブレイクする）\n'
         'このクリーチャーが召喚によって出た時または攻撃する時、ハンター・W・メクレイド10する。（自分の山札の上から６枚を見る。その中から指定の種族で指定のコスト以下のカードを２枚まで、コストを支払わずに実行してもよい。残りを好きな順序で山札の下に置く）\n'
         '相手のシールドが５つ以上あれば、このクリーチャーに「スピードアタッカー」を与える。'}

FORM_SIS = {'id': 'dm26sd1-m003f',
 'name': '邪闘 シス',
 'types': ['creature'],
 'civs': ['darkness'],
 'cost': 6,
 'power': 9000,
 'races': ['アビスキマイラ'],
 'mana': 1,
 'keywords': ['abyss_rush', 'double_breaker'],
 'abilities': [{'kind': 'trigger',
                'when': {'event': 'move', 'to': 'bz', 'subject': 'self'},
                'effect': [{'op': 'modify',
                            'select': {'zone': 'bz', 'owner': 'opp', 'count': 1},
                            'mod': {'power': -999999},
                            'duration': 'end_of_turn'}]},
               {'kind': 'trigger',
                'when': {'event': 'attack', 'subject': 'self'},
                'effect': [{'op': 'may',
                            'body': [{'op': 'mekurade',
                                      'filter': {'types': ['creature'], 'race_has': 'アビス'},
                                      'cost_le': 5,
                                      'look': 6,
                                      'count': 2}]}]}],
 'text': 'アビスラッシュ（このクリーチャーを自分の墓地から召喚してもよい。そうしたら、このターン、このクリーチャーはプレイヤーを攻撃でき、このターンの終わりに山札の下に置かれる）\n'
         'W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n'
         'このクリーチャーが出た時、相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーのパワーを －∞ する。（パワー０以下のクリーチャーは破壊される）\n'
         'このクリーチャーが攻撃する時、アビス・W・メクレイド５してもよい。（自分の山札の上から６枚を見る。その中から指定の種族で指定のコスト以下のカードを２枚まで、コストを支払わずに実行してもよい。残りを好きな順序で山札の下に置く）'}


def test_jinki_registered_form():
    d = find(CONV, "dm26sd1-l001")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_JINKI


def test_sis_registered_form():
    d = find(CONV, "dm26sd1-m003f")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_SIS
