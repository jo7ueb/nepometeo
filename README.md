# nepometeo

エージェント駆動開発への投資を、成果・品質・金銭コスト・人間時間の4軸で週次評価する測定パイプライン。
測定自体もAI協働とし、人間は対象期間の決定、実データの用意、スポットチェック、公開承認を担当する。

| データ源 | 主な観測 |
| --- | --- |
| FastMetal | 課金スナップショット・モデル別単価 |
| OpenCode | セッション・メッセージ・実行活動（2拠点） |
| GitHub | PR・Issue・コミット |
| GitHub Actions | CI試行・ジョブ機械時間 |
| ChatGPT export | 会話ターン・ツール利用の証拠 |

実費・計算資源等価費用・人間時間は区別する。
成果・品質・コストの指標と帰属分類の具体的な定義は #3〜#10 で実装する。
欠測をゼロや実測扱いにしない。

## データの扱い

raw/ → data/anonymized/（非公開・突合用） → data/published/（公開承認済み集計のみ） → reports/。
最初の2層はGit管理外。仮名化だけで公開可能とはみなさない。
公開前に識別子・秘密情報・再識別リスクを確認する。
詳細は [共通データ契約](docs/design/data-contract.md) と [開発規約](AGENTS.md) を参照。

## 開発（Python 3.11以上）

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
make check
```

make fixture は合成fixtureによる基盤テスト。実データ・外部APIを使用しない。
現段階では収集器・匿名化・帰属・指標・レポート生成の本体は未実装。
