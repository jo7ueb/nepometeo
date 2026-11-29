# ChatGPT export 収集（#6）

## 実行手順

実データ取得はゼミ後、人間が対象期間・範囲と保存先を承認した後に限る。
ChatGPTのデータコントロールからexportを依頼し、メールで受け取ったZIPを
Git管理外の非公開領域に保存する。評価期間終了後の依頼を想定する。
現物の形式と取得範囲は #13 で確認する。

リポジトリルートから次のコマンドを実行する（日時・仮名・ファイルは説明用）。

```sh
python -m nepometeo.export.chatgpt \
  --repository-root . --input /private/example.zip \
  --start 2026-01-04T15:00:00Z --end 2026-01-11T15:00:00Z \
  --source-id account-a --acquisition-id batch-a
```

共通 DataPaths の環境変数/明示 --data-root を利用できる。入力はZIPまたは
conversations.json。ZIPは展開せず、単一の conversations.json を読む。
分割export等は未対応。実物で判明した差異は #13 で扱う。
同じ取得IDへの書き込みは拒否する。失敗・中断バッチは再利用せず新IDを使用する。
終了コード0は出力成功（partialを含む）、1は取得失敗manifest、2は設定/書込失敗。
出力の実データはGitHubへ載せない。

## 出力契約

private/raw/chatgpt/<source_id>/<acquisition_id>/ 以下に保存。

- turns.jsonl: ユーザー可視経路上の user/assistant メッセージごとの観測行。
- tool_events.jsonl: 同経路上のツール宛先・code・execution_output・tool role の
  証拠行。hiddenの証拠も保持するが、可視テキストには加算しない。
- manifest.json: 共通 v2。record_countは両JSONLの行数の和であり、
  ターン数・タスク数ではない。同一message_idの両ファイル出現は重複計上しない。

両JSONLの共通項目は conversation_id, message_id（native IDのSHA-256）、
turn（可視ユーザー発言で増加する1始まりの番号。先行発言なしはnull）、
turn_exchange_id（明示IDのSHA-256。無ければ同一ターンの直近ID、無観測はnull）、
ts（UTC、欠測null）、role、model_slug（許容形式外・欠測はnull）、
content_type（未知はunknown）。IDは非公開の照合キーであり匿名性を保証しない。
用途や成果物帰属は決めない。時刻ではなくcurrent_nodeからparentを遡った順序を使う。
欠落・循環のある会話は可視経路の確定不能として除外する。
期間は [start,end)。時刻欠測行は残すが評価週への帰属は未確定。
同一会話IDの重複は先着のみを保持しpartialとする。

turns.jsonl固有項目:
n_chars, est_tokens, has_code, has_execution, has_attachment,
attachment_count, attachment_known_bytes, attachment_sizes_known, recipient_tool。
多相partsは文字列と明示textのみを数え、無ければtext/resultの文字列にフォールバック。
CJK・仮名・全角文字を1字/トークン、その他を4字/トークンとして合計を切り上げる。
画像等の内容、内部推論、再送履歴・キャッシュ等を計測しない未校正の近似。
未知content_type・tether系は文字数/トークン数nullとする。
内部思考本文、会話タイトル、添付名、メッセージ本文は出力しない。
添付サイズは既知分の合計と既知件数で報告する。

tool_events.jsonl固有項目: hidden, has_code, has_execution, recipient_tool,
recipient_id（ツール宛先文字列のSHA-256、なければnull）。
codeの存在は実行の証明ではなく、execution_outputも成功・成果物生成の証明ではない。
ツール宛先は同一性の証拠であり、具体的な作用・名称は確定しない。

## 欠測と制限

export単体で要求期間の全履歴の網羅性を証明できないため、パース成功でも
manifestはpartial/partial_coverageを記録する。実データ取得範囲の確認は #13。
未知スキーマはunsupported_schema、入力なしはmissing_inputとする。
個別の入力値・例外本文をmanifestやCLIエラーに転記しない。
既知形式についても全メディアや新規content_typeの網羅性は保証しない。
推定トークンは内部推論等を含まないためAPI等価価値の厳密な上下限ではない。
会話の経過時間を人間の実働時間としない。実物互換性は未検証。
合成fixtureのみをテストに用いる。

参照: [#6 設計精査](https://github.com/jo7ueb/nepometeo/issues/6#issuecomment-7246886760)、
[共通データ契約](data-contract.md)、[収集・運用](operations.md)。
