# 共通データ契約

M0の収集アダプター #3–#6 と後続 #7–#10 が共有する最小契約。詳細な収集スキーマは各Issueで確定する。設計の状態は [ADR](decisions.md) を参照。

## 期間と時刻

- 評価区間は半開区間 [start, end)。週次は Asia/Tokyo の月曜00:00から翌月曜00:00。ISO週番号はJSTで判定。
- 保存時刻は UTC の YYYY-MM-DDTHH:MM:SS[.ffffff]Z（小数1–6桁）。秒必須。発生時刻、取得時刻、評価時刻は別。
- イベントの所属週は指標に対応するイベント時刻で決定。累積スナップショットは取得時点の値であり期間差分ではない。区間横断イベントを落とさない。
- 実評価期間・ベースライン期間・対象範囲は人間の指定で確定する。

## 取得マニフェスト

後続アダプターは schema_version=2 を使用する。v1の既存合成fixtureは読み取り可能だが、新規収集にはv2を用いる。v1/v2とも定義済みキー以外は拒否。型・時刻・値域を contract.py で検査する。検証エラーに入力値を含めない。

| キー | 型・意味 |
| --- | --- |
| schema_version | 整数 2 |
| source | fastmetal / opencode / github / actions / chatgpt |
| source_id | 安定したローカル仮名（キー・実アカウント・実パスを含めない） |
| period_start / period_end | 要求した対象区間のUTC境界 |
| collected_at | 取得時刻（UTC） |
| status | complete / partial / failed |
| record_count | 非負整数。成果ファイル内のレコード数の合計 |
| missing_reasons | 登録された理由コードの配列。completeは空、その他は非空 |
| units | フィールド名と単位コードの対応 |
| acquisition_id | 取得バッチの一意なローカル識別子 |
| source_scope | 対象範囲を示す一意な仮名コードの非空配列 |
| source_version | 安全な版識別子、または null（未確認） |
| artifacts | ファイルごとの file_name / sha256 / size_bytes / record_count |

v1は表の先頭10キー（schema_version=1）。v2追加4キーは必須。識別子はASCII英数字・ハイフン・アンダースコア、1–64文字。source_versionは必要に応じドットも可。入力に現れた識別子をそのまま転記しない。文字種制限は秘密の検出器ではない。

artifactsのfile_nameは固定の論理ファイル名（英数字・ハイフン・アンダースコア・区切りドット、128文字以下）で、絶対/相対ディレクトリやmanifest.jsonは不可。同名不可。sha256は実ファイルのバイト列に対する小文字64桁hex。size_bytesとrecord_countは非負整数。検証関数はメタデータの形式のみ確認し、実ファイル照合はアダプター/正規化側で行う。空結果でもcompleteならゼロレコードのファイルを保持する。failedは0件・artifacts空、partialは観測できた分を保持する。record_countはファイル形式に応じ各収集器が文書化するレコードの個数であり、独立タスク数ではない。

理由コード・単位コードは contract.py の REASON_CODES / UNIT_CODES を参照。未知のコードが必要な場合は契約とテストを更新する。例外本文、URL、実パス、秘密を理由コードに入れない。

completeは指定した対象・区間の収集完了を意味し、全活動の完全性ではない。要求範囲と取得できた範囲を混同しない。取得の穴、APIページ失敗、未観測の期間はpartial/理由コードに反映し、詳細な範囲証拠は収集器ごとの非公開記録に保持する。金額は通貨と単位を明示し、Decimal互換文字列または整数で扱う。金銭と時間は加算しない。

## データルート

[data_paths.py](../../src/nepometeo/data_paths.py) を共通利用する。優先順位は明示override、環境変数 NEPOMETEO_DATA_ROOT、呼出側ローカル設定、既定 data/。相対パスはリポジトリルートを基準にする。呼出側はcheckoutのルートを明示する。外部rootは非Git領域を選び、リポジトリ内では data/ のみ許可する。個別パスの設定値はGitに入れない。DataPaths.initialize() は必要な領域を実行時生成し、子領域のシンボリックリンクを拒否する。アクセス権や競合、既存ファイル、外部ストレージ保全は運用で別途対処。

- private/raw/<source>/<source_id>/<acquisition_id>/ : 取得ファイルとmanifest.json（同バッチを上書きしない）
- private/normalized/ : 正規化・仮名化済み非公開データ
- private/ledger/ : 活動台帳
- private/assessments/ : 版付き査定
- private/metrics/ : 指標計算結果
- publication/datasets/ と publication/reports/ : 公開候補・承認済みの出力。いずれもGit外。

## 再実行と安全

- source / source_id / source native ID / 観測時刻等で安定キーを定義する。取得バッチIDだけで重複判定しない。更新は履歴を残す。
- 取得側は明示allowlistのフィールドだけで出力を構築する。認証情報をrawへ書かない。実データ・対応表・マニフェストは非公開。
- 突合に必要な時刻精度を保持し、公開候補で必要な集約/丸めを行う。仮名化は公開安全の保証ではない。
- data/ 全体と旧 raw/・reports/ は追跡禁止。外部データルートもGit管理外。公開審査はGit追跡の許可ではない。GitHubのIssue/PR、CIログ・artifact・cacheにも実データを置かない。
- 現在のテストは合成データの契約・ガード・パス検証。収集器・全パイプラインE2E・実データ互換性は後続Issueで検証する。

参照: [初期契約・PR #11](https://github.com/jo7ueb/nepometeo/pull/11)、[全data Git外の承認](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247502194)、[受入レビュー](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247850326)。
