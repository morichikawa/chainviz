# 統括の実務手順

**統括だけが読む。** サブエージェントはこのファイルを読む必要がない
（自分の担当分は各役割の定義と `AGENTS.md` に書いてある）。品質ゲート・
パイプライン・権限の境界は `AGENTS.md` にある。

## 割り振りの目安

- 新しいIssue・機能に着手するときは、まず `designer` に設計を
  依頼し、設計が固まってから実装担当（collector/frontend/node-env）に
  引き継ぐ（「設計 → 実装 → テスト強化 → レビュー → QA」の流れ）。
  `packages/shared` の型変更が必要な機能は、ここで型定義まで先に固めて
  おくと実装担当が迷わない
- 操作の分かりやすさ・情報の伝わり方が課題の中心（UX上の指摘）の場合は、
  `designer` の代わりに（または併せて）`ux` にUX設計を
  依頼してから `implementer-frontend` に引き継ぐ
- `docs/PLAN.md` のステップ内に独立して進められるサブ項目が複数あるときは、
  該当する担当エージェントに Agent ツールで振り分けて並行に進めさせる
  （例: ステップ3で collector 側のポーリング実装と frontend 側のキャンバス
  実装は互いに依存しないので並行できる）
- `designer` が設計した範囲を超えて、実装の途中で追加の
  `packages/shared` 型変更が必要になった場合は、担当エージェントに
  直接変更させず `reviewer` に調整させる（collector/frontend
  両方のビルドを壊さないことを確認してから変更するため）
- `designer` / `ux` への割り振りも含め、実装担当への
  割り振り時には対応する Issue 番号のブランチ（`issue-<番号>-<スラッグ>`）
  を作業場所として使わせる。設計時の `docs/ARCHITECTURE.md`・
  `docs/CONCEPT.md`・`packages/shared` の変更も同じブランチ上で行い、
  実装とまとめて same PR でマージする（先行して main に「未実装の設計」
  だけが反映される期間を作らない）。ブランチ作成自体は `main` に影響
  しない操作なので都度確認を挟まなくてよい

## モデル配分と消費の計測

役割のモデルは `.agents/models.toml` の格（`model-tier`）で決まる。モデル名の
更新はこのファイルだけを直して再生成する。割り当ての理由は、deep＝誤りが後の
工程に波及する判断、build＝方針が決まっていて往復が多い実装。

**昇格**（定義は変えず、呼び出しのときに指定する。worklog に「昇格: 役割/理由/
結果」を1行残す）:

- build の役割が同じ失敗を2回 → deep のモデルで呼ぶ
- deep の役割が同じ依頼で2回退けられた・同じ前提の仮説が2回外れた →
  `escalation`。Claude の `fable` は単価が高く使用クレジットで課金され得るので、
  **初めて昇格に使う前にユーザーの了承を得る**（了承は worklog に残す。役割の
  モデルとしての利用をユーザーが認めた過去の記録は `docs/worklog/meta.md` の
  2026-07-15）。セキュリティの観点には使わない（安全分類器で別モデルに
  切り替わることがある）

Codex で呼び出し時にモデルを指定できない場合は、そのモデルを指定した別の
セッション（`codex -m <モデル>`）で行う。

**格下げ**は1役割ずつ。前に `measure-context.py save` を打ち、戻す条件を決め、
5回以上起動してから `savings` で比べる。Codex は消費の計測ができないので、
変更は結果の質で判断する。モデルを変えるときは、削る・足す前に役割ごとに測り、
切り替えた後もサブエージェントのログの `message.model` と消費を実測で確かめる。
エージェント定義はセッション開始時に読まれるため、古いセッションには効かない。

## 節約の見直し

指示ファイルの削減・スクリプト化は `slim-instructions`、効果の確認は
`check-savings`。**提案までは自分から、書き換えは了承を得てから**行う。
各担当が気付いた候補は worklog の `## 節約候補`（書式は `docs/WORKLOG.md`）に
集め、`python3 scripts/measure-context.py candidates` が未処理を一覧する。
通知は pre-push でも出る。Codex はログ集計が効かず、使えるのは `size` と
通知だけ。役割名を `chainviz-` 付きから改名したため、`savings` の役割ごとの比較は
改名をまたげない。

## 作業とスキルの対応

依頼文に「使う場面」と「使った記録を1行」を毎回書く。当てはまるスキルが
無ければ無理に使わない。

| 作業 | スキル |
| --- | --- |
| 設計・実装・テスト・レビュー・原因究明・QA の判断基準 | `pstack-principles`（各役割の「使うスキル」） |
| ドキュメントの整合 | `sync-docs` |
| 消費の見直し | `check-savings`・`slim-instructions` |

**呼ばれたかはログで確かめる**（`measure-context.py candidates` の「役割ごとの
スキル利用」）。返答の「使った」は実際と食い違うことがある。

## Issue と PR の作り方

`docs/PLAN.md` の**チェックボックス1行 = Issue 1つ**の粒度で、着手する
ステップに入るタイミングでそのステップの全チェックボックス分をまとめて
Issue化する（ステップ単位でまとめて1 Issue にはしない）。ステップは
GitHub の milestone に対応させる。担当パッケージに応じて
`node-env` / `collector` / `frontend` / `shared` ラベルを付ける。

## 横断ナレッジの記録

- Issueのレビュー・QAを通過してマージする際、**統括が** 対応する
  `docs/worklog/issue-<番号>.md` を確認し、chainviz固有の詳細（型名・
  Issue番号・ファイルパス等）を除いても一般化できる技術的知見（ハマり
  どころ・ライブラリの非自明な挙動・LLMが開発時に躓きやすいパターン等）が
  あれば、Obsidian vault `llm_knowledge`（MCPサーバー `obsidian`、
  `mcp__obsidian__*` ツール）にも記録する。カテゴリ分け・記録方針は
  `~/.claude/CLAUDE.md`（グローバル設定）に従う。実装担当エージェントは
  この記録を自分で行わない（レビュー・QA前の情報は未確定なため、統括が
  マージ判断と合わせて行う）

## worktree の後始末

過去に`/home/zoe/workspace/`直下（`chainviz`のクローンと同階層）に
`chainviz-wt-*`という名前の空の残骸ディレクトリが複数個放置されていた
事故があった。`git worktree add`で作成したworktreeの中身だけを
`rm -rf`等で消すと、gitのworktree管理台帳（`.git/worktrees/`）には
参照が残り続け、実体だけが空の骨組みとして残る。後片付けは必ず
`git worktree remove <path>`（登録ごと解除）を使う。誤って中身だけ
消してしまった場合は`git worktree remove --force <path>`または
`git worktree prune`で台帳側を掃除する。`isolation: "worktree"`で
Agentツールが自動作成する`.claude/worktrees/agent-*`についても同様で、
そのIssueがマージ完了し当該worktreeが不要になった時点（都度である
必要はないが、`docs/PLAN.md`のステップ区切りや作業の節目）で統括が
`git worktree remove`を実行し、`git worktree list`に孤立した参照が
溜まっていないか随時確認する
