# AGENTS.md と .agents/ を全ツール共通の正本にする

状態: 採用
日付: 2026-12-06
関連: Issue #435

## 背景

規約と役割の定義が Claude Code 専用の置き場所にあり、他のコーディング
エージェントから使えなかった。役割のモデルは定義ごとに直接書いていた。
チャット用のペルソナ設定が規約と定義に混ざっていた。

## 決定

- 規約の正本を `AGENTS.md` にし、`CLAUDE.md` は廃止する(`.claude/CLAUDE.md`・
  `CLAUDE.local.md` も置かない)。統括だけが読む手順は `.agents/WORKFLOW.md`
- 役割の正本を `.agents/roles/`、共有スキルの正本を `.agents/skills/` に置く。
  ツール別の定義は `scripts/sync-agent-defs.py` の生成物とリンクにする
- 役割名から `chainviz-` を外す
- 役割のモデルは `.agents/models.toml` の格(`model-tier`)で決める。deep は
  opus、build は sonnet。fable は昇格のときだけ使う
- ペルソナ設定は削除する。役割の機能・権限・品質ゲートは残す
- `qa` を省略できる例外は「`docs/`・`.agents/roles/`・生成された役割定義だけの
  変更」とする。`AGENTS.md`・`.agents/WORKFLOW.md`・`.agents/skills/`・
  `.agents/models.toml` の変更は含まない
- コードのコメントにある `CLAUDE.md` の参照は書き換えず、`AGENTS.md` の
  読み替えの1行で対応する
- 後の実装を縛る新しい決定は `docs/adr/` に書く。既存の決定の原典は
  `docs/CONCEPT.md` のまま

| 旧名 | 新名 | 旧 model | 格(model) |
| --- | --- | --- | --- |
| chainviz-designer | designer | fable | deep(opus) |
| chainviz-ux | ux | fable | deep(opus) |
| chainviz-detective | detective | fable | deep(opus) |
| chainviz-reviewer | reviewer | fable | deep(opus) |
| chainviz-qa | qa | opus | deep(opus) |
| chainviz-tester | tester | opus | deep(opus) |
| chainviz-collector | implementer-collector | sonnet | build(sonnet) |
| chainviz-frontend | implementer-frontend | sonnet | build(sonnet) |
| chainviz-node-env | implementer-node-env | sonnet | build(sonnet) |
| chainviz-i18n | i18n | sonnet | build(sonnet) |

## 検討した他の案

- fable を4役割で使い続ける専用の格を作る: 共通の格の方針に揃えることにした
- 役割名の `chainviz-` を残す: 共通構成の文をすべて書き換えることになる
- コードコメントの参照を一括で置き換える: 多数の `packages/` のファイルに触れる

## 結果

- 同じ規約と役割を複数のツールから使える
- designer / ux / detective / reviewer は fable から opus に下がる
- 役割ごとのツール制限は Codex には効かない
- push には python3 3.11 以上が必要になる
- 消費の比較(`measure-context.py savings`)は役割の改名をまたげない
