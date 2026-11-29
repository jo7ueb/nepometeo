# OpenCode 収集器（#4）

## 適用範囲

M0の暫定アダプター。Issue #4に記載された session_v2 / session_message /
session_part / event のテーブル・列構成を仮の対応プロファイルとする。
実物のOpenCodeのバージョン、スキーマ、時刻・金額・経過時間の単位は未確認。
構造が一致しないDBは拒否し、実データの適合確認は #13 で行う。
人間の承認前には診断も収集も実行しない。CIは合成SQLiteのみ。

## 任意の収集元での実行

対象収集元ごとに、安定した一意の仮名IDと承認された同一の評価区間を指定する。
現時点の2拠点は運用例であり、拠点・端末・DBの個数を固定しない。
同一拠点でも別DBなら別IDを割り当て、再取得時は同じIDを使う。
Python環境の準備は [README](../../README.md) を参照。

```sh
# 承認後：スキーマ診断（値・実パス・未知テーブル名は表示しない）
python -m nepometeo.export.opencode --authorized --diagnose
# 承認後：例示の境界を実際の承認済みUTC境界へ置換
# 時刻単位・時間単位・通貨は診断と実装資料で確認してから指定する
make export-opencode SITE=site-a START=2026-11-22T15:00:00Z END=2026-11-29T15:00:00Z TIMESTAMP_UNIT=milliseconds
# 別の収集元では SITE=site-b, site-003, site-004 などを指定
```

上の単位・期間は合成例であって実DBへの適用を確定したものではない。
必要なら DURATION_UNIT=milliseconds COST_UNIT=USD などの確認済み単位を追加する。
DBの既定値は ~/.local/share/opencode/opencode.db。別の場所の場合は
OPENCODE_DB をローカルで指定。NEPOMETEO_DATA_ROOT で外部非Gitデータルートを
指定できる。収集元IDは site- に続く小文字ASCII英数字（先頭必須）と
英数字・ハイフン・アンダースコア、全長64文字以内。実名・実パスは使用しない。
収集元数の固定上限は設けない。取得バッチは上書きしない。
終了コードは complete=0、partial=1、failed=2。失敗時はローカルmanifestを
確認し、未知スキーマ・取得権限・時刻単位を確認する。実データをPRに貼らない。
データルートや出力先のACL・バックアップは #13 で確認する。

## 出力契約

最新版の [共通データ契約](../design/data-contract.md) を優先し、
旧Issue本文の raw/ 直下ではなく
`data/private/raw/opencode/<site>/<acquisition_id>/` に保存する。
全ファイルはUTF-8 JSONL、日時はUTC ISO形式、source_idは拠点仮名。
実データ・実データ由来ファイルは全てGit外。

| ファイル | フィールド |
| --- | --- |
| sessions.jsonl | id, project_id, directory, agent, model, cost, tokens_input/output/reasoning/cache_read/cache_write, time_busy/idle, summary_additions/deletions/files, time_created/updated, source_id |
| messages.jsonl | id, session_id, type, seq, time_created, source_id、取得できる場合のみ data_type, tool, tool_status |
| parts.jsonl | id, session_id, message_id, type, call_id, time_created, source_id、取得できる場合のみ data_type, tool, tool_status |
| events.jsonl | id, type, created, source_id（対応eventテーブルがある場合） |
| manifest.json | 共通v2取得契約、各ファイルの件数・バイト数・SHA-256 |

ID・日時・親IDは必須構造。欠けると failed / unsupported_schema。
その他の既知列が欠けると null または省略し partial / partial_coverage。
イベント非対応・金額/時間単位未指定も partial。JSON不正は invalid_response。
source_version は未確認なので null。実DB確認まで対応版番号は断定しない。
machine テーブルの値は取得せず、明示した拠点仮名を使用する。
cost はOpenCode推定累積値のDecimal文字列。FastMetalの実課金とは別。
tokens、summary、busy/idle も累積観測値であり週次差分ではない。
busy/idle は人間実働ではない。単位未確認の値は計算に使用しない。

sessionは開始がend未満かつ更新がstart以上、または区間内の子が存在する場合。
message / part / event は各発生時刻の半開区間 [start,end) で抽出。
単位は推測せず明示指定する。SQLite mode=ro、query_only、
単一読取トランザクションを使用しWALを無視しない。
credential は固定テーブル・列allowlistとSQLite authorizerで拒否。
data列は固定カテゴリのみ抽出し、会話本文・ツール引数・出力・ヘッダを保存しない。
既知のツール以外は other とし、カスタム名の内訳は現段階では観測不能。
directory等の直接識別子を含むのでrawは非公開。allowlistは秘密検出器ではない。

## 統合

全対象収集元を同じデータルートの別siteに置く。#7では
(source_id, native id) を基本キーに同拠点の再取得を照合し、
取得時点の異なる累積値は履歴として保持する。拠点間の同一IDは
自動で同一活動と断定せず、衝突/複製候補として扱う。
期待する収集元の集合は運用ごとに明示し、その集合と取得manifestを照合する。
全対象のmanifestが揃っても対象期間・DBの履歴保持・対象外の活動の
完全性までは保証しない。統合処理そのものは #7 の範囲。
