# Nepometeo 設計仕様索引

Nepometeo はエージェント駆動開発の経営計器である。観測は一度、評価は何度でも。開発活動を観測し、人間の経営判断とNepoforge等の改善へフィードバックする。

## 目的（人間承認済み）

1. 金銭的投資効果：支出に見合う成果があるか。
2. 資源利用効率：AI・CI等の計算資源を効率的に使えているか。
3. 人間の生産性：人間一人あたりの成果が増えているか。
4. 開発能力の向上：従来困難だった規模・速度に到達できたか。

成果・品質・金銭コスト・時間コストは観測の軸であり、評価の四軸とは区別する。品質を犠牲にした量の増加は成功としない。精密な一点推定より不確実性と週次傾向を重視する。Human-directed. Agent-driven. に従い、人間は方針・要求・承認を担う。無承認マージを成功扱いしない。

## 仕様目次

| 章 | 正本 |
| --- | --- |
| 01 目的・四評価軸 | 本文、[ADR](decisions.md) |
| 02 意思決定記録 | [ADR](decisions.md) |
| 03 用語・経営指標辞書 | [測定モデル](measurement.md) |
| 04 中核アーキテクチャ・活動台帳 | [アーキテクチャ](architecture.md) |
| 05 データ収集契約 | [共通契約](data-contract.md)、[収集・運用](operations.md) |
| 06 帰属・査定契約 | [測定モデル](measurement.md) |
| 07 データ保護・保存・公開 | [共通契約](data-contract.md)、[収集・運用](operations.md) |
| 08 週次評価・再現性 | [アーキテクチャ](architecture.md)、[収集・運用](operations.md) |
| 09 運用・テスト・受入 | [収集・運用](operations.md) |
| 10 ロードマップ | [収集・運用](operations.md) |

承認済み・提案・未決・廃止を区別する。設計コメントは議論の履歴であり、相反する旧Issue本文を黙って実装しない。最新の明示承認を優先し、未決事項は人間に確認する。仕様変更はPRでレビューを受ける。初期PRでM2以降の機能を実装しない。

GitHubはシステムの正本であり、データの正本ではない。実データ・実データ由来の出力は公開可否によらずGitHubに保存しない。CIは合成fixtureのみ。

起点: [Epic #1](https://github.com/jo7ueb/nepometeo/issues/1)、[目的と四評価軸の承認](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7247042617)、[再編成](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7247575015)、[#12](https://github.com/jo7ueb/nepometeo/issues/12)。
