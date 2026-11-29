# 中核アーキテクチャ・活動台帳

状態: 論理構造は [ADR-010](decisions.md) の提案。データ配置・Git境界はADR-003の承認事項。初期実装は必要な契約に限定する。

## 論理6層

| 層 | 責務 | 配置 |
| --- | --- | --- |
| L0 Raw Evidence | 原始証拠、取得manifest、秘密は取得時に除外 | private/raw |
| L1 Normalized Observations | 型・時刻・単位・仮名IDの正規化 | private/normalized |
| L2 Activity Ledger | 事実、主体、対象、資源、関係、証拠 | private/ledger |
| L3 Assessment Engine | 帰属、工数、品質、価格等の版付き評価 | private/assessments |
| L4 Metrics & Analytics | 指標定義・期間・評価時点を指定した集計 | private/metrics |
| L5 Publication | 検査済み公開候補・報告。実公開には別承認 | publication/datasets, publication/reports |

全層がGit外。L5の公開可否とGit管理可否は独立。6層は論理責務であり、サービスやDBの分散を要求しない。

## Activity Ledger（論理モデル）

| エンティティ | 最小責務・主要属性候補 |
| --- | --- |
| acquisition | acquisition_id、source/scope、期間、取得時刻、manifest/digest、完全性 |
| entity | entity_id、kind、source namespace、仮名ID。repo、task、PR、session、run、job、actor、artifact |
| event | event_id、source/native key、event_type、occurred_at、observed_at、actor/subject、型付きpayload、evidence、schema_version |
| relation | from/to、relation_type、証拠、assertion_id、confidence/status。明示と推定を分離 |
| resource | source_event、kind、quantity/unit/currency、期間、scope、累積/差分、証拠 |
| assessment | target、type、結果/レンジ、input digest、method/model/prompt version、assessed_at、uncertainty、supersedes |
| evaluation_run | run_id、期間、as_of、データsnapshot、設定/価格/指標/査定版、code SHA、完全性、output digest |

観測事実は派生査定で上書きしない。タスクとPRは別エンティティ、多対多・unknown/mixedを許容。主体、用途、活動分類、品質状態は独立。発生時刻・観測時刻・評価時刻を分離し遅延到着を扱う。0、unknown、not_applicableを区別。詳細な物理スキーマはアダプターと正規化の実装に合わせ追加する。全7テーブルを#12で実装することは要求しない。

## 実装境界

Python CLI + SQLite（再構築可能な非公開派生ストア）、JSONL入出力、版管理された一般設定、JSON/Markdown出力を提案。既存Python 3.11/unittest/ruff/Makefileを維持する。常駐サーバ、分散DB、Web UI、汎用イベント基盤はM0/M1で不要。コマンド境界案: collect / normalize / ledger / assess / metrics / report / validate。公開先は未決のため自動publish/pushは導入しない。

収集側は [共通契約](data-contract.md) に従い、冪等性と出所を確保。再実行は元の取得物を破壊しない。AI査定は非決定的なので結果自体を保存し、再計算では版を固定する。週次の評価実行記録には入力snapshot・コードSHA・指標/価格/査定版・期間・as_ofを保持。同じ保存済み入力/査定/設定で再計算可能とする。後日revertや欠測解消で改訂しても当時の報告を保存する。

根拠: [中核アーキテクチャ案](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247350682)、[データ方針承認](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247502194)。
