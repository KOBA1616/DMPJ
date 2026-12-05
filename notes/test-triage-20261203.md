# テスト整理 分類表 (2026-12-03)

計測: 6,433件/1,202ファイル。全体は4並列でも30分超。

| 区分 | 対象 | 件数 | 理由 |
|---|---|---|---|
| 削除 | tests/test_vocab_pilot*_cards.py / test_vocab_round*_cards.py | 546ファイル | 実カードデータ(converted)を読み込む作業記録型。データ更新で壊れる(4件失敗)、1件で最大250秒。データ検証は test_data_audit.py / test_file_schemas.py に集約済み |
| 削除 | 語彙パイロットのうちエンジンを動かさず parse_card の構造だけ見るもの | 66ファイル | 実装の細部に張り付き。挙動の回帰は他のテストが担う |
| slow 化 | 60秒以上かかる15ファイル29件(test_verify, test_pipeline, test_trigger_loops, test_zone_graph, test_known_loops ほか) | 29件 | 通常実行では除外(`-m "slow or not slow"` で全部走らせる)。ワーカー異常終了の原因 |
| 残す | test_rules(総合ルール), test_layers, test_known_loops, test_registry/submit, test_rust_*, 語彙パイロットのうちエンジンを動かすもの(約400ファイル) | - | ルール・層の向き・既知ループ・Rust一致の回帰 |
| 未着手 | 窓口整理(#629)・汎用化(#630)が触る test_layers.py 等 | - | 衝突回避で触らない |

## 追記: 役割で見た除外
- 削除: tests/test_tenmon_loopspec.py(天門は開発中止)
- 保持(判断待ち): `*_v1` 入口を使うテスト(test_chosen_loops 等)。旧定義だが #630 の旧入口移行が済むまで触らない
- 外部AI連携・Actions 関連のテストは残っていないことを確認

## 追記2: 天門の削除(koba 許可 2026-12-04)
削除: tests/test_evalstarts.py(天門専用)、tools/tenmon_walk.py・build_tenmon_loopspec.py、data/loops/tenmon_initial.json、data/eval/stages/tenmon*.yaml、data/decks/tenmon*.yaml・mix_tenmon_saga.yaml、known_combos の tenmon 登録、combo_hunt2/3 の天門対照。
混在テスト(autofix・leaf_parts・trigger_index・stagegen・macro_planner・bestfirst)は天門の部分だけ除いた。

## 追記3: koba 指示で適用(2026-12-04)
- 削除: tests/test_autofix*.py 7ファイル、`*_v1` 入口を使うテスト12件(関数単位)
- 語彙パイロット約400ファイルの重複整理は、カバレッジ付き全体実行が xdist で落ちて判定できず見送り(別途)

## 追記4: 語彙テストの重複整理(2026-12-04)
語彙パイロット480ファイルを per-test カバレッジ(行)で測り、他のファイルだけで同じ行が全部覆われるものを小さい順に254ファイル削除(残り約226ファイルで行カバレッジは同じ)。main 取り込みで増えた札データ記録テスト87ファイルも削除。
注意: 行カバレッジが同じでも札ごとのデータ経路の検査は減る。現在 test_vocab_pilot220/24 の attack_chance 系2件が main で失敗(本整理とは別)。
