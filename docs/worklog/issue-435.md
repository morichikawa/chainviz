### 2026-12-06 Issue #435 AGENTS.md / .agents/ の共通構成への移行 設計メモ(着手前)

- 担当: 実装担当
- ブランチ: issue-435-agents-md-migration
- 内容(方針):
  - `CLAUDE.md` を `AGENTS.md`(全ツール共通の正本)へ改名し、統括専用の手順は
    `.agents/WORKFLOW.md` へ移す。移すコミットでは文を変えない
  - 役割の正本を `.agents/roles/` に置き、`chainviz-` 接頭辞を外す。
    `.claude/agents/`・`.codex/agents/` は `scripts/sync-agent-defs.py` の生成物にする
  - ペルソナ設定は削除する。役割の機能・権限・品質ゲート・事故の教訓は残す
- ユーザーの決定:
  - モデルはテンプレートの tier 方針に揃える(designer / ux / detective /
    reviewer は deep=opus。fable は昇格時のみ)
  - QA を省略できる例外は「`docs/`・`.agents/roles/`・生成された役割定義だけの
    変更」。`AGENTS.md`・WORKFLOW・skills・`models.toml` は含めない
  - コードコメントの `CLAUDE.md` は触らず、`AGENTS.md` の読み替えの1行で対応する
  - 新しい決定は `docs/adr/`、既存の決定の原典は `docs/CONCEPT.md` のまま
- 移行前の大きさ(`measure-context.py --root . size CLAUDE.md .claude`):
  `CLAUDE.md` 11517 文字、合計 39843 文字

### 2026-12-06 Issue #435 実装記録

- 担当: 実装担当
- ブランチ: issue-435-agents-md-migration
- 内容: 設計メモの方針どおりに移行した。コミットは1変更ずつに分けた
- 移行後の大きさ: `AGENTS.md` 23083 バイト(上限 32768)、`.agents/WORKFLOW.md`
  7770 バイト。基準点 `initial` は指示ファイル合計 62959 文字(同梱した
  pstack の原則を含むため、移行前の値とは対象が違う)

#### 旧 CLAUDE.md の項目と移し先(reviewer の突き合わせ用)

| 旧の節・項目 | 移し先 |
| --- | --- |
| 冒頭 | `AGENTS.md` 冒頭(正本の宣言、ADR、旧参照の読み替えを追加) |
| 設計原則・フォルダ構成の方針・命名・用語 | `AGENTS.md` の同名の節(原則に pstack の1行を追加) |
| 開発ルールの各項目 | `AGENTS.md`「開発ルール」(節約候補の1項目を追加) |
| うち Issue 化の粒度・milestone・ラベル | `WORKFLOW.md`「Issue と PR の作り方」(文はそのまま) |
| うちマージ時の知見記録の手順 | `WORKFLOW.md`「横断ナレッジの記録」(文はそのまま。`AGENTS.md` に要約を残した) |
| 品質ゲートの各項目 | `AGENTS.md`(全項目。QA 省略の例外はパスを置き換え、対象外を明記) |
| うち worktree の事故の詳細と後始末 | `WORKFLOW.md`「worktree の後始末」(`AGENTS.md` に規則と理由を残した) |
| 秘書・統括の2つの声、人名、口調、`[名前]` | 削除 |
| 成果物は平易で正確な日本語(または英語) | `AGENTS.md`「開発体制」 |
| チームの名簿 | `AGENTS.md` の役割表(詳しい内容は `.agents/roles/`) |
| 使い方の目安: designer・ux・並行・shared の型・同じブランチ | `WORKFLOW.md`「割り振りの目安」 |
| 使い方の目安: tester → reviewer → qa の順と差し戻し | `AGENTS.md`「パイプライン」(ブランチ作成は確認不要の1文も置いた) |
| 使い方の目安: 統括だけが push・PR・マージできる権限 | `AGENTS.md`「権限の境界」 |
| 使い方の目安: 自律的に進めてよい範囲 | `AGENTS.md`「自律的に進めてよい範囲」 |

役割定義10本は、移行前との差がペルソナ節・名前・`CLAUDE.md` の参照・
frontmatter・「使うスキル」節だけであることを diff で確かめた。

#### 検証結果

- `sync-agent-defs.py --check`: 終了コード 0。`.codex/agents/*.toml` は
  tomllib で読めた
- `python3 -m unittest discover -s scripts -p 'test_*.py'`: 63件成功
- `pnpm lint`・`pnpm build`・`pnpm test`、`.githooks/pre-push` の手動実行: 成功
- 使い捨てのクローンで、生成物を変えると `--check` が、`AGENTS.md` を
  上限超にすると pre-push が、それぞれ終了コード 1 で止まった
- 通知: 基準点の作成前は出て、作成後は出ない。settings.json の
  SessionStart と PostToolUse のコマンドを手で実行して動作を確認した
- ペルソナの語の grep: 残りは ADR の2行(削除した事実の記述)だけ
- `CLAUDE.md` の grep: 意図した記述のほか、`docs/WORKLOG.md` の索引の過去の行と、
  `profiles/ethereum/contracts/build-catalog.sh`・`scripts/dev-down.sh` の
  コメントに残る(コードコメントは触らない決定。索引は過去の記録)
- 旧役割名の grep: ADR の対応表のほかは `packages/*/src` のコメントだけ
- 未実施: 新しい Claude Code セッションが要る確認(`/memory`、`/agents`、
  スキルの表示、実際の起動での `message.model`)。Codex は未導入のため未確認

#### 注意点

- このクローンの `core.hooksPath` は本体チェックアウトの `.githooks` を
  絶対パスで指す。新しい pre-push の検査は、本体チェックアウトが更新される
  まで push 時には走らない
- `prettier --check` は `.agents/`・`.claude/agents/` の一部に警告を出す。
  `pnpm format` を実行したら `sync-agent-defs.py` で再生成して `--check` する
- コードコメントの `chainviz-reviewer` / `chainviz-i18n` は残っている
  (読み替えの1行は `CLAUDE.md` の参照だけが対象)
