# nepometeo

エージェント駆動開発の経営計器。成果・品質・金銭コスト・人間時間を観測し、金銭的投資効果・資源利用効率・人間の生産性・開発能力の向上を評価する。
測定自体もAI協働とし、人間は対象期間の決定、実データの用意、スポットチェック、公開承認を担当する。

| データ源 | 主な観測 |
| --- | --- |
| FastMetal | 課金スナップショット・モデル別単価 |
| OpenCode | セッション・メッセージ・実行活動（任意の収集元） |
| GitHub | PR・Issue・コミット |
| GitHub Actions | CI試行・ジョブ機械時間 |
| ChatGPT export | 会話ターン・ツール利用の証拠 |

実費・計算資源等価費用・人間時間は区別する。
実装は M0 PoC → M1 MVP → M2 Beta → M3 Stable → M4 Advanced の順に進める。
欠測をゼロや実測扱いにしない。

## データの扱い

GitHubはソフトウェア・設計・一般設定・合成テストの正本。全実データと実データ由来の出力はGitHubへ保存しない。

```text
data/                     # 全体がGit管理外
  private/
    raw/
    normalized/
    ledger/
    assessments/
    metrics/
  publication/
    datasets/
    reports/
```

既定のデータルートはリポジトリの data/。環境変数 NEPOMETEO_DATA_ROOT または呼出側の設定で外部の非Git領域を指定できる。公開候補は再識別リスクの検査・外部公開先への承認が必要で、Git追跡の許可にはならない。
詳細は [設計索引](docs/design/README.md)、[共通データ契約](docs/design/data-contract.md)、[開発規約](AGENTS.md) を参照。

## 開発（Python 3.11以上）

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
make check
```

make fixture は合成fixtureによる基盤テスト。実データ・外部APIを使用しない。
現段階では収集器・匿名化・帰属・指標・レポート生成の本体は未実装。
