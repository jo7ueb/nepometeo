# 共通データ契約 v1（初期基盤）

後続の #3〜#10 が共有する最小限の契約。個々の収集器・指標の定義は各Issueで確定する。

## 期間

- 評価区間は開始を含み終了を含まない半開区間 [start, end)。
- 週次は Asia/Tokyo の月曜00:00から翌月曜00:00まで。ISO週番号はJSTで判定し、保存時刻はUTC ISO 8601（Z）に統一する。
- イベントの所属週は観測対象の時刻で決める。取得時刻とは別。累積値・区間横断イベントは収集器ごとの仕様で扱い、欠落や重複を防ぐ。
- 評価期間とベースライン期間の具体的な日付は人間の指定で確定する。

## 取得マニフェスト

JSON オブジェクトとして各取得バッチに添付する。必須キー:

| キー | 型・意味 |
| --- | --- |
| schema_version | 整数 1 |
| source | fastmetal / opencode / github / actions / chatgpt |
| source_id | ローカルで割り当てた安定した仮名。秘密・実パス・実アカウントを含めない |
| period_start / period_end | UTC ISO 8601、半開区間 |
| collected_at | UTC ISO 8601、取得時刻 |
| status | complete / partial / failed |
| record_count | 非負整数。実際に取得した件数 |
| missing_reasons | 理由コードの配列。completeは空、partial/failedは非空 |
| units | 計量フィールドと単位の対応。例 count、seconds、tokens、JPY、USD |

complete は定義した対象範囲の収集完了を示し、世界全体の網羅性を保証しない。failed の record_count は0。partial の件数は観測済み件数であり未取得分は欠測。
理由コードは安全な識別子を使い、例外本文・URL・秘密は保存しない。
金額は通貨・適用単価・換算日時を保持し、金銭と時間を加算しない。金額にはDecimal互換の文字列を推奨。
実データのマニフェストも非公開扱いとする。

## 再実行・データ層

- 後続収集器は source / source_id / source native ID と観測イベント時刻等から一意キーを定義する。取得ごとのバッチIDだけで重複判定しない。
- 取得時点と対象区間を分離し、再実行は元データを破壊しない。同一キーの重複・更新・失敗を記録する。
- raw はローカル限定。data/anonymized は非公開の突合用中間層。突合後に公開用集計を生成する。
- data/published と reports は公開承認前はGit追跡禁止。本PRの guard は両ディレクトリを .gitkeep 以外禁止する。後続 #7/#10 で明示的な公開allowlistと内容検査に置換する。
- 署名/仮名化/時刻丸めのみで公開可能性を断定しない。人間承認を必要とする。
- 本基盤のfixtureは完全な合成データ。実データの取得、全パイプラインのE2E、収集器固有のスキーマ互換は未検証。
