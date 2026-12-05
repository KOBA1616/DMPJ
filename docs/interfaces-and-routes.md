# 窓口と接続の整理（2026-12-05）

## Q. ルートは登録簿の最小盤面 M だけで決まるか
いいえ。ルート＝「入口 M（data/loops/entry/<入口>.json の minimal）」×「デッキの札・効果データ」から backplan が計画し、
`data/loops/route/auto_<入口>_<デッキ札のhash>.yaml` に書き出したもの。対局の M 到達数（経路帳 routebook）で選び直す。
名前の鍵は入口名＋デッキ札の hash（別スレッドが「札の役割」単位へ引き継げるよう対応中）。

## 責務と公開窓口（import は下向きのみ）
| 部品 | 層 | 窓口 | 受け渡し |
|---|---|---|---|
| 登録簿・入口定義・経路ファイル | S0 | base/registry, data/loops/* | データ（ファイル） |
| 探索・経路の実行 | S3 | search/api (route_goal) | 経路 yaml を読むだけ |
| 測定 measure_assembly / measure_deck / 手順実行 | S4 | eval/api, eval/scorecard | 経路名 or route_factory を引数で受ける |
| 発見・経路の計画(backplan)・工場(routefactory)・killrate・rebuild | S5 | discovery/* | S4 へ route_factory= を注入 |

## 今回直した接続の問題
- S4 の `ROUTE_FACTORY` グローバル＋S5 への動的 import（#716/#717/#718 の回避策）→ 廃止。`route_factory=` 引数で S5 から注入（routefactory.ensure_route）。S4 単体の呼び出しは、書き出し済み経路があれば使い、無ければ経路なし。
- 注入先: killrate.measure_kill / basebuild / entryroute。

## 残る問題（次の段階）
1. 入口の識別: saga / saga_cert / saga_user_v1_cert の分裂、証明書再利用が `<id>_cert` の名前規則頼み（#711, procedure.py:71）→ 登録簿に cert_of / entry_id の明示フィールドを持たせる。
2. 経路の鍵のデッキ hash →（別スレッドで対応中）。
3. 測定条件のばらつき（basis の後付け記録 #715）→ 測定設定を1つの dataclass にして measure_* が受け、結果に必ず記録。
4. run_eval/play_api のデッキ全体評価に経路をつなぐ → run_eval に route_factory/route を通す。

## 進捗
- #721: 工場の引数注入。
- 次PR: 証明書の行の引き方を registry.cert_row/cert_id に一本化。EvalSettings.route/route_entry/route_factory で run_eval に経路を接続（progress 指定時のみ効く）。
- 未了: 測定条件の1設定化、play_api 側の接続、入口 saga/saga_cert/saga_user_v1_cert の名前の統合（登録簿の cert_of フィールド）。
- 3本目: play_api に PlayConfig.route/route_opts と route_value_fn。経路つきの既定設定は search.route_goal.DEFAULT_OPTS/route_opts/value_kwargs が唯一の正本（measure_deck・run_eval・play_api・killrate が共用）。registry.cert_of で `<id>_cert` の名前規則 or 明示の cert_of フィールドのどちらでも元 id を引ける。
- 未了: 入口名 saga/saga_cert/saga_user_v1_cert の実データの統合（登録簿の行へ cert_of を書く移行）。
- 4本目: certgap が cert_of を書く(Candidate.cert_of、None は指紋に含めない。指定デッキ用の <デッキ名>_cert は付けない)。eval.api.MeasureSettings で測定条件を1つにまとめ、measure_assembly/measure_deck が受け、measure_deck の結果に settings として残す。
