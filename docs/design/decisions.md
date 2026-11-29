# ADR索引・承認状態

設計議論を実装可能な仕様へ整理する。状態: 承認済み（明示承認または指示）、提案（未承認の詳細を含む）、未決、廃止（新判断と矛盾）。実装されていることと承認済みであることは別。

| ID | 状態 | 判断と根拠 |
| --- | --- | --- |
| ADR-001 | 承認済み | 経営計器の位置付けと四評価軸。[#1](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7247042617) |
| ADR-002 | 承認済み | Q1–Q4、品質ガードレール、7/30日コホート、重大違反を相殺しない、版付き補正。[提案](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247116736)・[承認](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247154427)。個別閾値・取得可能性は未決 |
| ADR-003 | 承認済み | data/private と data/publication、全data Git外、外部root切替、合成CIのみ。[人間指示](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247414576)・[承認](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247502194) |
| ADR-004 | 確定した作業計画 | M0–M4と18Issue割当。[計画](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7247575015)・[Milestone完了](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7247679043)。#1は横断epic |
| ADR-005 | 提案 | TEH/HELH分離、AI工数査定・実測校正。[#9 TEH/HELH](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247042932)・[査定](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247063704)。入力速度・基準人間・サンプル数は未決 |
| ADR-006 | 提案 | HEHの活動分類とログ区間和集合。[#9](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247085696)。窓幅・実働校正は未決 |
| ADR-007 | 提案 | AC/MEV・PA/PL、価格台帳、時価/固定価格、代替調達。[#9](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247155200)・[CI単価案](https://github.com/jo7ueb/nepometeo/issues/5#issuecomment-7247154834)。参照単価・同等性・FXは未決 |
| ADR-008 | 提案 | 管理会計六区分、回収残高と増分投資判断。[#9](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247219479)。配賦・反実仮想基準は未決 |
| ADR-009 | 提案 | AOC八能力、統制と自律の両立。[#9](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7247310934)。計装・分母・閾値は未決 |
| ADR-010 | 提案 | L0–L5、共通活動台帳、観測と推定分離。[#2](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247350682)。公開候補コミットの記述はADR-003で廃止 |
| ADR-011 | 提案 | origin/draft/execution/review/approval別軸と証拠。[#8](https://github.com/jo7ueb/nepometeo/issues/8#issuecomment-7246887516)・[#20](https://github.com/jo7ueb/nepometeo/issues/20) |
| ADR-012 | 既存実装・本PR提案 | JST週境界、UTC半開区間、Python/unittest/ruff/Makefile、manifest v1は[#11](https://github.com/jo7ueb/nepometeo/pull/11)で実装済み。manifest v2、DataPathsの優先順位とガード強化は#12でレビュー対象。[受入レビュー](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247850326) |

## 旧仕様の読み替え

- 廃止: raw/ トップレベルを正規配置とする、公開承認済み集計・週次レポートをGitへコミットする、公開allowlistでGitガードを緩和する。ADR-003を優先。
- 修正方針: 円と時間を加算する実質投入、ROIの時給不変テスト、Plus日割/API等価を真の上下限とする記述は採用しない。根拠は [#9式の修正](https://github.com/jo7ueb/nepometeo/issues/9#issuecomment-7246887883) と [#10](https://github.com/jo7ueb/nepometeo/issues/10#issuecomment-7246888235)。費用と時間は独立。
- 修正方針: busy/idle、会話経過時間を人間実働とする、actor/eventだけで起因主体を確定する、PR/週だけからPR/hを求めることはしない。未観測・未校正の推定を明示する。
- 修正方針: 内部推論トークン不可視のみからAPI等価の総推定の偏り方向を断定しない。
- 旧一律CI $0.008/min は新参照価格の提案と競合するため未確定。明示設定を用いる。

## 未決の主要事項

実評価区間・対象repo/キー/拠点、実データのスキーマ・取得範囲、価格・FX・契約配賦、HELH/HEH校正、品質判定閾値、保存期間・バックアップ・アクセス制御・外部公開先、M2以降の詳細方式。実測と人間判断で更新する。合成E2Eと実データ受入を区別する。

[#1 初回精査](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7246884940)、[#12 引継ぎ](https://github.com/jo7ueb/nepometeo/issues/12#issuecomment-7247850665)。
