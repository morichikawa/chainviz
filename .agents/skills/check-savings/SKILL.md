---
name: check-savings
description: Use when the user asks how many tokens were saved, whether a slimming change or model/tool change actually helped, or when a session-start message says a savings review is due.
---

# 節約できたかの確認

```sh
python3 scripts/measure-context.py savings --label before-NAME
```

ラベルを省くと直近の基準点と比べる。特定のスキルの効果は `--skill SKILL_NAME`、
別の作業ディレクトリ（worktree）のログは `--logs LOG_DIR` で指定する。

## 報告の基準

- 効果の判定は固定費（起動ごとにほぼ一定）で行う。リクエスト数と1リクエスト
  あたりは依頼の大きさで動くので参考に添え、「揺れの範囲内」はそのまま伝える。
  `main` は最初のリクエストに依頼文が入るので固定費も揺れる
- 指示ファイルの文字数の差（確定値）と固定費の差（実測）を並べて分けて書く。
  文字数の減りをそのまま節約トークン数と言わない
- 重み付きトークンは単価の目安であり請求額ではない。モデルをまたいで足さない。前後でモデルが違う役割は、単価を調べて掛けて比べる
- 「判断できない」はそのまま伝える。推定で埋めない
- 比較は依頼の大きさや同時期の他の変更に左右される。同じ期間に変えたものを
  挙げ、因果が言えないときはそう書く
- 消費が増えた・結果の質が落ちた（差し戻しが増えた）場合は、戻すことを提案する。
  戻すのは了承を得てから

## 次の改善につなげる

報告の最後に、`python3 scripts/measure-context.py candidates`（worklog の
未処理の節約候補も出る）から次に直す候補を**3件まで**提案する（直すのは
`slim-instructions`）。見直しを終えたら
`python3 scripts/measure-context.py save --label review-YYYY-MM-DD` で基準点を
更新する。
