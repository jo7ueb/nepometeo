# データ収集・運用・受入・ロードマップ

## 収集契約（M0）

全アダプターは [共通契約](data-contract.md) とデータルートを共有する。実データ収集・外部有料API呼び出しはゼミ後の人間承認まで実行しない。ゼミ前はモック・合成fixture・ドライラン。各ソースの実物スキーマ/価格/権限は未確認の部分がある。

| Issue | 必要観測・注意 |
| --- | --- |
| #3 FastMetal | 累積spendの両端snapshot、同一キー/通貨/単位、リセット・返金・利用履歴、価格適用日。開始値なしは期間実費を断定しない。認証情報を一切保存せず、必要フィールドのみ取得出力 |
| #4 OpenCode | 対象収集元ごとのread-only SQLite診断と版判定。session/message/part等の必要項目、native ID、時刻、モデル・トークン・コスト・活動/ツール証拠。credential除外、data列の秘密に注意。区間横断・WAL・拠点重複・欠測。busy/idleは人間実働ではない |
| #5 GitHub / Actions | repo複合ID、PR/Issue/commitの指標イベント時刻、差分文字数・種別、review・head/base SHA、必須check/status、run/attempt/job、revert・修正リンク。全ページ取得、再実行、キャンセル、並列job秒数。actor/eventだけで起因を確定しない |
| #6 ChatGPT | 人間がexport依頼・保存。current_node→parentで可視経路を再構築、timestamp sort禁止。欠落・循環・分岐・多相parts・null時刻・未知content_typeを扱う。可視テキストとツール証拠を分離し、code存在だけで実行を断定しない。ターン単位、model/role/時刻/文字・推定トークン/添付・ツールの必要メタデータ。内部思考本文不要。個人情報や会話本文は非公開 |

元の精査コメント: [#3](https://github.com/jo7ueb/nepometeo/issues/3#issuecomment-7246885649)、[#4](https://github.com/jo7ueb/nepometeo/issues/4#issuecomment-7246885981)、[#5](https://github.com/jo7ueb/nepometeo/issues/5#issuecomment-7246886333)、[#6](https://github.com/jo7ueb/nepometeo/issues/6#issuecomment-7246886760)。具体的な取得フィールド・単位・再取得方式は各Issueの実装でレビューする。

## データ安全・運用

- データは全てGit外。GitHub Actionsも実データに接続しない。実データ由来のfixture、ログ、Issue/PR本文、artifact、cache、実レポートは禁止。
- 認証情報は環境・権限管理から取得し、出力は明示allowlist。実ログ・識別子をGitHubへ載せない。取得失敗は理由コード化。
- 正規化では同一性・突合精度を保持（必要ならローカル鍵付き仮名化）。公開候補は集約・丸め・秘密/識別可能性検査と人間の公開判断。外部公開先は未決で、転送・自動公開は行わない。
- .gitignoreとgit indexのパスガードは多層防御の一部。履歴・任意ファイル名の内容監査・外部ストレージ保全の代替ではない。外部rootは非Git領域を選ぶ。保存期間、暗号化、アクセス権、バックアップ/復旧、削除は実データ運用前に人間と決める。
- 取得物、査定結果、評価manifestはデータストレージ側で版管理。公開済みか否かは別途manifestで管理する案。

## 週次評価（#9/#10）

JST週境界で評価。実費、資源等価費用、成果量、TEH、取得可能な品質指標とデータ完全性を表示。推定・参照シナリオ・実測を分け、円と時間を足さない。週次と月次の契約比較は同じ期間へ按分。Nepoforgeの3問（工場が回るか、品質維持か、コスト下降か）は初週/欠測なら未判定を許容。承認済みQ1–Q4方針と重大違反警報を維持し、未測定を合格扱いしない。生成報告はローカル publication/reports/。評価時点・版・元データを保持し、過去の評価を上書きしない。

指標の状態: 未観測、直接観測、規則導出、未校正推定、校正済み推定、意思決定への適用検証。優劣の単一スコアではない。サンプル数/分母/欠測/方法版/不確実性と併記。

## ロードマップ（正式Milestone）

| 段階 | Issue | 完了条件 |
| --- | --- | --- |
| [M0 PoC](https://github.com/jo7ueb/nepometeo/milestone/1) | #2–#7, #12, #13 | 合成E2E、4ソースの取得診断、取得可能な実データで再現可能な処理、欠測記録 |
| [M1 MVP](https://github.com/jo7ueb/nepometeo/milestone/2) | #8, #9, #10 | 最小帰属、実費・成果・TEH・CI・Q1/Q2・MEV参照、ローカル週次報告 |
| [M2 Beta](https://github.com/jo7ueb/nepometeo/milestone/3) | #14, #15, #16, #17, #20 | AI帰属/用途、暫定HELH/HEH、管理会計、遅延品質、AOC |
| [M3 Stable](https://github.com/jo7ueb/nepometeo/milestone/4) | #18 | 校正、比較可能な複数週、運用安定性 |
| [M4 Advanced](https://github.com/jo7ueb/nepometeo/milestone/5) | #19 | 比較基準に基づく増分投資・回収・改善効果検証 |

#1は横断epic、期日なし。[再編成](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7247575015)、[Milestone作業報告](https://github.com/jo7ueb/nepometeo/issues/1#issuecomment-7247679043)。

## 実装順・受入

#2は初期基盤としてclosed。[受入レビュー](https://github.com/jo7ueb/nepometeo/issues/2#issuecomment-7247850326) のギャップを#12で解消し、共通契約の人間承認後 #3–#6 を並列実装。#7で正規化/台帳/公開候補検査、#8最小帰属、#9/#10基本計算/合成報告を接続する。

ゼミ前ゲート: 合成データで1タスク・PR・OpenCode/ChatGPTイベント・CI jobs・費用snapshotのE2E、重複・欠測・跨週・不明帰属・秘密拒否の試験、make check/CI緑、取得コマンドと失敗時手順。#12単独では全パイプラインE2Eは未実装。合成成功を実データ受入としない。

ゼミ後 #13: 人間が期間/対象repo・キー・OpenCode収集元の集合とデータ管理を承認。FastMetal履歴/境界snapshot、各収集元のread-only抽出、GitHub取得、ChatGPT export依頼/保存。export待ちでも他ソースの診断可。全4ソースの結果を成功/部分/失敗で記録し、取得可能な実データでM0受入。M1の初回レポートはローカルで確認。測定の人間負荷・実費を記録してM2以降の優先度を再評価する。

既存unittest/ruff/Makefileを用い、CIで実データ不要の再現性を確認。人間の承認なしにマージせず、変更・検証・未決事項をGitHubコメントへ記録する（実データを含めない）。
