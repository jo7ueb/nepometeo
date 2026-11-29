# 測定モデル・指標辞書

四評価軸は[設計索引](README.md)、承認状態は[ADR](decisions.md)を参照。Q1–Q4は承認済み方針、その他の詳細モデルは提案。M1では客観的に観測・導出可能な指標に限定し、M2以降に推定を段階導入する。全指標に対象範囲、期間、単位、分母、データ完全性、算出方法/版、不確実性を付ける。ゼロと欠測は別。分母ゼロ・不明は未算出。

## 成果と人間等価労働時間（#5/#9/#14）

| 指標 | 定義 |
| --- | --- |
| マージPR・消化Issue | 対象repo・期間のmerged_at/closed_atによる件数。PR/Issue重複を避ける |
| TEH（Typing-Equivalent Hours） | 逐字入力対象の追加・変更後文字数 / (参照文字/分 × 60)。入力等価時間 |
| HELH（Human-Equivalent Labor Hours） | 同等品質の成果を生成AIなしで作る人間の推定実働時間 |
| HEH | 人間実投入時間。実測とログベース推定は区別 |
| Labor Leverage | HELH / HEH（未校正HEHなら暫定観測ログ倍率） |
| Equivalent FTE | HELH / 基準週労働時間（例40hは仮定） |
| Labor Equivalent Value | HELH × 時間単価（実現利益・現金節約ではない） |

TEHは開発時間や物理下限ではない。コピー・補完・再利用・整形がある。最終差分の入力対象文字数を数え、コード/テスト/文書/設定を分離し、削除・rename・移動・整形のみ・vendor/lockfile・機械生成物・重複を区別する。最終成果量と総生成試行量を混同しない。参照速度は未承認。英文転記研究（Dhakal et al., CHI 2018, https://doi.org/10.1145/3173574.3174220）の52 WPM（約260文字/分）は参考でありコード入力実測ではない。

HELHは原則タスク単位（複数PR可）。当該領域に習熟しrepoの基本知識を持つ中堅開発者・生成AIなし・通常のIDE/検索/既存ライブラリ利用可を基準人間案とする。時給ティアと能力設定は独立。設計/調査、実装/編集、試験/検証、修正を重複なく査定し、低位/代表/高位の根拠を保存。開始時の要件・変更前コードで先に査定し、差分・テスト・受入証拠から成果範囲を確認。AIの実行時間・コスト・目標ROIを査定者に見せない。後知恵・不確実性・モデル/プロンプト/入力digestを記録。未校正レンジを統計的信頼区間と呼ばない。代表5–10タスクの独立査定・人間スポットチェック案を検討し、実働サンプルで校正する。導入前PR/週だけからPR/hを断定しない。

根拠: [TEH/HELH](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247042932)、[査定方式](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247063704)。

## 人間投入とHEH（#14）

活動は Direction（課題選定・決定）、Discussion（設計議論）、Supervision（監督・承認）、Intervention（想定外の軌道修正）、Execution（直接実装・操作）、unknown/mixed。測定は別purposeタグ。承認はHEHに含めるが介入ではない。戦略的な時間を無理に削減しない。

ChatGPTユーザー送信、OpenCode人間入力、GitHub人間レビュー等のイベント候補を使用。AI操作を人間アカウントのみから人間入力と確定しない。MVP後の推定案はイベント直前の1/3/5分窓を人間ID単位・全ツール横断で和集合にし、週境界で切る。窓は未校正シナリオで上下限ではない。重複分類はmixed/unknown。オフライン思考・読了・離席・人間不在は観測不能なら不明。エージェントbusy/idleや会話経過時間をそのままHEHにしない。用途別合計と全体整合、取得率と活動捕捉率の区別、計測オーバーヘッドを維持する。

Intervention Ratio = 介入時間 / HEH、Strategic Ratio = (Direction + Discussion) / HEH、Supervision Ratio = 監督時間 / HEH、Measurement Overhead = 測定時間 / 全HEH。推定HEHを使う場合は明記。[HEH設計](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247085696)。

## 品質 Q1–Q4（承認済み方針、#5/#9/#16）

| 層 | 内容 |
| --- | --- |
| Q1 適合性 | 受入条件の検証証拠、必須CI初回通過、マージ時チェック、人間承認 |
| Q2 プロセス | 実質修正要求・再確認往復、介入、違反、再試行、手戻り |
| Q3 健全性 | 変更前後の静的解析・複雑度・重複・依存関係・テスト等 |
| Q4 長期信頼性 | マージ週コホートの7/30日revert・帰属可能な欠陥・修正・障害 |

CI初回は最初の評価対象head SHAの必須チェック集合・初回試行。必須集合はrepo/時点の版を保持し、未実行/skip/基盤障害/欠測と区別。判定可能数/対象数/通過数を併記。マージ時点のチェック・承認は履歴が確認できる場合だけ判定。通常の承認や議論は失敗扱いしない。Q3は既存CIの取得可能部分から。Q4は固定観測窓が成熟したコホートのみ分母に含め、単なる同一ファイルの再変更は欠陥ではない。既知の重大不足は成果保留・別分類し、費用は残す。revert等による成果毀損は版付きで補正し、修正作業を新機能として二重計上しない。重大違反は独立警報とし平均で相殺しない。閾値は実測後人間決定。M1ではQ1/Q2の取得可能部分、Q4の本格追跡はM2。

[品質設計](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247116736)、[承認](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247154427)。

## 計算資源と経済価値（#3/#5/#9/#15）

AC = Actual Cost（実費）、MEV = Market Equivalent Value（同等参照資源の推定調達費）、PA = MEV − AC、PL = MEV / AC。無料枠はACゼロでもMEV非ゼロ、PLは分母ゼロなら未定義。MEVは創出価値や現金節約額ではない。期間・資源範囲を揃える。

FastMetal実課金を一次情報、OpenCode推定費は補助。ChatGPT契約費は実請求期間の日数で按分し、API代替シナリオは別。モデル・内部推論・履歴再送・キャッシュ・ツール実行等の不明を明記。API等価は真の上下限ではない。Actionsはjob実行秒・attempt・runner仕様を取得し、課金換算分数と別に保持。CI参照案: managed Linux x64 2vCPU/8GB $0.006/min、4vCPU/16GB $0.012/min（[公式価格参照案](https://github.com/jo7ueb/nepometeo/issues/5#issuecomment-7247154834)、同等性能・適用時点未検証）。従来一律$0.008は固定しない。ローカル設備の電力/配賦/クラウド代替は別、未測定なら未算出。

価格台帳案: service/SKU、region、currency、unit、unit_price、tax_basis、observed_at、effective_from/to、source_url、resource_profile、price_version、mapping_confidence。FXの日付と根拠、時価と固定価格の系列を保存。費用配賦の総額は元額と一致し、未帰属を残す。HELH/AC = (MEV/AC) × (HELH/MEV) は同範囲かつ非ゼロの場合のみ。代替調達のストレスシナリオは機能・並列性・契約条件を別評価。M1は観測できるAC、CI資源と明示設定のMEV参照を先行。[CEV設計](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247155200)。

## 帰属・管理会計（#8/#15/#20）

起源 origin、draft、execution、review/approval を別軸とし、明示署名/リンク、複数整合証拠、時刻近接等の弱い証拠を区別。単一ツールへ強制帰属しない。署名は全文の作成者を保証しない。M1は観測証拠、複合ID、unknown/mixed、未帰属を保持。AI査定はM2でモデル/プロンプト版、根拠、訂正履歴、スポットチェック、費用を記録。非公開中間層で突合し公開候補は集計のみ。

用途はCAPEX（基盤投資）、Production、R&D、Maintenance、Loss、Management。内部管理区分であり正式会計ではない。タスクの主目的で排他配賦し、異常・失敗タグは別。R&Dの失敗を自動的にLossとしない。AC/MEV/HEH別台帳、未配賦、保存則を維持。基盤自身のHELHは回収便益に重複加算しない。測定基盤も投資/運用/便益を評価。

[帰属](https://github.com/jo7ueb/nepometeo/issues/8#issuecomment-7246887516)、[管理会計](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247219479)。

## 組織能力 AOC（#17）

| 能力 | 観測候補 |
| --- | --- |
| Parallelism | 独立タスク実行区間総和 / 実行区間の和集合。セッション数と区別 |
| Span of Control | 人間あたり担当タスク、レビュー待ち、監督/介入時間、品質維持時処理量 |
| Autonomy | 権限内で想定外介入なしに受入可能となった割合。必須承認を失敗扱いしない |
| Coordination | 引継ぎ、重複作業、競合、依存待ち、再作業 |
| Resilience | 回復対象の回復率、時間、試行、予算内停止・適切なエスカレーション |
| Continuity | 確認できる人間不在時の有効稼働。不明なら人間イベントなし区間という代理値 |
| Organizational Memory | 知見適用証拠、同種失敗再発率、再発防止策の適用時間 |
| Governance | 権限・予算・承認・停止条件の遵守、重大違反 |

タスク状態 queued/ready/running/blocked/awaiting_review/accepted/failed/cancelled 等は観測可能な場合だけ確定。親子run、policy_version、予算・証拠を将来計装契約として整理。並列度最大化ではなく、品質/費用/監督制約下での持続処理量を評価。安全停止と適切なエスカレーションは成功、無限retryや無承認操作は失敗。単一AOCスコアは初期不採用。[AOC](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247310934)。

## 投資回収・施策検証（#18/#19）

人間のみ対AI協働、基盤なしAI協働対Nepoforge、旧版対新版を区別。B_H = 比較基準人間時間 − 現行人間時間、B_C = 比較基準費用 − 現行費用。同等品質・仕事量・環境条件の仮定が必要。累積回収残高は各単位の累積純便益 − 累積基盤投資。運用・維持・損失を双方に含め、CAPEXを二重差引しない。時間と円は別系列。追加投資判断では既投資を埋没費用とし、追加投資・増分週次純便益・維持費・成功/中止シナリオを比較。追加回収週数 = 追加投資 / 増分週次純便益（正かつ一定の場合）。価値/費用倍率と純ROI=(価値−費用)/費用を区別。固定費がある場合の時給不変を前提にしない。未校正・比較不能はシナリオまたは未判定。実際のキャッシュ回収とは別。[管理会計](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247219479)、[式の修正](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7246887883)。
