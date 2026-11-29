# GitHub / Actions 収集器（#5）

M0の取得アダプター。実データの取得は #13 で人間が期間・リポジトリ・保存先を承認した後のみ行う。以下は合成例であり、そのまま実データ収集を行わない。

```sh
python -m nepometeo.export.github --repo example/synthetic --source-id repo-a \
  --start 2026-11-01T00:00:00Z --end 2026-11-08T00:00:00Z
```

既定はドライラン。承認済みの対象ごとに別の安定した仮名を指定し、実行時だけ `--execute` を追加する。区間はUTCの半開区間。JSTの週境界はUTCに換算して指定する。評価・ベースラインの各期間について別の取得バッチを作る。データルートは共通契約（`--data-root`、環境変数、既定data/）に従う。gh CLIの既存認証を使い、認証情報を取得・保存しない。ネットワークアクセスを伴うCIは設定しない。

## 出力契約

1リポジトリ・1取得バッチにつき二つのv2 manifestを保存する。初期Issue記載の旧raw/配置ではなく、承認済み共通契約を優先。

| 相対パス（private/raw/以下） | 内容 |
| --- | --- |
| github/<source_id>/<acquisition_id>/pulls.jsonl | PR、差分統計、head/base、レビュー、ファイル統計、head check runs/statuses |
| github/<source_id>/<acquisition_id>/issues.jsonl | PRを除くIssue、作成/終了時刻 |
| github/<source_id>/<acquisition_id>/commits.jsonl | default branchから到達可能なcommit、committer/author時刻、親SHA、差分統計 |
| actions/<source_id>/<acquisition_id>/runs.jsonl | run/attempt、actor/triggering actor、event、結論、時刻 |
| actions/<source_id>/<acquisition_id>/jobs.jsonl | run/attempt/job、ランナー情報、開始/完了時刻、結論 |

各manifestには成果ファイルのSHA-256、サイズ、行数を保持。既存バッチは上書きしない。完全な空結果もゼロ行のファイルで表現する。全取得失敗はfailed、取得の穴があればpartial。異常終了・書き込み中断でmanifestが存在しないバッチは有効な取得物ではない。終了コード0はcomplete、1はpartial/failed、2は設定/保存失敗。生のエラーやAPI応答はログに出さない。

## 取得範囲と後続処理

- PR/Issueは区間と重なるライフサイクルを候補として取得。PR作成・マージ、Issue作成・終了は後続側で個別に半開区間へ割り当てる。取得時点の最新状態であり、過去の状態を完全に復元するものではない。
- commitはcommitter時刻で選択する。未マージ・削除済みブランチの全活動は対象外。author時刻も保持する。PR統計とcommit統計を合算して成果量としない。
- PR/Issue一覧は全ページを取得する。PRファイルAPI上限等はpartialとする。レビュー・check/statusは取得時点で取得できる証拠であり、必須check設定・旧headの完全な履歴・revert/修正関係の判定は未実装。
- Actionsはcreatedフィルタで候補を制限せず、更新時刻が区間に達する旧runも取得する。attemptごとのジョブAPIを取得し、再実行の機械時間を落とさない。候補runの区間外attempt/jobも保持するため、後続の計算でジョブ実行区間との重複を明示的に扱う。並列ジョブの機械時間は合計、壁時計時間とは分離する。未完了や時刻欠損はゼロ扱いしない。
- Actionsは取得時点から90日を超える過去区間について、保全期間を検証していないため保守的にpartial_coverageを付ける。90日以内でも削除・保持設定・権限による見えない欠落を排除できない。API結果のcompleteは要求した取得操作の完了を意味する。
- 複合キーはrepo_id + PR/Issue number、repo_id + commit SHA、repo_id + run ID + attempt、repo_id + run ID + attempt + job ID。異なる取得バッチ間の重複除去と更新履歴は後続処理。
- APIのページングは100件単位。ページ途中で失敗した場合は取得済み行を保持し、理由コードを記録する。大規模履歴では取得時間とレート制限に注意。実API互換性・性能・保全範囲は #13 で検証する。
- CI単価の決定は未承認。ここではジョブ時刻・ランナー情報のみ保存し、実費・市場等価費用を計算しない。actor/eventのみで帰属を確定しない。

## テスト

```sh
python -m unittest discover -s tests -p test_github_export.py -v
```

合成APIのみ。実データ由来のfixtureは作成しない。共通の `make check` に含まれる。
