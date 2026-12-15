# 日次の自己修復ループ

目的: 日次の自動診断・改善（`tools/auto_fix.py`）が一部失敗しても、残りを止めずに回し、原因を Issue に残し、次回までに自動で直す。

1. **握って続ける**: 診断（対象ごと）・deck_fix・auto_tune の各段階の例外を `dmsim/autofix/selfheal.py` が握り、`data/autofix/health.yaml` に記録する（連続失敗回数・最後のエラー・traceback の末尾・最後の成功日）。1つの失敗で他の段階・対象は止まらない。
2. **隔離**: 同じ段階が連続3回失敗したら、日次ではその段階を飛ばす（時間の無駄を避ける）。直したら `health.yaml` の該当段階を消せば再開する。
3. **Issue 化**: 失敗した段階があれば `logs/autofix_issue.md`（Issue 本文）を作る。日次ルーティンがこれを label `autofix-failing` の Issue に1件へ集約して残す（既にあればコメント）。失敗が無ければ、開いている同 label の Issue を閉じる。
4. **次回に直す**: 日次ルーティンは最初に開いている `autofix-failing` / `tests-failing` の Issue を読み、原因を直す PR を出す（エンジン内部・カードデータには触れない）。直ったら `health.yaml` の該当段階を消して再測定する。
5. `data/autofix/health.yaml` は日次の PR でコミットする（次回の実行が連続失敗を引き継ぐため）。
6. **Rust の追従確認**: 発見の日次実行（`tools/auto_hunt.py`）が先頭で `tools/rust_sync.py` を呼ぶ（スタンプが古い時だけ dmcore を作り直し・Rust テスト・記録）。失敗しても止めず Python で続け、結果は `data/discovery/hunt_latest.json` の `rust_sync`（ok / build_failed / tests_failed）に残る。tests_failed が続く時は FAILED の diff を見て rust/dmcore/src/engine.rs に Python と同じ変更を入れる。
7. **入口・経路ファイルの欠落点検**: `tools/audit_entries.py`（日次の末尾で自動実行、結果は hunt_latest.json の `entry_audit.missing_files` と `files_to_commit`）。登録簿に載った入口・経路のファイルがコミットから漏れると測定が FileNotFoundError になるため、日次のコミットは `files_to_commit` も add する。測定側（killrate.auto_entries）は欠落行を飛ばす。
- 入口Mのフィニッシュ除外: 入口の作り方(pipeline の given_board 退避など縮約が効かない経路)では、渡した盤面の勝ち手段(part=win、無タグなら場の札)がそのまま入る。tools/audit_entries.py が「入口の場にフィニッシュ札」を日次で検出し、--drop-finishers で外せるか(段1が落ちないか)を確かめる。ルーラー段1が成立しない種類(jashin 系)は判定不能として飛ばす。
