# 統合作業ブランチ運用メモ（複数エージェント前提）

- 基点: origin/main cc7917d4（2026-12-12 23:27 JST 時点の main）。
  統合 PR（agent/merge-resync-delta-20261212）が main へマージされたら、
  このブランチは新 main へ rebase すること。
- **除外（統合 PR で対応済みのため対象に選ばないこと）**: ドキンダム4件
  （dmd35-002/003/005/006、dokindam_gacha 語彙）＋ battle_power→power_when
  修復12件。統合 PR は converted.yaml（14.3MB）の push 待ちで未マージ。
  main へマージされるまで、census 上は rejects に残って見えるが重複作業禁止。
- 第772弾（no_extra_turn）は main に上位互換ありのため落とした。dmex14-s01 は登録済み。
- 運用ルール: census-first（main＋未マージ PR と照合）／一度に1ステージ／
  1エージェント1ステージ／submit は直列／force-push 禁止／
  50件で PR（main へ PR 経由、マージはユーザー）／範囲外は GR・超次元・
  サイキック・ドラグハート・out_of_game・aura を実装・選択しない。
- 1ステージ＝語彙パイロット1弾、再変換ラウンド1回、全体テスト1回のいずれか1つ。
  submit と全体テストを同じスロットで混ぜない。全体テスト中はデータ・
  エンジンファイルを編集しない。
- defs の列挙を変更したら `python -m dmsim.cards.schema` で
  data/schema/card.schema.json を再生成し diff を確認する。
- テストは /tmp/dmpj-venv の pytest を使う（system python3 には pytest が無い）。
- 詳細な census は ~/workspace/goals/dmpj-card-reconversion-and-vocabulary-work/hidden_files/integration-20261212.md を参照。
