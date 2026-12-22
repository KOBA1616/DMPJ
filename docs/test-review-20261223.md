# テスト見直し案（2026-12-23）

対象: main `2deed6a1`（2026-12-22 時点の最新）。作業ブランチ `muse/test-review`。main には入れていない。

## 結論（数字先行）

- テスト関数: **5,706件**（1,064ファイル）。依頼文の1,877件は現行 main の実数と一致しない（数え方の違いと思われる。本書はテスト関数数で統一）。
- 仕分け: 必ず残す **4,080件** / まとめられる **1,599件** / 消してよい **27件**。
- 案適用後: **約4,095件**（まとめられる1,599件を表駆動の約15関数へ集約し、消してよい27件を削除した場合。parametrize のケース自体は保持するので、検証範囲は落とさない）。
- 全体実行時間: 現在 **約230分**（実測換算。測定方法は下記）→ 案適用後 **約65分**。最大の削減要因は件数ではなく、モジュールごとのルール再読込の解消。
- 消すとまずいか迷ったもの: **72件**（下記「迷い」）。削除の実行は未実施（確認待ち）。

## 内訳

| 区分 | ファイル | テスト関数 |
|---|---:|---:|
| vocab pilot 本体 | 600 | 3,550 |
| vocab pilot 実カード (_cards) | 227 | 723 |
| vocab その他 | 13 | 85 |
| Rust一致 (test_rust*) | 8 | 75 |
| その他（engine/ループ・M到達/AI/tools等） | 216 | 1,273 |
| 合計 | 1,064 | 5,706 |

slow マーカー付きは38件（通常実行では除外）。parametrize 付き関数は67件で、Rust一致は seed 展開で約1,100ケースになる（全数は約40分、tools/must_tests.py 冒頭の既存記載どおり）。

## 実行時間の測定方法と結果

全1,064ファイルを16分割（ファイル名順に間引いて各分割が全体の縮図になるよう配置）し、うち2分割・132ファイル・666ケースを `pytest --durations=0 --junitxml` で実測した（665 passed / 1 skipped、失敗0）。測定分合計は1,710秒で、全体換算は約230分。ただし共有CPUで別作業と並行した実測のため、単独実行ではこれより短くなる。残り14分割は同じ方法で追測できる（分割リストと手順は本書末尾の再現方法）。Rust一致の全数（seed展開約1,100ケース・約40分）はこの換算に含めず、既存記載を引用した。

測定分666件の内訳: pilot挙動系328件で298秒、pilot定型系195件で743秒、その他143件で669秒。定型系743秒のほぼ全て（740秒）が上位7件で、いずれも `data/cards/converted.yaml`（15MB・約12,000枚）をテストごとに `yaml.safe_load` / `cardstore.read` で読み直すものだった（例: `test_pilot916_cards_registered` 148秒）。同じ読み直しは31ファイルにある。`tests/_conv_cache.py` の `find()`（プロセス内キャッシュ）へ寄せれば、この分はほぼ消える。

案適用後の約65分は、(1) 定型系の表駆動化＋converted読み直し解消、(2) `full_rules()` キャッシュ化によるsetup削減（測定分ではsetupが全体の約26%）、(3) 10秒超のシミュレーション系（`test_stage2.py` 173秒、`test_measure_kill.py` 等）を slow マーカーへ移し通常実行から外す、を前提にした換算。

### 遅いテスト（測定分・上位）

| 秒 | テスト |
|---:|---|
| 173.2 | `test_stage2.py::test_pick_wins_finds_deck_out_win_for_own_deck_loss` |
| 148.1 | `test_vocab_pilot916_cards.py::test_pilot916_cards_registered` |
| 145.9 | `test_vocab_pilot908_cards.py::test_pilot908_cards_registered` |
| 144.9 | `test_vocab_pilot900_cards.py::test_pilot900_cards_registered` |
| 143.0 | `test_vocab_pilot892_cards.py::test_pilot892_cards_registered` |
| 65.1 | `test_measure_kill.py::test_measure_kill_through_rows_are_own_turns` |
| 62.2 | `test_registry.py::test_resource_knight` |
| 57.7 | `test_vocab_pilot667_cards.py::test_pilot667_cards_parse` |
| 53.9 | `test_vocab_pilot525_cards.py::test_family_resolved` |
| 46.3 | `test_vocab_pilot540_cards.py::test_uzu_registered_form` |
| 41.7 | `test_abare_chain_second.py::test_abare_chain_triggers_on_first_and_second_attack` |
| 38.1 | `test_closedsets.py::test_graph_has_saga_self_loop` |
| 36.7 | `test_audit_entries.py::test_audit_reports_missing_key_and_killrate_skips_missing` |
| 32.6 | `test_known_loops.py::test_known_loops_measure` |
| 26.0 | `test_policy_order.py::test_search_with_policy_order_still_finds_win` |

### 時間の主因

1. **モジュールごとのルール再読込**: `tests/_conv_cache.py` の `full_rules()` はキャッシュされず、473ファイルがモジュール単位 fixture で全カード（converted込み）を読み直す。標本では setup が1モジュールあたり数秒〜十数秒を占めた。`full_rules()` のプロセス内キャッシュ（深いコピー返却、または読み取り専用前提の明示）と、conftest への session スコープ共通 fixture 化が、件数削減より効く。
2. **定型テストの分散**: proto/登録形の parse・schema・不正形確認が827の pilot ファイルに分散し、ファイルごとの import・fixture 固定費を払っている。
3. **常時 skip**: `jsonschema` は依存（pyproject の dependencies / dev）に無く、`pytest.skip("jsonschema が無いため省略")` を持つ316件は標準環境では常に skip される。検証として機能していない。表駆動1本化の際に dev 依存へ `jsonschema` を足すか、消すかを決める必要がある。

## 仕分けの基準

- **必ず残す（4,080件）**: カード処理の挙動（pilot 本体の挙動系＋実カード `_cards`）、M到達とループの判定、Rust版とPython版の一致（75関数）、エンジン/登録簿/層の向き等の整合。依頼の原則どおり。
- **まとめられる（1,599件）**: 名前が form / parse / schema / registered / invalid / bad_ 系の定型確認。同じ処理をカード・条件違いで並べたものが大半で、本文が完全一致する重複は94グループ・440件（モジュール定数が違うため単純削除はできず、データ表＋parametrize が正しい形）。構造が同一（定数だけ違う）最大グループは112件（`test_pilotNNN_proto_parse_and_schema`）。
- **消してよい（27件）**: `not_registered` 系。登録が完了した今、「他所に未登録」の確認は役目を終えている。登録簿側の整合は `test_registry.py` / `test_data_audit.py` が担保する。
- 未使用機能のテスト: import 先の消えたモジュールや参照先の消えた tools/data パスは検出されなかった（0件）。`test_start_moves.py` は既定オフ機能（start_moves）のテストで、機能自体は残っているため「必ず残す」に入れたが、機能を消すなら一緒に消せる。

## 迷い（消すとまずいか判断が要るもの）: 72件

同一 pilot 番号の本体ファイルと `_cards` ファイルで本文が完全一致する挙動テストの片方（72件）。プロト形（T番号）と実カードで同じ挙動を見る二重確認であり、登録形が提出形と一致する今は実カード側だけで足りる可能性がある。ただし「プロトで語彙を、実カードで登録を」という二段構えを意図的に残すなら両方残す。判断を仰ぎたい。

<details><summary>72件の一覧</summary>

- `test_vocab_pilot599_cards.py::test_dm33_015_opponent_discards_chosen`
- `test_vocab_pilot599_cards.py::test_dm33_015_opponent_keeps_chosen_loses_rest`
- `test_vocab_pilot607_cards.py::test_dm25_018_same_race_attacker_breaks_two`
- `test_vocab_pilot609_cards.py::test_dmex16_080_linked_smaller_blocker_cannot_block`
- `test_vocab_pilot615_cards.py::test_dmrp11_040_decline_no_limit`
- `test_vocab_pilot620_cards.py::test_pilot620_cards_control`
- `test_vocab_pilot622_cards.py::test_pilot622_cards_attack_creature_power_up`
- `test_vocab_pilot622_cards.py::test_pilot622_cards_attack_player_no_power_up`
- `test_vocab_pilot624_cards.py::test_pilot624_cards_cannot_attack_player`
- `test_vocab_pilot624_cards.py::test_pilot624_cards_decline`
- `test_vocab_pilot624_cards.py::test_pilot624_cards_opponent_turn_draw_mana_put`
- `test_vocab_pilot624_cards.py::test_pilot624_cards_own_turn_draw_mana_put`
- `test_vocab_pilot625_cards.py::test_pilot625_cards_first_attack_no_trigger`
- `test_vocab_pilot625_cards.py::test_pilot625_cards_second_attack_casts_free`
- `test_vocab_pilot626_cards.py::test_pilot626_cards_attacking_win_fires`
- `test_vocab_pilot626_cards.py::test_pilot626_cards_defending_win_no_fire`
- `test_vocab_pilot627_cards.py::test_pilot627_cards_dragon_attack_grants`
- `test_vocab_pilot627_cards.py::test_pilot627_cards_nondragon_attack_no_grant`
- `test_vocab_pilot628_cards.py::test_pilot628_cards_battle_lose_self`
- `test_vocab_pilot628_cards.py::test_pilot628_cards_destroy_trigger_other_dragon`
- `test_vocab_pilot629_cards.py::test_pilot629_cards_no_hyper_no_break`
- `test_vocab_pilot631_cards.py::test_pilot631_cards_below_threshold_breaks_one`
- `test_vocab_pilot631_cards.py::test_pilot631_cards_t_band_breaks_three`
- `test_vocab_pilot631_cards.py::test_pilot631_cards_w_band_breaks_two`
- `test_vocab_pilot640_cards.py::test_pilot640_cards_no_smaller_no_destroy`
- `test_vocab_pilot640_cards.py::test_pilot640_cards_no_spell_no_destroy`
- `test_vocab_pilot657_cards.py::test_pilot657_cards_battle_result_replacement_apply`
- `test_vocab_pilot657_cards.py::test_pilot657_cards_battle_result_replacement_decline`
- `test_vocab_pilot658_cards.py::test_pilot658_cards_attack_destroys_when_dragon_under`
- `test_vocab_pilot658_cards.py::test_pilot658_cards_attack_silent_when_no_dragon_under`
- `test_vocab_pilot658_cards.py::test_pilot658_cards_cip_fires_on_tyrano_drake_base`
- `test_vocab_pilot658_cards.py::test_pilot658_cards_cip_silent_on_dragon_zombie_base`
- `test_vocab_pilot659_cards.py::test_pilot659_cards_double_break`
- `test_vocab_pilot659_cards.py::test_pilot659_cards_effect_expires`
- `test_vocab_pilot660_cards.py::test_pilot660_cards_under_one`
- `test_vocab_pilot660_cards.py::test_pilot660_cards_under_zero`
- `test_vocab_pilot661_cards.py::test_pilot661_cards_declining_lets_it_go_to_graveyard`
- `test_vocab_pilot661_cards.py::test_pilot661_cards_opponent_mana_burn_is_replaced`
- `test_vocab_pilot661_cards.py::test_pilot661_cards_own_effect_does_not_trigger_replacement`
- `test_vocab_pilot662_cards.py::test_pilot662_cards_shields_flip_down_and_shuffle`
- `test_vocab_pilot663_cards.py::test_pilot663_cards_attacker_chooses_without_kyuroro`
- `test_vocab_pilot663_cards.py::test_pilot663_cards_victim_chooses_own_shield`
- `test_vocab_pilot664_cards.py::test_pilot664_cards_empty_opponent_side_still_taps_rest`
- `test_vocab_pilot664_cards.py::test_pilot664_cards_keep_one_each_side_taps_rest`
- `test_vocab_pilot665_cards.py::test_pilot665_cards_destroy_then_search_same_cost`
- `test_vocab_pilot665_cards.py::test_pilot665_cards_no_target_means_no_search`
- `test_vocab_pilot666_cards.py::test_pilot666_cards_no_bad_in_hand_means_nothing_played`
- `test_vocab_pilot666_cards.py::test_pilot666_cards_play_bad_beat_jockey_then_destroy`
- `test_vocab_pilot667_cards.py::test_pilot667_cards_blocker_entered_can_attack_player`
- `test_vocab_pilot667_cards.py::test_pilot667_cards_no_blocker_entered_cannot_attack_player`
- `test_vocab_pilot668_cards.py::test_pilot668_cards_attack_then_deck_bottom`
- `test_vocab_pilot668_cards.py::test_pilot668_cards_cost5_gets_no_reduction`
- `test_vocab_pilot668_cards.py::test_pilot668_cards_no_attack_stays`
- `test_vocab_pilot669_cards.py::test_pilot669_cards_no_darkness_no_slayer`
- `test_vocab_pilot669_cards.py::test_pilot669_cards_slayer_destroys_battle_winner`
- `test_vocab_pilot669_cards.py::test_pilot669_cards_summon_cip_unblockable_untap`
- `test_vocab_pilot670_cards.py::test_pilot670_cards_cip_destroys_non_mecha`
- `test_vocab_pilot670_cards.py::test_pilot670_cards_non_mecha_do_not_untap`
- `test_vocab_pilot670_cards.py::test_pilot670_cards_sympathy_reduces_cost`
- `test_vocab_pilot671_cards.py::test_pilot671_cards_bads_no_beat_jockey`
- `test_vocab_pilot671_cards.py::test_pilot671_cards_bads_normal_cost`
- `test_vocab_pilot671_cards.py::test_pilot671_cards_bads_reduce_and_discard`
- `test_vocab_pilot672.py::test_pilot672_cip_puts_mana_by_under_count`
- `test_vocab_pilot672_cards.py::test_pilot672_cards_attack_win_at_ten_cards`
- `test_vocab_pilot672_cards.py::test_pilot672_cards_cost_floor`
- `test_vocab_pilot672_cards.py::test_pilot672_cards_cost_one_card_base`
- `test_vocab_pilot672_cards.py::test_pilot672_cards_cost_three_card_base`
- `test_vocab_pilot672_cards.py::test_pilot672_cards_mach_fighter_entry_turn`
- `test_vocab_pilot717_cards.py::test_pilot717_cards_matching_names_to_hand`
- `test_vocab_pilot717_cards.py::test_pilot717_cards_no_match_all_to_graveyard`
- `test_vocab_pilot718_cards.py::test_pilot718_cards_creature_from_shield`
- `test_vocab_pilot718_cards.py::test_pilot718_cards_spell_from_shield_free_cast`

</details>

## 消してよい27件の一覧

- `test_tools.py::test_out_of_format_and_vocab_gap_cards_are_not_registered`
- `test_vocab_pilot523_cards.py::test_not_registered_anywhere_else`
- `test_vocab_pilot524_cards.py::test_not_registered_anywhere_else`
- `test_vocab_pilot583_cards.py::test_021_not_registered_anywhere_else`
- `test_vocab_pilot584_cards.py::test_049_not_registered_anywhere_else`
- `test_vocab_pilot585_cards.py::test_q003_not_registered_anywhere_else`
- `test_vocab_pilot586_cards.py::test_013_not_registered_anywhere_else`
- `test_vocab_pilot587_cards.py::test_032_not_registered_anywhere_else`
- `test_vocab_pilot588_cards.py::test_b031_not_registered_anywhere_else`
- `test_vocab_pilot589_cards.py::test_031_not_registered_anywhere_else`
- `test_vocab_pilot590_cards.py::test_t04_not_registered_anywhere_else`
- `test_vocab_pilot591_cards.py::test_021_not_registered_anywhere_else`
- `test_vocab_pilot592_cards.py::test_029_not_registered_anywhere_else`
- `test_vocab_pilot593_cards.py::test_007_not_registered_anywhere_else`
- `test_vocab_pilot594_cards.py::test_016_not_registered_anywhere_else`
- `test_vocab_pilot595_cards.py::test_002_not_registered_anywhere_else`
- `test_vocab_pilot596_cards.py::test_dm23bd6_005_not_registered_elsewhere`
- `test_vocab_pilot597_cards.py::test_dmx19_s45_not_registered_elsewhere`
- `test_vocab_pilot598_cards.py::test_dmrp02_026_not_registered_elsewhere`
- `test_vocab_pilot599_cards.py::test_dm33_015_not_registered_elsewhere`
- `test_vocab_pilot600_cards.py::test_dmrp09_011_not_registered_elsewhere`
- `test_vocab_pilot601_cards.py::test_dmex08_252_not_registered_elsewhere`
- `test_vocab_pilot602_cards.py::test_dm26ex2_mc003_not_registered_elsewhere`
- `test_vocab_pilot603_cards.py::test_dmr04_007_not_registered_elsewhere`
- `test_vocab_pilot604_cards.py::test_dm26sd1_u001_not_registered_elsewhere`
- `test_vocab_pilot605_cards.py::test_dmr15_s04_not_registered_elsewhere`
- `test_vocab_pilot606_cards.py::test_dmr05_039_not_registered_elsewhere`

## 必須テスト（tools/must_tests.py）の最小案

現行: Python側9ファイル98件＋Rust一致3ファイル（各テスト先頭2 seed）＋rust_sync --check。

提案:

1. **追加**: `tests/test_check_m_win.py`（8件）と `tests/test_loop_entry.py`（3件）。M到達・ループ判定は原則残す対象だが、現行の必須集合に入っていない。
2. **維持**: layers / registry / engine / engine_api / card_types / cardid / real_cards / rust_schema_sync と Rust一致（先頭2 seed）。
3. **外す候補**: `tests/test_scorecard.py`（5件）。AI成績表の確認で、エンジン・カード変更の回帰検出には直接効かない。日次全体実行側で見る。
4. 合計は Python側 約104件＋Rust一致（先頭2 seed）。時間は現行と同程度（追加11件・削除5件で相殺）。

## 進め方（案）

1. `full_rules()` のキャッシュ化と session 共通 fixture（時間削減の本命。挙動テストは1件も消さない）。
2. 定型1,599件を `tests/test_vocab_forms_table.py` 等へ表駆動で集約（pilot ファイルからは定型テストを外し、挙動テストだけ残す）。jsonschema の扱いをここで決める。
3. 消してよい27件の削除と、迷い72件の判断。
4. must_tests.py へ上記最小案を反映。

本書の時点ではテストの削除・集約は実行していない（案のみ）。

## ファイル別仕分け一覧

列: ファイル / 件数 / 必ず残す / まとめられる / 消してよい。理由は上記「仕分けの基準」の区分どおり（挙動・一致・整合＝残す、定型 form/parse/schema/invalid＝まとめる、not_registered＝消してよい）。

| ファイル | 件数 | 残す | まとめる | 消す |
|---|---:|---:|---:|---:|
| test_abare_chain_second.py | 1 | 1 | 0 | 0 |
| test_ability_features.py | 11 | 8 | 3 | 0 |
| test_abreach.py | 6 | 6 | 0 | 0 |
| test_abyssbell_jashin4.py | 4 | 4 | 0 | 0 |
| test_access_drawout.py | 8 | 8 | 0 | 0 |
| test_activate_destroy_cost.py | 1 | 1 | 0 | 0 |
| test_addon_hunt.py | 3 | 3 | 0 | 0 |
| test_advantage.py | 9 | 9 | 0 | 0 |
| test_aggregation.py | 15 | 14 | 1 | 0 |
| test_ai.py | 6 | 6 | 0 | 0 |
| test_ai_torch.py | 3 | 3 | 0 | 0 |
| test_approval.py | 8 | 6 | 2 | 0 |
| test_approval_stats.py | 3 | 3 | 0 | 0 |
| test_assemble.py | 4 | 4 | 0 | 0 |
| test_attack_meter.py | 2 | 2 | 0 | 0 |
| test_attack_type.py | 3 | 3 | 0 | 0 |
| test_attributes.py | 6 | 6 | 0 | 0 |
| test_audit_entries.py | 3 | 3 | 0 | 0 |
| test_auto_deck_through.py | 1 | 1 | 0 | 0 |
| test_auto_discover.py | 6 | 6 | 0 | 0 |
| test_autodeck.py | 2 | 2 | 0 | 0 |
| test_autohunt.py | 18 | 17 | 1 | 0 |
| test_autohunt_errors_20261209.py | 4 | 4 | 0 | 0 |
| test_backplan.py | 7 | 7 | 0 | 0 |
| test_backward.py | 4 | 4 | 0 | 0 |
| test_base_store.py | 5 | 4 | 1 | 0 |
| test_basebuild.py | 5 | 5 | 0 | 0 |
| test_batch.py | 2 | 2 | 0 | 0 |
| test_batch2.py | 6 | 6 | 0 | 0 |
| test_battle_lose.py | 5 | 5 | 0 | 0 |
| test_beam_compact.py | 6 | 6 | 0 | 0 |
| test_bench_2p.py | 1 | 1 | 0 | 0 |
| test_bestfirst.py | 1 | 1 | 0 | 0 |
| test_blend.py | 6 | 6 | 0 | 0 |
| test_bundle_canon.py | 28 | 28 | 0 | 0 |
| test_candidate_spec.py | 2 | 2 | 0 | 0 |
| test_candidates.py | 3 | 3 | 0 | 0 |
| test_canonical.py | 3 | 3 | 0 | 0 |
| test_card_embed.py | 5 | 4 | 1 | 0 |
| test_card_flip.py | 2 | 2 | 0 | 0 |
| test_card_type_fixes.py | 10 | 10 | 0 | 0 |
| test_card_types.py | 4 | 4 | 0 | 0 |
| test_cardid.py | 9 | 7 | 2 | 0 |
| test_certgap.py | 7 | 7 | 0 | 0 |
| test_certify.py | 5 | 5 | 0 | 0 |
| test_chars_scope.py | 3 | 3 | 0 | 0 |
| test_check_m_win.py | 8 | 8 | 0 | 0 |
| test_chosen_loops.py | 2 | 2 | 0 | 0 |
| test_claude_hooks.py | 2 | 1 | 1 | 0 |
| test_closedsets.py | 10 | 10 | 0 | 0 |
| test_colorless_filter_fix.py | 3 | 3 | 0 | 0 |
| test_combo_sequence.py | 3 | 2 | 1 | 0 |
| test_compose.py | 25 | 25 | 0 | 0 |
| test_contrib_opp2.py | 6 | 6 | 0 | 0 |
| test_copy_q.py | 10 | 8 | 2 | 0 |
| test_cost.py | 8 | 7 | 1 | 0 |
| test_cyclesetup.py | 1 | 1 | 0 | 0 |
| test_data_audit.py | 8 | 8 | 0 | 0 |
| test_deckplan.py | 11 | 11 | 0 | 0 |
| test_deckplan_pool.py | 2 | 2 | 0 | 0 |
| test_dedupe_cards.py | 1 | 1 | 0 | 0 |
| test_defense.py | 2 | 2 | 0 | 0 |
| test_defer_empty.py | 1 | 1 | 0 | 0 |
| test_demo.py | 2 | 2 | 0 | 0 |
| test_discover_pipeline.py | 3 | 3 | 0 | 0 |
| test_discovered_combos.py | 2 | 2 | 0 | 0 |
| test_discovery.py | 9 | 9 | 0 | 0 |
| test_distill_bc.py | 2 | 2 | 0 | 0 |
| test_distinct_soul_count.py | 1 | 1 | 0 | 0 |
| test_dmc_knight.py | 1 | 1 | 0 | 0 |
| test_dogiradante.py | 9 | 9 | 0 | 0 |
| test_draw_discard_loop.py | 8 | 8 | 0 | 0 |
| test_drop_win_on_field.py | 1 | 1 | 0 | 0 |
| test_effect_patterns.py | 13 | 13 | 0 | 0 |
| test_effectcheck_zone_words.py | 1 | 1 | 0 | 0 |
| test_engine.py | 12 | 12 | 0 | 0 |
| test_engine_api.py | 6 | 6 | 0 | 0 |
| test_engine_view.py | 3 | 3 | 0 | 0 |
| test_entryroute_chain.py | 5 | 5 | 0 | 0 |
| test_eval_harness.py | 10 | 9 | 1 | 0 |
| test_eval_reach.py | 2 | 2 | 0 | 0 |
| test_evolution_type.py | 1 | 1 | 0 | 0 |
| test_executor.py | 8 | 8 | 0 | 0 |
| test_fair_infoset.py | 6 | 6 | 0 | 0 |
| test_fair_loops.py | 4 | 4 | 0 | 0 |
| test_fair_search.py | 5 | 5 | 0 | 0 |
| test_fast_loop_screen.py | 4 | 4 | 0 | 0 |
| test_file_schemas.py | 3 | 0 | 3 | 0 |
| test_fingerprint.py | 5 | 5 | 0 | 0 |
| test_first_chosen_protection.py | 1 | 1 | 0 | 0 |
| test_flip_face.py | 2 | 2 | 0 | 0 |
| test_full_chain.py | 2 | 2 | 0 | 0 |
| test_g_link_360.py | 14 | 13 | 1 | 0 |
| test_gameroute.py | 2 | 2 | 0 | 0 |
| test_gear_filter.py | 1 | 1 | 0 | 0 |
| test_holy_field.py | 9 | 7 | 2 | 0 |
| test_hunt2.py | 9 | 9 | 0 | 0 |
| test_hunt3.py | 10 | 10 | 0 | 0 |
| test_hunt_pipeline.py | 4 | 4 | 0 | 0 |
| test_identity.py | 7 | 7 | 0 | 0 |
| test_in_format_mech_fixes.py | 6 | 5 | 1 | 0 |
| test_info_guard.py | 9 | 9 | 0 | 0 |
| test_intake.py | 3 | 3 | 0 | 0 |
| test_integration_dokindam.py | 3 | 2 | 1 | 0 |
| test_integration_dokindam_cards.py | 10 | 4 | 6 | 0 |
| test_integration_power_when_repair.py | 5 | 5 | 0 | 0 |
| test_jigoku_henrei.py | 3 | 3 | 0 | 0 |
| test_jsonl.py | 2 | 2 | 0 | 0 |
| test_keep_hand.py | 5 | 5 | 0 | 0 |
| test_key_terms.py | 1 | 1 | 0 | 0 |
| test_killrate.py | 3 | 3 | 0 | 0 |
| test_known_combos.py | 2 | 1 | 1 | 0 |
| test_known_loops.py | 5 | 5 | 0 | 0 |
| test_lap_settle.py | 4 | 4 | 0 | 0 |
| test_lapmove.py | 10 | 10 | 0 | 0 |
| test_layers.py | 24 | 24 | 0 | 0 |
| test_leaf_parts.py | 11 | 11 | 0 | 0 |
| test_ledger_ids.py | 8 | 8 | 0 | 0 |
| test_loading_window.py | 3 | 2 | 1 | 0 |
| test_lock_terms.py | 2 | 2 | 0 | 0 |
| test_lockcheck.py | 6 | 6 | 0 | 0 |
| test_logwatch.py | 5 | 5 | 0 | 0 |
| test_look_replacement.py | 29 | 27 | 2 | 0 |
| test_loop_entry.py | 3 | 3 | 0 | 0 |
| test_loop_enum.py | 2 | 2 | 0 | 0 |
| test_loop_first.py | 2 | 2 | 0 | 0 |
| test_macro_planner.py | 3 | 3 | 0 | 0 |
| test_mb_src_cache.py | 1 | 1 | 0 | 0 |
| test_measure_control.py | 3 | 3 | 0 | 0 |
| test_measure_kill.py | 21 | 20 | 1 | 0 |
| test_mechanics.py | 16 | 16 | 0 | 0 |
| test_meteor_burn_keyword.py | 1 | 1 | 0 | 0 |
| test_model_abattn.py | 5 | 5 | 0 | 0 |
| test_multiturn.py | 3 | 3 | 0 | 0 |
| test_muse_quality.py | 22 | 20 | 2 | 0 |
| test_named_effects.py | 19 | 19 | 0 | 0 |
| test_opp_pressure.py | 1 | 1 | 0 | 0 |
| test_opp_resistance.py | 3 | 3 | 0 | 0 |
| test_parallel.py | 3 | 3 | 0 | 0 |
| test_phase27p_targets.py | 3 | 3 | 0 | 0 |
| test_pipeline.py | 4 | 4 | 0 | 0 |
| test_plan_spec.py | 7 | 7 | 0 | 0 |
| test_play_eval_api.py | 6 | 6 | 0 | 0 |
| test_play_self_expr_cost.py | 2 | 2 | 0 | 0 |
| test_playback.py | 4 | 4 | 0 | 0 |
| test_policy_order.py | 2 | 2 | 0 | 0 |
| test_policy_order_ab.py | 3 | 3 | 0 | 0 |
| test_privileged.py | 6 | 6 | 0 | 0 |
| test_procedure.py | 7 | 6 | 1 | 0 |
| test_public_events.py | 3 | 3 | 0 | 0 |
| test_reach_bottleneck.py | 4 | 4 | 0 | 0 |
| test_reach_bound.py | 4 | 4 | 0 | 0 |
| test_reach_chain.py | 6 | 6 | 0 | 0 |
| test_reachsearch.py | 7 | 7 | 0 | 0 |
| test_real_cards.py | 16 | 16 | 0 | 0 |
| test_real_cards_akashic.py | 8 | 8 | 0 | 0 |
| test_real_cards_combo.py | 23 | 23 | 0 | 0 |
| test_real_cards_zone.py | 15 | 15 | 0 | 0 |
| test_rebuild.py | 14 | 14 | 0 | 0 |
| test_rebuild_deadline.py | 1 | 1 | 0 | 0 |
| test_rebuild_supply.py | 1 | 1 | 0 | 0 |
| test_registry.py | 19 | 18 | 1 | 0 |
| test_repair_break_selfshield.py | 7 | 7 | 0 | 0 |
| test_repair_count0_upto.py | 5 | 5 | 0 | 0 |
| test_repair_delayed_attack_end.py | 11 | 4 | 7 | 0 |
| test_repair_opcount0.py | 5 | 5 | 0 | 0 |
| test_replace_batch.py | 1 | 1 | 0 | 0 |
| test_replay_equiv.py | 4 | 4 | 0 | 0 |
| test_reproducibility.py | 2 | 2 | 0 | 0 |
| test_rollout_cap.py | 2 | 2 | 0 | 0 |
| test_round826_cards.py | 1 | 0 | 1 | 0 |
| test_route_goal.py | 5 | 5 | 0 | 0 |
| test_route_portfolio.py | 5 | 5 | 0 | 0 |
| test_routebook.py | 10 | 10 | 0 | 0 |
| test_rule_break_replace.py | 2 | 2 | 0 | 0 |
| test_ruler.py | 8 | 8 | 0 | 0 |
| test_ruler_budget.py | 1 | 1 | 0 | 0 |
| test_ruler_control.py | 9 | 9 | 0 | 0 |
| test_rules.py | 40 | 40 | 0 | 0 |
| test_rules_cache.py | 3 | 3 | 0 | 0 |
| test_run_quiet.py | 2 | 2 | 0 | 0 |
| test_rust_connect.py | 9 | 9 | 0 | 0 |
| test_rust_engine.py | 52 | 52 | 0 | 0 |
| test_rust_jashin.py | 1 | 1 | 0 | 0 |
| test_rust_model.py | 2 | 2 | 0 | 0 |
| test_rust_schema_sync.py | 3 | 3 | 0 | 0 |
| test_rust_vecenv.py | 3 | 3 | 0 | 0 |
| test_rust_weights_shape.py | 2 | 2 | 0 | 0 |
| test_rustcore.py | 3 | 3 | 0 | 0 |
| test_saga_discovery.py | 10 | 10 | 0 | 0 |
| test_saga_doom_route.py | 2 | 2 | 0 | 0 |
| test_saga_loop.py | 3 | 3 | 0 | 0 |
| test_scorecard.py | 5 | 5 | 0 | 0 |
| test_search_macro.py | 3 | 3 | 0 | 0 |
| test_select_stale_answer.py | 1 | 1 | 0 | 0 |
| test_shorten.py | 2 | 2 | 0 | 0 |
| test_solitaire.py | 11 | 11 | 0 | 0 |
| test_speed_bound.py | 1 | 1 | 0 | 0 |
| test_sst_as_if_no_shield.py | 1 | 1 | 0 | 0 |
| test_stage.py | 2 | 2 | 0 | 0 |
| test_stage2.py | 2 | 2 | 0 | 0 |
| test_stage_1136a.py | 6 | 5 | 1 | 0 |
| test_stagegen.py | 2 | 2 | 0 | 0 |
| test_start_moves.py | 8 | 8 | 0 | 0 |
| test_static_scope.py | 2 | 2 | 0 | 0 |
| test_structsig.py | 7 | 7 | 0 | 0 |
| test_submit.py | 1 | 1 | 0 | 0 |
| test_suggest_prep.py | 3 | 3 | 0 | 0 |
| test_synergy_hunt.py | 3 | 3 | 0 | 0 |
| test_tools.py | 32 | 26 | 5 | 1 |
| test_trigger_index.py | 3 | 3 | 0 | 0 |
| test_trigger_loops.py | 15 | 13 | 2 | 0 |
| test_triples.py | 2 | 2 | 0 | 0 |
| test_usage.py | 3 | 3 | 0 | 0 |
| test_use_cip.py | 7 | 7 | 0 | 0 |
| test_validity.py | 3 | 3 | 0 | 0 |
| test_value_view.py | 2 | 2 | 0 | 0 |
| test_verify.py | 3 | 3 | 0 | 0 |
| test_vfeatures.py | 2 | 2 | 0 | 0 |
| test_vgate.py | 13 | 13 | 0 | 0 |
| test_vocab_activate.py | 4 | 4 | 0 | 0 |
| test_vocab_bundles.py | 5 | 5 | 0 | 0 |
| test_vocab_cause_records.py | 8 | 7 | 1 | 0 |
| test_vocab_cyclone.py | 4 | 4 | 0 | 0 |
| test_vocab_declare.py | 6 | 5 | 1 | 0 |
| test_vocab_from_under.py | 18 | 17 | 1 | 0 |
| test_vocab_hist_counters.py | 11 | 10 | 1 | 0 |
| test_vocab_pilot103.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot12.py | 1 | 1 | 0 | 0 |
| test_vocab_pilot122.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot126.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot13.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot136.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot141.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot144.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot145.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot146.py | 13 | 12 | 1 | 0 |
| test_vocab_pilot147.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot148.py | 11 | 9 | 2 | 0 |
| test_vocab_pilot149.py | 16 | 15 | 1 | 0 |
| test_vocab_pilot150.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot151.py | 13 | 12 | 1 | 0 |
| test_vocab_pilot153.py | 9 | 8 | 1 | 0 |
| test_vocab_pilot154.py | 10 | 9 | 1 | 0 |
| test_vocab_pilot155.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot156.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot157.py | 13 | 12 | 1 | 0 |
| test_vocab_pilot158.py | 7 | 7 | 0 | 0 |
| test_vocab_pilot160.py | 5 | 3 | 2 | 0 |
| test_vocab_pilot161.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot162.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot164.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot165.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot166.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot167.py | 11 | 10 | 1 | 0 |
| test_vocab_pilot168.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot169.py | 11 | 9 | 2 | 0 |
| test_vocab_pilot170.py | 17 | 15 | 2 | 0 |
| test_vocab_pilot171.py | 18 | 16 | 2 | 0 |
| test_vocab_pilot172.py | 11 | 9 | 2 | 0 |
| test_vocab_pilot173.py | 14 | 12 | 2 | 0 |
| test_vocab_pilot174.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot175.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot176.py | 11 | 9 | 2 | 0 |
| test_vocab_pilot177.py | 9 | 5 | 4 | 0 |
| test_vocab_pilot178.py | 12 | 11 | 1 | 0 |
| test_vocab_pilot179.py | 11 | 10 | 1 | 0 |
| test_vocab_pilot181.py | 10 | 8 | 2 | 0 |
| test_vocab_pilot182.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot183.py | 8 | 8 | 0 | 0 |
| test_vocab_pilot184.py | 6 | 6 | 0 | 0 |
| test_vocab_pilot185.py | 10 | 9 | 1 | 0 |
| test_vocab_pilot186.py | 10 | 8 | 2 | 0 |
| test_vocab_pilot187.py | 11 | 10 | 1 | 0 |
| test_vocab_pilot188.py | 13 | 11 | 2 | 0 |
| test_vocab_pilot189.py | 11 | 9 | 2 | 0 |
| test_vocab_pilot190.py | 9 | 8 | 1 | 0 |
| test_vocab_pilot191.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot192.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot195.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot197.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot199.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot201.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot209.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot212.py | 10 | 9 | 1 | 0 |
| test_vocab_pilot213.py | 9 | 8 | 1 | 0 |
| test_vocab_pilot217.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot218.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot219.py | 9 | 8 | 1 | 0 |
| test_vocab_pilot220.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot223.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot224.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot225.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot226.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot227.py | 6 | 6 | 0 | 0 |
| test_vocab_pilot231.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot232.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot233.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot234.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot235.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot236.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot237.py | 2 | 2 | 0 | 0 |
| test_vocab_pilot238.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot24.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot241.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot243.py | 1 | 1 | 0 | 0 |
| test_vocab_pilot244.py | 1 | 1 | 0 | 0 |
| test_vocab_pilot246.py | 2 | 2 | 0 | 0 |
| test_vocab_pilot246b.py | 2 | 2 | 0 | 0 |
| test_vocab_pilot25.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot250.py | 6 | 6 | 0 | 0 |
| test_vocab_pilot252.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot253.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot254.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot26.py | 6 | 6 | 0 | 0 |
| test_vocab_pilot260.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot261.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot263.py | 12 | 11 | 1 | 0 |
| test_vocab_pilot264.py | 15 | 14 | 1 | 0 |
| test_vocab_pilot265.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot267.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot268.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot269.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot27.py | 5 | 5 | 0 | 0 |
| test_vocab_pilot270.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot271.py | 12 | 11 | 1 | 0 |
| test_vocab_pilot272.py | 9 | 8 | 1 | 0 |
| test_vocab_pilot273.py | 9 | 8 | 1 | 0 |
| test_vocab_pilot275.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot276.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot278.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot28.py | 5 | 5 | 0 | 0 |
| test_vocab_pilot280.py | 12 | 10 | 2 | 0 |
| test_vocab_pilot282.py | 13 | 12 | 1 | 0 |
| test_vocab_pilot283.py | 11 | 10 | 1 | 0 |
| test_vocab_pilot284.py | 16 | 15 | 1 | 0 |
| test_vocab_pilot287.py | 16 | 1 | 15 | 0 |
| test_vocab_pilot29.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot290.py | 18 | 2 | 16 | 0 |
| test_vocab_pilot292.py | 16 | 0 | 16 | 0 |
| test_vocab_pilot293.py | 19 | 17 | 2 | 0 |
| test_vocab_pilot295.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot297.py | 10 | 1 | 9 | 0 |
| test_vocab_pilot300.py | 9 | 0 | 9 | 0 |
| test_vocab_pilot301.py | 13 | 0 | 13 | 0 |
| test_vocab_pilot302.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot304.py | 10 | 7 | 3 | 0 |
| test_vocab_pilot305.py | 10 | 9 | 1 | 0 |
| test_vocab_pilot307.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot31.py | 5 | 5 | 0 | 0 |
| test_vocab_pilot310.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot316.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot317.py | 8 | 0 | 8 | 0 |
| test_vocab_pilot322.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot33.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot330.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot332.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot333.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot334.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot336.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot337.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot338.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot339.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot345.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot348.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot349.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot35.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot353.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot356.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot364.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot367.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot370.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot376.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot38.py | 2 | 2 | 0 | 0 |
| test_vocab_pilot387.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot391.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot392.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot402.py | 10 | 7 | 3 | 0 |
| test_vocab_pilot403.py | 10 | 7 | 3 | 0 |
| test_vocab_pilot405.py | 11 | 8 | 3 | 0 |
| test_vocab_pilot406.py | 17 | 13 | 4 | 0 |
| test_vocab_pilot409.py | 16 | 10 | 6 | 0 |
| test_vocab_pilot41.py | 1 | 1 | 0 | 0 |
| test_vocab_pilot410.py | 11 | 6 | 5 | 0 |
| test_vocab_pilot415.py | 17 | 10 | 7 | 0 |
| test_vocab_pilot416.py | 14 | 8 | 6 | 0 |
| test_vocab_pilot418.py | 15 | 8 | 7 | 0 |
| test_vocab_pilot426.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot428.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot43.py | 5 | 5 | 0 | 0 |
| test_vocab_pilot430.py | 11 | 8 | 3 | 0 |
| test_vocab_pilot434.py | 9 | 6 | 3 | 0 |
| test_vocab_pilot436.py | 12 | 10 | 2 | 0 |
| test_vocab_pilot437.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot44.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot442.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot444.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot452.py | 10 | 8 | 2 | 0 |
| test_vocab_pilot453.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot454.py | 10 | 8 | 2 | 0 |
| test_vocab_pilot455.py | 9 | 7 | 2 | 0 |
| test_vocab_pilot457.py | 11 | 9 | 2 | 0 |
| test_vocab_pilot458.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot459.py | 11 | 9 | 2 | 0 |
| test_vocab_pilot46.py | 6 | 6 | 0 | 0 |
| test_vocab_pilot461.py | 8 | 6 | 2 | 0 |
| test_vocab_pilot462.py | 10 | 8 | 2 | 0 |
| test_vocab_pilot463.py | 10 | 8 | 2 | 0 |
| test_vocab_pilot47.py | 4 | 4 | 0 | 0 |
| test_vocab_pilot470.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot473.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot475.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot477.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot479.py | 9 | 6 | 3 | 0 |
| test_vocab_pilot484.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot49.py | 5 | 5 | 0 | 0 |
| test_vocab_pilot492.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot494.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot497.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot5.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot503.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot504.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot505.py | 8 | 4 | 4 | 0 |
| test_vocab_pilot508.py | 10 | 6 | 4 | 0 |
| test_vocab_pilot509.py | 8 | 4 | 4 | 0 |
| test_vocab_pilot510.py | 9 | 5 | 4 | 0 |
| test_vocab_pilot511.py | 6 | 2 | 4 | 0 |
| test_vocab_pilot512.py | 8 | 4 | 4 | 0 |
| test_vocab_pilot515.py | 9 | 5 | 4 | 0 |
| test_vocab_pilot516.py | 6 | 2 | 4 | 0 |
| test_vocab_pilot518.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot519.py | 8 | 4 | 4 | 0 |
| test_vocab_pilot52.py | 3 | 1 | 2 | 0 |
| test_vocab_pilot520.py | 10 | 6 | 4 | 0 |
| test_vocab_pilot521.py | 13 | 9 | 4 | 0 |
| test_vocab_pilot522.py | 10 | 6 | 4 | 0 |
| test_vocab_pilot523.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot523_cards.py | 7 | 6 | 0 | 1 |
| test_vocab_pilot524.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot524_cards.py | 6 | 4 | 1 | 1 |
| test_vocab_pilot525.py | 11 | 8 | 3 | 0 |
| test_vocab_pilot525_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot526.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot526_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot527.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot527_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot528.py | 10 | 9 | 1 | 0 |
| test_vocab_pilot528_cards.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot529.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot529_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot530.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot530_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot531.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot531_cards.py | 4 | 2 | 2 | 0 |
| test_vocab_pilot532.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot532_cards.py | 3 | 1 | 2 | 0 |
| test_vocab_pilot533.py | 12 | 8 | 4 | 0 |
| test_vocab_pilot533_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot534.py | 10 | 6 | 4 | 0 |
| test_vocab_pilot534_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot535.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot535_cards.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot536.py | 7 | 3 | 4 | 0 |
| test_vocab_pilot536_cards.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot537.py | 7 | 3 | 4 | 0 |
| test_vocab_pilot537_cards.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot538.py | 7 | 3 | 4 | 0 |
| test_vocab_pilot538_cards.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot539.py | 7 | 3 | 4 | 0 |
| test_vocab_pilot539_cards.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot54.py | 5 | 5 | 0 | 0 |
| test_vocab_pilot540.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot540_cards.py | 3 | 1 | 2 | 0 |
| test_vocab_pilot541.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot541_cards.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot542.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot542_cards.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot543.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot543_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot544.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot544_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot545.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot545_cards.py | 5 | 3 | 2 | 0 |
| test_vocab_pilot546.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot546_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot547.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot547_cards.py | 4 | 2 | 2 | 0 |
| test_vocab_pilot548.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot548_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot549.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot549_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot55.py | 1 | 1 | 0 | 0 |
| test_vocab_pilot550.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot550_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot551.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot551_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot552.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot552_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot553.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot553_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot554.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot554_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot555.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot555_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot556.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot556_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot557.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot557_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot558.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot558_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot559.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot559_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot560.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot560_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot561.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot561_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot562.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot562_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot563.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot563_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot564.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot564_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot565.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot565_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot566.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot566_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot567.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot567_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot568.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot568_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot569.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot569_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot570.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot570_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot571.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot571_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot572.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot572_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot573.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot573_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot574.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot574_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot575.py | 5 | 3 | 2 | 0 |
| test_vocab_pilot575_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot576.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot576_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot577.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot577_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot578.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot578_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot579.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot579_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot580.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot580_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot581.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot581_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot582.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot582_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot583.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot583_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot584.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot584_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot585.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot585_cards.py | 3 | 1 | 1 | 1 |
| test_vocab_pilot586.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot586_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot587.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot587_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot588.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot588_cards.py | 5 | 3 | 1 | 1 |
| test_vocab_pilot589.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot589_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot590.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot590_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot591.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot591_cards.py | 5 | 3 | 1 | 1 |
| test_vocab_pilot592.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot592_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot593.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot593_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot594.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot594_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot595.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot595_cards.py | 5 | 3 | 1 | 1 |
| test_vocab_pilot596.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot596_cards.py | 3 | 1 | 1 | 1 |
| test_vocab_pilot597.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot597_cards.py | 3 | 1 | 1 | 1 |
| test_vocab_pilot598.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot598_cards.py | 3 | 1 | 1 | 1 |
| test_vocab_pilot599.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot599_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot6.py | 3 | 3 | 0 | 0 |
| test_vocab_pilot600.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot600_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot601.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot601_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot602.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot602_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot603.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot603_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot604.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot604_cards.py | 4 | 2 | 1 | 1 |
| test_vocab_pilot605.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot605_cards.py | 3 | 1 | 1 | 1 |
| test_vocab_pilot606.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot606_cards.py | 3 | 1 | 1 | 1 |
| test_vocab_pilot607.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot607_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot608.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot608_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot609.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot609_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot610.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot610_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot611.py | 8 | 7 | 1 | 0 |
| test_vocab_pilot611_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot612.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot612_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot613.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot613_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot614.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot614_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot615.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot615_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot616.py | 7 | 6 | 1 | 0 |
| test_vocab_pilot616_cards.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot617.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot617_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot618.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot618_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot619.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot619_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot620.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot620_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot621.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot621_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot622.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot622_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot623.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot623_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot624.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot624_cards.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot625.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot625_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot626.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot626_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot627.py | 4 | 2 | 2 | 0 |
| test_vocab_pilot627_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot628.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot628_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot629.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot629_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot630.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot630_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot631.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot631_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot632.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot632_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot633.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot633_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot634.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot634_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot635.py | 6 | 4 | 2 | 0 |
| test_vocab_pilot635_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot636.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot636_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot637.py | 3 | 1 | 2 | 0 |
| test_vocab_pilot637_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot638.py | 3 | 1 | 2 | 0 |
| test_vocab_pilot638_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot639.py | 3 | 1 | 2 | 0 |
| test_vocab_pilot639_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot640.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot640_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot641.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot641_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot642.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot642_cards.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot643.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot643_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot644.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot644_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot645.py | 9 | 6 | 3 | 0 |
| test_vocab_pilot645_cards.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot646.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot646_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot647.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot647_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot648.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot648_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot649.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot649_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot650.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot650_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot651.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot651_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot652.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot652_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot653.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot653_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot654.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot654_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot655.py | 9 | 5 | 4 | 0 |
| test_vocab_pilot655_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot656.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot656_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot657.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot657_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot658.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot658_cards.py | 5 | 4 | 1 | 0 |
| test_vocab_pilot659.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot659_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot660.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot660_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot661.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot661_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot662.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot662_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot663.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot663_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot664.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot664_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot665.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot665_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot666.py | 5 | 0 | 5 | 0 |
| test_vocab_pilot666_cards.py | 3 | 0 | 3 | 0 |
| test_vocab_pilot667.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot667_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot668.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot668_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot669.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot669_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot670.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot670_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot671.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot671_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot672.py | 9 | 6 | 3 | 0 |
| test_vocab_pilot672_cards.py | 6 | 5 | 1 | 0 |
| test_vocab_pilot673.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot673_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot674.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot674_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot675.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot675_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot676.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot676_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot677.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot677_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot678.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot678_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot679.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot679_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot680.py | 9 | 6 | 3 | 0 |
| test_vocab_pilot680_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot681.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot681_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot682.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot682_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot683.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot683_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot684.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot684_cards.py | 4 | 3 | 1 | 0 |
| test_vocab_pilot685.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot685_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot686.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot686_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot687.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot687_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot688.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot688_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot689.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot689_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot690.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot690_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot691.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot691_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot692.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot692_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot693.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot693_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot694.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot694_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot695.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot695_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot696.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot696_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot697.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot697_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot698.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot698_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot699.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot699_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot7.py | 1 | 1 | 0 | 0 |
| test_vocab_pilot700.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot700_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot701.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot701_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot702.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot702_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot703.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot703_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot704.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot704_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot705.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot705_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot706.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot706_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot707.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot707_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot708.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot708_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot709.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot709_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot710.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot710_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot711.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot711_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot712.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot712_cards.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot713.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot713_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot714.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot714_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot715.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot715_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot716.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot716_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot717.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot717_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot718.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot718_cards.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot719.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot720.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot721.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot722.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot723.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot724.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot725.py | 10 | 6 | 4 | 0 |
| test_vocab_pilot726.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot727.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot728.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot729.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot731.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot732.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot734.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot735.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot736.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot737.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot738.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot739.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot740.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot741.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot742.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot743.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot744.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot745.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot746.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot747.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot748.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot749.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot750.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot751.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot752.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot753.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot754.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot755.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot756.py | 4 | 2 | 2 | 0 |
| test_vocab_pilot757.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot758.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot759.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot760.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot761.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot762.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot763.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot764.py | 13 | 10 | 3 | 0 |
| test_vocab_pilot765.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot766.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot767.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot768.py | 3 | 1 | 2 | 0 |
| test_vocab_pilot769.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot770.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot771.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot772.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot773.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot774.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot775.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot776.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot777.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot778.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot779.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot780.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot781.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot782.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot783.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot784.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot785.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot786.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot787.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot788.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot789.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot790.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot791.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot792.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot793.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot794.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot795.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot796.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot797.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot798.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot800.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot801.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot802.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot803.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot805.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot806.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot807.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot808.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot809.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot810.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot811.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot812.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot813.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot814.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot815.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot816.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot817.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot818.py | 2 | 0 | 2 | 0 |
| test_vocab_pilot819.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot820.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot821.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot822.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot824.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot825.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot826.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot827.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot828.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot829.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot830.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot831.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot832.py | 1 | 0 | 1 | 0 |
| test_vocab_pilot833.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot836.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot837.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot838.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot841.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot842.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot843.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot844.py | 3 | 2 | 1 | 0 |
| test_vocab_pilot845.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot846.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot847.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot848.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot849.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot850.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot851.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot852.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot853.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot854.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot855.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot856.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot857.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot858.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot859.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot860.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot861.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot862.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot863.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot864.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot865.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot866.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot867.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot868.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot869.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot870.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot871.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot872.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot873.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot874.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot875.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot876.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot877.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot878.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot879.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot880.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot881.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot882.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot883.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot884.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot885.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot886.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot887.py | 2 | 1 | 1 | 0 |
| test_vocab_pilot888.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot888_cards.py | 7 | 2 | 5 | 0 |
| test_vocab_pilot889.py | 7 | 4 | 3 | 0 |
| test_vocab_pilot889_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot890.py | 5 | 2 | 3 | 0 |
| test_vocab_pilot890_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot891.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot891_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot892.py | 12 | 8 | 4 | 0 |
| test_vocab_pilot892_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot893.py | 10 | 6 | 4 | 0 |
| test_vocab_pilot893_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot894.py | 8 | 4 | 4 | 0 |
| test_vocab_pilot894_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot895.py | 8 | 4 | 4 | 0 |
| test_vocab_pilot895_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot896.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot896_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot897.py | 12 | 8 | 4 | 0 |
| test_vocab_pilot897_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot898.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot898_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot899.py | 6 | 3 | 3 | 0 |
| test_vocab_pilot899_cards.py | 4 | 1 | 3 | 0 |
| test_vocab_pilot900.py | 9 | 5 | 4 | 0 |
| test_vocab_pilot900_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot901.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot901_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot902.py | 7 | 5 | 2 | 0 |
| test_vocab_pilot902_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot903.py | 9 | 8 | 1 | 0 |
| test_vocab_pilot903_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot904.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot904_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot905.py | 11 | 8 | 3 | 0 |
| test_vocab_pilot905_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot906.py | 9 | 6 | 3 | 0 |
| test_vocab_pilot906_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot907.py | 8 | 5 | 3 | 0 |
| test_vocab_pilot907_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot908.py | 12 | 9 | 3 | 0 |
| test_vocab_pilot908_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot909.py | 13 | 10 | 3 | 0 |
| test_vocab_pilot909_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot910.py | 12 | 9 | 3 | 0 |
| test_vocab_pilot910_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot911.py | 12 | 9 | 3 | 0 |
| test_vocab_pilot911_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot912.py | 10 | 6 | 4 | 0 |
| test_vocab_pilot912_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot913.py | 12 | 6 | 6 | 0 |
| test_vocab_pilot913_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot914.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot914_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot915.py | 11 | 7 | 4 | 0 |
| test_vocab_pilot915_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot916.py | 18 | 14 | 4 | 0 |
| test_vocab_pilot916_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot917.py | 12 | 8 | 4 | 0 |
| test_vocab_pilot917_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_pilot918.py | 13 | 9 | 4 | 0 |
| test_vocab_pilot918_cards.py | 4 | 0 | 4 | 0 |
| test_vocab_power_ge.py | 6 | 5 | 1 | 0 |
| test_vocab_reveal_binding.py | 5 | 4 | 1 | 0 |
| test_vocab_silent_skill.py | 3 | 3 | 0 | 0 |
| test_vocab_strigger_mark.py | 7 | 6 | 1 | 0 |
| test_vocab_turbo_rush.py | 2 | 2 | 0 | 0 |
| test_vocab_unblocked.py | 6 | 1 | 5 | 0 |
| test_winboard.py | 1 | 1 | 0 | 0 |
| test_wondouble.py | 1 | 1 | 0 | 0 |
| test_workspace.py | 4 | 4 | 0 | 0 |
| test_zone_graph.py | 6 | 6 | 0 | 0 |

## 再現方法

```sh
# 全テスト関数の洗い出しは AST 解析（tests/test_*.py の test_* 関数）で 5,706件
# 実行時間は16分割して各分割を実測（本書は2分割・666ケース分）
python -m pytest <分割ファイル群> -q -p no:cacheprovider --junitxml=<out>.xml --durations=0
```

