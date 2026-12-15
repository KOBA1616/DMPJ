# 採否・自動デッキ作りを山札可視(cheat)と公平(FAIR)の両基準で比べる（2026-12-15）

日次(autohunt)は、同じ入口・同じ局で両基準を毎回測って記録する: `adoption.adopted_cheat / adopted_fair`（最終の採否は `adopt_basis`=cheat|fair|both|either、既定 cheat）、
自動デッキ作りは `autodeck_objectives`（既定 cheat と fair を順に）で入口ごとに案を作り、`autodeck_daily.jsonl` に比較（compare_objectives: 選ばれた案・可視/公平キル・同じデッキか）を1日1行残す。

## 採否(adopt_by_kill)、24局・幅100・相手段階1・自分の4T
| デッキ | 入口 | 山札可視 M経由 | 山札可視 直接(win) | 公平 M経由 | 採否 cheat / fair |
|---|---|---|---|---|---|
| jashin_abyss_user1 | jashin_part_a_w1 | 0/24 | 2/24 | 0/24 | 不採用 / 不採用 |
| jashin_abyss_user2 | jashin_part_a_w1 | 0/24 | 2/24 | 0/24 | 不採用 / 不採用 |
| saga_user_v1 | saga_user_v1_m | 4/24 | 0/24 | 0/24 (到達1) | 採用 / 不採用 |

## 自動デッキ(入口 auto/jashin_part_a_w1、100局、山登り基準別)
| 山登りの基準 | 選ばれた案 | 山札可視 | 公平 |
|---|---|---|---|
| cheat | draw→swap1 | 28/100 | 0/100 |
| fair | base(元 user1 のまま) | 12/100 | 1/100 |
| mix | draw→swap1 | 28/100 | 0/100 |

所見: 基準で結果が分かれるのは saga(可視のみ採用)と、デッキ生成の案の違い(cheat は28%案、fair は元デッキ)。最終の公平の通しキル率は、どちらの基準で選んでも 0〜1% で差が出ない（公平は FAIR 探索側が律速）。
FAIR 探索の改善が入ったら、同じ設定(`adopt_fair`、`autodeck_objectives`)で日次が自動で比較し続ける。
