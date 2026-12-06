---
name: pstack-principles
description: 設計・実装・テスト・レビュー・原因究明・完了判定のときに当てる開発原則の索引（Cursor 公式 pstack の抜粋、MIT）。設計案を書く前、実装方針を決める前、テストを書く前、指摘を書く前、仮説を立てる前、完了と言う前・数値を報告する前に使う。
---

# pstack の原則（抜粋）

- `AGENTS.md` と `.agents/roles/` の規約（権限・相談の場面・工程・push とマージは
  統括のみ）が優先する。原則は判断材料で、工程を足さない。食い違えば規約に従う
- 出典と除外した物は `SOURCE.md`。本文が指すほかのスキルは同梱していない

## 使い方

索引から今の作業に当たるものを1〜3件選び、`principles/` の同名の `.md` を読む。
当てた原則名と、それで変えた判断を1行残す（設計メモ・worklog・報告の冒頭。
残っていなければ使っていない扱い）。

## 索引

- 設計
  - `foundational-thinking` ロジックの前に型とデータ構造を決める
  - `model-the-domain` 状態や分岐が増えるとき、構造で表す
  - `boundary-discipline` 検証と例外処理は境界に集める
  - `type-system-discipline` ありえない状態を型で表せなくする
  - `redesign-from-first-principles` 新しい要件は最初から前提だったとして組み直す
  - `exhaust-the-design-space` 前例の無い判断は2〜3案を作って比べる
  - `experience-first` 実装の都合より使う人の体験
- 実装
  - `laziness-protocol` 解ける最小の変更
  - `subtract-before-you-add` 足す前に削る
  - `migrate-callers-then-delete-legacy-apis` 呼び出し側を移して古い API を消す
  - `make-operations-idempotent` 何度実行しても同じ状態に収束させる
  - `separate-before-serializing-shared-state` 共有を先に無くす
  - `build-the-lever` 手作業でなく、やる・確かめる道具を作る
  - `outcome-oriented-execution` 計画した移行は最終形に向けて進める
  - `sequence-verifiable-units` 確かめられる単位に区切る
- テスト: `test-behavior-not-implementation` 観測できる振る舞いを確かめる
- レビュー
  - `minimize-reader-load` 読み手が追う層と状態を減らす
  - `encode-lessons-in-structure` 繰り返す指摘は検査にする
- 原因究明
  - `fix-root-causes` 症状でなく最初の誤りを直す
  - `attack-the-premise` 同じ前提の修正が2回失敗したら前提を疑う
- 完了前・QA
  - `prove-it-works` 代わりの指標でなく実物で確かめる
  - `explain-the-number` 数値は何が律速かを確かめてから使う
