# FastMetal収集器（M0）

[#3](https://github.com/jo7ueb/nepometeo/issues/3) の収集仕様。
共通データ契約とADR-003を優先し、旧Issueのトップレベルraw/は使用しない。

## スナップショット

実データ収集は #13 の人間承認後に実行する。事前に公式仕様と
実レスポンスから通貨・金額単位・キー範囲を確認する。
現実装は金額が指定通貨の主要単位（JPYなら円、USDならドル）である場合に限る。
異なる単位、未知の単位、異なる契約を混在させない。実APIとの互換性は未検証。

環境変数 FASTMETAL_API_KEY はシェル側で安全に設定する。
コマンド引数やログ、GitHubへキーを記載しない。
下記の期間・仮名は合成例であり実評価期間の指定ではない。

```sh
python -m nepometeo.export.fastmetal --repository-root . \
  --source-id example-key --currency JPY \
  --period-start 2026-11-22T15:00:00Z \
  --period-end 2026-11-29T15:00:00Z --allow-live
```

--allow-live を指定しなければネットワークには接続しない。
HTTPリダイレクトを拒否し、レスポンス・例外本文は保存しない。
source-id はキーやアカウント名ではないローカル仮名を使用する。
キー変更・契約変更は別の仮名にする。設定や対応表はGit外に置く。

出力: data/private/raw/fastmetal/<source_id>/<acquisition_id>/snapshot.json
とmanifest.json。取得バッチごとにUUIDを付け、再取得時に上書きしない。
snapshot.jsonは1観測（observed_at、currency、amount_unit、spend、
max_budget）。キー自体はマスクではなく完全除外する。
金額はDecimal互換文字列。max_budget不明はnull、spend不明は失敗。
失敗時はmanifestのみ、単一観測は期間全体を証明しないためpartial。
期間両端の取得、キー範囲、通貨・単位、リセット・返金を確認するまで
期間実費を断定しない。差分計算・正規化は後続工程。

## 価格表

公式価格ページを人間が確認し、Git外のJSONに転記する。
以下は架空のモデルと価格であり、実際のFastMetal価格ではない。

```json
{
  "effective_at": "2026-11-22T00:00:00Z",
  "currency": "JPY",
  "tokens_per_unit": 1000000,
  "models": [
    {
      "model": "synthetic/model",
      "input": 1.25,
      "output": 2,
      "cache_read": null,
      "cache_write": null
    }
  ]
}
```

適用開始時刻が不明なら推測で埋めず、確認するまで取り込まない。
未掲載価格はnullとし、0と区別する。価格の出典・確認日・契約条件は
ローカルの非公開記録に残す。上記コマンドの --allow-live を
--pricing-file /path/to/private-pricing.json に置換して取り込む。
価格表のみのバッチも対象期間を証明しないためpartial。
pricing.jsonのrecord_countはモデル数で、価格はDecimal互換文字列。

## ダッシュボード利用内訳

公開APIによる取得方法が未確認のため、承認後に人間がCSVまたは
スクリーンショットを取得する。キーや秘密が含まれないことを
保存前に確認し、非Gitの作業領域に保存する。
正式取り込み・manifest化は形式確定後（#13）に行う。
価格表・ダッシュボードからの推定金額と実課金を区別する。

## テスト

make check は合成データのみ。HTTPモックによる認証失敗・正常応答、
欠測・Decimal精度・再取得・価格表・秘密除外を確認する。
実際の収集成功、期間実費の確定、全パイプラインの受入とは区別する。
