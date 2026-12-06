# 出典

- 取得元: https://github.com/cursor/plugins の `pstack/`（MIT。`LICENSE` は上流のまま）
- commit: `a19705b938adff9da71d626b13e8c7901370f8ef`
- 入れた物: `pstack/skills/principle-<名>/SKILL.md` 22件を、内容を変えず
  `principles/<名>.md` に改名（入れ子のスキルとして検出されないようにするため）
- 除いた物: `principle-never-block-on-the-human`・`principle-guard-the-context-window`
  （エージェント自身の進め方への助言で、このテンプレートの権限・相談の規約とぶつかる）、
  原則以外のスキル・agents・スクリプト
- 本文が指す `benchmark-checklist`・`typescript-best-practices` などは同梱していない

更新するときは新しい commit の同じファイルと突き合わせ、改名と除外以外の差が
無いことを確かめて、全文を読んでから commit を書き換える。
