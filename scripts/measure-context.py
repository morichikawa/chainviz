#!/usr/bin/env python3
"""指示ファイルの大きさと、Claude Code のセッションログのトークン消費を測る。

  size  [パス...]          指示ファイルの文字数と、直近の基準点との差
  save  --label 名前        いまの文字数を基準点として追記する（見直しの前と後に打つ）
  candidates [--days N]    ログから、繰り返しのコマンド・読み直し・大きい出力と、
                           worklog の未処理の節約候補を出す
  savings [--label 名前]    基準点の前後で、起動ごとの消費を比べる
  nudge                    見直し時なら1行だけ出す（SessionStart フック用）

基準点は .agents/context-baseline.json（コミットする）。--root で対象を変えられる。
"""

import argparse
import json
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 入力を 1 とした単価の目安。請求額ではない。単価体系が変わったら直す。
WEIGHTS = {"input": 1.0, "cache_read": 0.1, "write_5m": 1.25, "write_1h": 2.0, "output": 5.0}
# nudge を出す条件。毎回出すと読み飛ばされ、出力自体も消費になるので絞る。
GROWTH_LIMIT = 0.10
REVIEW_DAYS = 14
# これより少ない起動数の比較は、依頼の大きさの差に埋もれるので判断しない。
MIN_RUNS = 5
INSTRUCTION_GLOBS = ("AGENTS.md", "CLAUDE.md", ".agents/**/*.md", ".claude/*.md", ".claude/skills/*/**/*")


def instruction_files(root, paths):
    if paths:
        found = []
        for p in map(Path, paths):
            found += p.rglob("*") if p.is_dir() else [p]
    else:
        found = [f for g in INSTRUCTION_GLOBS for f in root.glob(g)]
    sizes = {}
    for f in sorted(set(found)):
        if not f.is_file() or "__pycache__" in f.parts:
            continue
        # .claude/skills/ 配下のリンクは正本（.agents/）と同じものなので数えない
        if not paths and any(p.is_symlink() for p in [f, *f.parents] if p != root and root in p.parents):
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        key = f.relative_to(root).as_posix() if root in f.parents else str(f)
        sizes[key] = len(text)
    return sizes


def baseline_path(root):
    return root / ".agents" / "context-baseline.json"


def load_baselines(root):
    p = baseline_path(root)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []


def pick(baselines, label):
    hits = [b for b in baselines if label is None or b["label"] == label]
    if not hits:
        raise SystemExit("基準点がありません。先に save --label NAME を実行してください。")
    return hits[-1]


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def cmd_size(root, args):
    now = instruction_files(root, args.paths)
    baselines = load_baselines(root)
    old = baselines[-1]["files"] if baselines and not args.paths else {}
    for name in sorted(set(now) | set(old), key=lambda n: -now.get(n, 0)):
        diff = f"  ({now.get(name, 0) - old.get(name, 0):+d})" if old else ""
        print(f"{now.get(name, 0):>8}  {name}{diff}")
    total = sum(now.values())
    diff = f"  ({total - sum(old.values()):+d} / 基準点 {baselines[-1]['label']})" if old else ""
    print(f"{total:>8}  合計（文字数）{diff}")


def cmd_save(root, args):
    baselines = load_baselines(root)
    baselines.append({"label": args.label, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      "files": instruction_files(root, [])})
    p = baseline_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(baselines, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"保存: {args.label}（合計 {sum(baselines[-1]['files'].values())} 文字）")


def encode(path):
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def log_dirs(root, args):
    if args.logs:
        dirs = [Path(d) for d in args.logs]
    else:
        # worktree で動いた起動は別のディレクトリに記録される。現存する worktree だけを足す
        # （名前の接頭辞で拾うと、似た名前の別プロジェクトが混ざる）。
        paths = [str(root)]
        try:
            out = subprocess.run(["git", "-C", str(root), "worktree", "list", "--porcelain"],
                                 capture_output=True, text=True, check=True).stdout
            paths += [line[len("worktree "):] for line in out.splitlines() if line.startswith("worktree ")]
        except (OSError, subprocess.CalledProcessError):
            pass  # git が無い・管理下でないときは root のログだけ読む
        dirs = [Path.home() / ".claude" / "projects" / encode(p) for p in dict.fromkeys(paths)]
    found = [d for d in dirs if d.is_dir()]
    if not found:
        raise SystemExit(f"セッションログがありません: {dirs[0]}（--logs で指定できます）")
    return found


SECRET_WORD = r"(?:TOKEN|SECRET|PASSWORD|PASSWD|PASS|API[_-]?KEY|AUTH|CREDENTIAL|COOKIE|SESSION|PRIVATE)"
VALUE = r"""(?:"[^"]*"|'[^']*'|[^\s"';&|]+)"""
# 既知の形だけを伏せる。漏れはあり得るので、出力をコミットする文書に貼らない。
REDACTIONS = [(re.compile(pattern, re.I | re.S), repl) for pattern, repl in (
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*", "***"),
    (r"\b((?:Authorization|Cookie|X-Api-Key)\s*:\s*)[^\"'\n]+", r"\1***"),
    (rf"\b(\w*{SECRET_WORD}\w*=){VALUE}", r"\1***"),
    (rf"(--[\w-]*{SECRET_WORD}[\w-]*(?:\s+|=)){VALUE}", r"\1***"),
    (rf"(?<!\S)(-u\s+)(?=[\"']?[^\s:\"']+:){VALUE}", r"\1***"),
    (r"(\w+://)[^/\s\"']+@", r"\1***@"),
    (r"([?&](?:token|key|api_key|sig|signature|secret|password|access_token)=)[^&\s\"']+", r"\1***"),
    (r"((?:discord(?:app)?\.com/api/webhooks|hooks\.slack\.com/services)/)[^\s\"']+", r"\1***"),
    (r"\b(?:gh[pousr]_\w{20,}|github_pat_\w+|sk-[\w-]{20,}|xox[abpr]-[\w-]+|AKIA[0-9A-Z]{16}"
     r"|eyJ[\w-]+\.[\w-]+\.[\w-]+)", "***"),
    # 残りの長い英数字列。パスやファイル名の一部（/ や . が隣る）は残す。
    (r"(?<![\w/.+=-])(?=[\w+=-]*[A-Za-z])(?=[\w+=-]*\d)[\w+=-]{32,}(?![\w/.+=-])", "***"),
)]


def redact(text):
    for pattern, repl in REDACTIONS:
        text = pattern.sub(repl, text)
    return text


def relative(text, root, cwd):
    """作業ディレクトリや worktree が違うだけの同じパスを、同じ表記にする。"""
    for base in sorted({str(root), cwd or str(root)}, key=len, reverse=True):
        text = re.sub(re.escape(base) + r"(?:/\.claude/worktrees/[^/\s]+)?/", "", text)
        text = re.sub(re.escape(base) + r"(?![\w.-])", ".", text)
    container = re.escape(str(root.parent / root.name)) + r"[-_.](?:wt|worktrees)/[^/\s]+"
    text = re.sub(container + "/", "", text)
    text = re.sub(container + r"(?=\s|$)(?<!\.\w{2})(?<!\.\w{1})", ".", text)
    sibling = re.escape(str(root.parent / root.name)) + r"[-_.][^/\s]+"
    text = re.sub(sibling + "/", "", text)
    text = re.sub(sibling, ".", text)
    return text.replace(str(Path.home()), "~")


def command_keys(command, root, cwd):
    """(頭, 形) を返す。頭は「git diff」のような分類、形は数値などを均した全体。"""
    # 表示は先頭 100 文字だけなので、本文を捨て長さを切ってから伏せる（長いコマンドに正規表現を掛けると遅い）
    text = re.sub(r"<<-?\s*[\"']?\w+.*", "<<…", command, flags=re.S)[:2000]
    text = " ".join(redact(text).split())
    text = relative(text, root, cwd)
    text = re.sub(r"^(?:cd [^&;|]+(?:&&|;)\s*)+", "", text)
    for segment in re.split(r"&&|\|\||;|\|", text):
        words = segment.split()
        while words and re.match(r"^(?:\w+=|export$)", words[0]):
            words.pop(0)
        if words and words[0] != "cd":  # 移動や変数の代入だけの区切りは飛ばす
            break
    head = words[:1]
    if len(words) > 1 and (re.match(r"^[a-z][\w.-]*$", words[1]) or "/" in words[1]):
        if words[0] in ("git", "gh", "npm", "pnpm", "yarn", "cargo", "docker", "make", "python",
                        "python3", "node", "bash", "sh", "npx", "go", "kubectl", "terraform", "aws"):
            head = words[:2]
    shape = re.sub(r"\b(?=[a-f]*\d)[0-9a-f]{7,}\b", "<hex>", text)
    shape = re.sub(r"(?<![A-Za-z\d])\d+(?![A-Za-z\d])", "N", shape)
    return " ".join(head) or "(空)", shape[:100]


def result_key(name, inp, root, cwd, head=None):
    """ツールの結果の大きさを、何ごとに合計するか。"""
    if name == "Bash":
        return f"Bash {head}"
    if name in ("Read", "Grep", "Glob"):
        target = inp.get("file_path") or inp.get("path") or "."
        return f"{name} {relative(redact(target), root, cwd)}"
    if name in ("Agent", "Task"):
        return f"{name} {inp.get('subagent_type', '')}".strip()
    return name


# スキル配下の Markdown を指す表記（同じディレクトリを列挙しただけのコマンドは数えない）
SKILL_FILE = re.compile(r"\.(?:agents|claude)/skills/[\w-]+/[\w./-]*\.md\b")


def read_run(path, root):
    """1つのログ（メインの会話、またはサブエージェント1起動）を、要るものだけ残して読む。"""
    usage, keys, results, commands, reads, skills, start = {}, {}, [], [], [], set(), None
    skill_read = False
    with path.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            # 大きいログでは JSON の解析が支配的なので、関係ない行を先に捨てる
            if '"usage"' not in line and '"tool_use"' not in line and '"tool_result"' not in line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue  # 書き込み中の末尾行
            if row.get("type") not in ("assistant", "user"):
                continue
            message, cwd = row.get("message") or {}, row.get("cwd")
            if start is None and row.get("timestamp"):
                start = parse_time(row["timestamp"])
            if row["type"] == "assistant" and message.get("usage") and message.get("model") != "<synthetic>":
                # 同じ応答が複数行に分かれて記録されるので id ごとに1回だけ数える
                usage[message.get("id")] = (message.get("model", "?"), message["usage"])
            content = message.get("content")
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_use":
                    name, inp = block.get("name", "?"), block.get("input") or {}
                    head = None
                    if name == "Bash":
                        commands.append(command_keys(inp.get("command", ""), root, cwd))
                        head = commands[-1][0]
                    keys[block["id"]] = result_key(name, inp, root, cwd, head)
                    # スキルは Skill ツールを使わず、Read や cat・sed で読まれることがある
                    target = inp.get("command" if name == "Bash" else "file_path", "")
                    if name in ("Bash", "Read") and SKILL_FILE.search(target):
                        skill_read = True
                    if name == "Read":
                        reads.append(relative(redact(inp.get("file_path", "")), root, cwd))
                    elif name == "Skill":
                        skills.add(inp.get("skill"))
                elif block.get("type") == "tool_result":
                    body = block.get("content")
                    if isinstance(body, str):
                        size = len(body)
                    else:  # 画像（base64）は桁を歪めるので文字の部分だけ数える
                        size = sum(len(b.get("text", "")) for b in body or [] if isinstance(b, dict))
                    results.append((keys.get(block.get("tool_use_id"), "?"), size))
    if not start or not usage:
        return None
    meta = path.with_suffix(".meta.json")
    role = "main"
    if path.parent.name == "subagents":
        role = json.loads(meta.read_text(encoding="utf-8")).get("agentType", "?") if meta.is_file() else "?"
    values = list(usage.values())
    first = values[0][1]
    total = sum(weighted(u) for _, u in values)
    return {"role": role, "start": start, "model": Counter(m for m, _ in values).most_common(1)[0][0],
            "fixed": sum(first.get(k, 0) for k in
                         ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
            "requests": len(values), "per_request": total / len(values), "total": total,
            "commands": commands, "reads": reads, "results": results, "skills": skills,
            "skill_read": skill_read}


def read_runs(root, args, since):
    dirs = log_dirs(root, args)
    runs = []
    for d in dirs:
        for p in sorted(d.rglob("*.jsonl")):
            if p.stat().st_mtime < since.timestamp():
                continue  # 期間より前に書き終わったログは開かない
            run = read_run(p, root)
            if run and run["start"] >= since:
                runs.append(run)
    return dirs, runs


def weighted(u):
    split = u.get("cache_creation") or {}
    w1h = split.get("ephemeral_1h_input_tokens", 0)
    w5m = u.get("cache_creation_input_tokens", 0) - w1h
    return (u.get("input_tokens", 0) * WEIGHTS["input"]
            + u.get("cache_read_input_tokens", 0) * WEIGHTS["cache_read"]
            + w5m * WEIGHTS["write_5m"] + w1h * WEIGHTS["write_1h"]
            + u.get("output_tokens", 0) * WEIGHTS["output"])


def worklog_candidates(root):
    found = []
    for path in sorted((root / "docs" / "worklog").glob("*.md")):
        inside = False
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if line.startswith("## "):
                inside = line.startswith("## 節約候補")
            elif inside and line.startswith("- [ ] "):
                found.append(f"{path.relative_to(root).as_posix()}:{number}  {redact(line)[:120]}")
    return found


def cmd_candidates(root, args):
    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    dirs, runs = read_runs(root, args, since)
    heads, shapes, reads = Counter(), defaultdict(Counter), Counter()
    sizes = defaultdict(lambda: [0, 0])
    for r in runs:
        for head, shape in r["commands"]:
            heads[head] += 1
            shapes[head][shape] += 1
        reads.update(r["reads"])
        for key, size in r["results"]:
            sizes[key][0] += size
            sizes[key][1] += 1
    print(f"ログ: {len(dirs)} ディレクトリ / 直近 {args.days} 日 / {len(runs)} 起動")
    print("\n## 繰り返したコマンド（スクリプト化の候補。数値→N・秘密らしき値→***）")
    for head, n in heads.most_common(args.top):
        if n >= 3:
            print(f"{n:>6}回  {head}")
            for shape, m in shapes[head].most_common(3):
                if m >= 3:
                    print(f"          {m:>6}回  {shape}")
    print("\n## 繰り返し読んだファイル（短縮・分割の候補）")
    for key, n in reads.most_common(args.top):
        if n >= 3:
            print(f"{n:>6}回  {key}")
    print("\n## 大きい出力（出力を絞る候補）")
    for key, (size, n) in sorted(sizes.items(), key=lambda kv: -kv[1][0])[:args.top]:
        print(f"{size:>10}字  {key[:100]}（{n}回、平均 {size // n}）")
    usage = defaultdict(lambda: [0, 0, 0])
    for r in runs:
        entry = usage[r["role"]]
        entry[0] += 1
        entry[1] += bool(r["skills"])
        entry[2] += r["skill_read"]
    print("\n## 役割ごとのスキル利用（起動 / Skill を呼んだ / スキルを読んだ）")
    for role, (n, called, read) in sorted(usage.items()):
        print(f"{role}: {n} / {called} / {read}")
    pending = worklog_candidates(root)
    if pending:
        print("\n## worklog の節約候補（未処理）")
        print("\n".join(pending))


def spread(values):
    """揺れ＝四分位範囲の半分。"""
    q1, _, q3 = statistics.quantiles(values, n=4)
    return (q3 - q1) / 2


METRICS = (("fixed", "固定費（トークン）"), ("requests", "リクエスト数"),
           ("per_request", "1リクエスト（重み付き）"), ("total", "合計（参考）"))


def cmd_savings(root, args):
    base = pick(load_baselines(root), args.label)
    cut = parse_time(base["at"])
    before_chars = sum(base["files"].values())
    after_chars = sum(instruction_files(root, []).values())
    print(f"## 指示ファイル（基準点 {base['label']} {base['at'][:10]} → いま）")
    print(f"{before_chars} → {after_chars} 文字（{after_chars - before_chars:+d}）")
    dirs, runs = read_runs(root, args, cut - timedelta(days=args.days))
    if args.skill:
        runs = [r for r in runs if args.skill in r["skills"]]
    groups = defaultdict(lambda: ([], []))
    for r in runs:
        groups[r["role"]][r["start"] >= cut].append(r)
    print(f"\nログ: {len(dirs)} ディレクトリ / {len(runs)} 起動")
    print(f"## 起動ごとの中央値（前 {args.days} 日 → 基準点より後）。揺れ＝四分位範囲の半分")
    for role, (before, after) in sorted(groups.items()):
        # 役割で分ける（モデルで分けると、切り替えの前後が比べられない）
        old_models, new_models = (", ".join(sorted({r["model"] for r in g})) or "なし" for g in (before, after))
        models = old_models if old_models == new_models else f"{old_models} → {new_models}"
        if min(len(before), len(after)) < MIN_RUNS:
            print(f"{role} / {models}: 判断できない（起動数 前 {len(before)} / 後 {len(after)}）")
            continue
        print(f"{role} / {models}（起動 {len(before)} → {len(after)}）")
        if old_models != new_models:
            print("  モデルが違う。トークンの重みに単価差は入っていないので、費用は単価を掛けて比べる")
        for key, title in METRICS:
            old, new = [r[key] for r in before], [r[key] for r in after]
            b, a = statistics.median(old), statistics.median(new)
            change = (a - b) / b * 100 if b else 0.0
            line = f"  {title}: {b:,.0f} → {a:,.0f}（{change:+.1f}%）"
            if key != "total":
                sb, sa = spread(old), spread(new)
                verdict = "差あり" if abs(a - b) > max(sb, sa) else "揺れの範囲内"
                line += f"  揺れ ±{sb:,.0f} / ±{sa:,.0f}  {verdict}"
            print(line)


def cmd_nudge(root, args):
    baselines = load_baselines(root)
    if not baselines:
        print("節約の基準点がありません。`python3 scripts/measure-context.py save --label initial` を実行し、"
              ".agents/context-baseline.json をコミットしてください。")
        return
    base = baselines[-1]
    old, now = sum(base["files"].values()), sum(instruction_files(root, []).values())
    age = (datetime.now(timezone.utc) - parse_time(base["at"])).days
    reasons = []
    if old and (now - old) / old >= GROWTH_LIMIT:
        reasons.append(f"指示ファイルが {old} → {now} 文字に増加")
    if age >= REVIEW_DAYS:
        reasons.append(f"前回の基準点から {age} 日")
    if reasons:
        print(f"節約の見直し時期です（{'、'.join(reasons)}）。作業の区切りで check-savings スキルの実行を提案してください。")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=Path(__file__).resolve().parent.parent)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("size").add_argument("paths", nargs="*")
    sub.add_parser("save").add_argument("--label", required=True)
    c = sub.add_parser("candidates")
    c.add_argument("--top", type=int, default=10)
    s = sub.add_parser("savings")
    s.add_argument("--label")
    s.add_argument("--skill", help="この名前のスキルを呼んだ起動だけを比べる")
    for p in (c, s):
        p.add_argument("--days", type=int, default=14)
        p.add_argument("--logs", action="append")
    sub.add_parser("nudge")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    globals()[f"cmd_{args.cmd}"](root, args)


if __name__ == "__main__":
    sys.exit(main())
