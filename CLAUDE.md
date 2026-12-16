# DMPJ 作業メモ（全スレッド共通）

- 日本語で報告する。リポジトリは非公開。
- 外部AI連携（無料モデル振り分け・ローカルワーカー・OpenCode 等）と GitHub Actions のワークフローは 2026-11-26 に削除済み（koba 指示）。復活させない。`tools/convert_cards.py` の公開名は維持する（検証・前処理の関数と Claude API 変換だけ残している）。
- Rust エンジン（既定で有効、`DMSIM_RUST=0` で無効）: `dmsim/engine` のエンジンのファイルを変えたら、dmcore を作り直して `tests/test_rust_*.py` を通し、`python tools/rust_stamp.py` で記録し直す（この一連は `python tools/rust_sync.py` が自動で行う。`--check` は確認だけ。エンジンを変える PR は、マージ前に必ず `python tools/rust_sync.py --check` が ok であることを確認する（stale なら rust_sync を回して verified_engine.txt も同じ PR に入れる。日次だけに頼らない）。失敗したら FAILED の diff の path を見て rust/dmcore/src/engine.rs に同じ変更を入れる）。記録が古い間は自動で Python だけで動く（Rust の無い環境で直した変更でも結果はずれない）。
- 出力の節約（トークン対策）: pytest は `pyproject.toml` の既定で `-q --tb=short --durations=10`。長い出力が出るコマンド（全体テスト・探索・ベンチ）は `python tools/run_quiet.py -- <コマンド>` で包む。全文は `logs/quiet/*.log` に残り、画面には終了コード・行数・エラー行の前後5行・末尾15行だけ出る。ログの全文を cat しない（必要なら該当箇所だけ grep や sed -n で見る）。失敗したテストは落ちたものだけ再実行する。乱数シード・JSONL ログ（再現用）は従来どおり全文を保存し、削らない。
- よく使う実行手順（コードから読み取りにくいもの）: 1ファイルだけは `pytest tests/test_x.py`、1件は `pytest tests/test_x.py::test_name`。クラウドで全体テストをする前に `git fetch --unshallow`。全体テストは分割して `python tools/run_quiet.py -- pytest tests/<部分>` で回す。既存の失敗は 228 件（2026-11-27 時点）なので、差分で見る。Rust スタンプの確認は `python tools/rust_stamp.py --check`。
- フック（`.claude/settings.json`、警告のみで止めない。実体は `tools/claude_hooks.py`）: エンジンを編集した時に Rust スタンプが古ければ警告、`logs/` の全文 cat を警告。
- 測定対象デッキ（koba 指示 2026-12-15）: 通しの4Tキル率と校正は `configs/target_decks.yaml` の3デッキ（saga_user_v1・jashin_abyss_user1・jashin_abyss_user2）で測る。basebuild_saga_v3 や穴埋めデッキで代用しない。報告にはデッキ名を必ず書く。
- マージ前の必須テスト（2026-12-15 決定、2026-12-16 見直し。CI なし・既存失敗 228 件の差分で見る代わりに、必ず全部通る小さな集合）: `python tools/must_tests.py` 1本で回す（pytest の出力は中で run_quiet に包む）（中身は tools/must_tests.py の冒頭。Python 側9ファイル約110秒＋Rust 一致は各テストの先頭2 seed だけ＋`rust_sync.py --check`）。これが通らない PR はマージしない。報告の件数は最後の1行（Rust 有り/無し・絞り/全数）を付けて書く。Rust 一致の全数（test_rust_*.py、約40分）は、エンジン変更時の `rust_sync` と、rust/ を変える PR（自動で `--full-rust`）で回す。全体テストは日次・分割実行で見る。
