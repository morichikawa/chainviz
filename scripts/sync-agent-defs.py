#!/usr/bin/env python3
"""ツール中立な正本（.agents/）から、ツール別のエージェント定義・スキルの置き場所を整える。

- 役割: .agents/roles/<名前>.md から生成する
  - Claude Code: .claude/agents/<名前>.md（frontmatter: name / description / tools / model / effort）
  - Codex:       .codex/agents/<名前>.toml（name / description / model /
                 model_reasoning_effort / developer_instructions）
  - モデルは役割の model-tier を .agents/models.toml で引く
- 共有スキル: .agents/skills/<名前>/ を Codex はそのまま読む。Claude Code 用に
  .claude/skills/<名前> へシンボリックリンクを張る

使い方:
  python3 scripts/sync-agent-defs.py          # 生成物を書き出す
  python3 scripts/sync-agent-defs.py --check  # 生成物・リンクが正本とズレていれば終了コード 1

正本の frontmatter は1行1キーの `key: value` だけを受け付ける（description に
YAML の特殊文字が含まれても壊れないよう、YAML パーサを通さず行単位で読む）。
許可するキーは ALLOWED_KEYS だけで、未知のキー・重複したキー・不正な値は拒否する
（Claude Code は定義の未知の項目を黙って無視する。Codex の扱いは未確認。書き間違えた
制限が効かないまま「掛けたつもり」になるのを防ぐ）。
"""

import json
import re
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ROLES_DIR = REPO_ROOT / ".agents" / "roles"
CLAUDE_DIR = REPO_ROOT / ".claude" / "agents"
CODEX_DIR = REPO_ROOT / ".codex" / "agents"
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"
CLAUDE_SKILLS_DIR = REPO_ROOT / ".claude" / "skills"

# Codex の sandbox_mode は親の設定を上書きしないので、キーを持たない（掛けたつもりになる）。
ALLOWED_KEYS = ("name", "description", "claude-tools", "model-tier")
SERVICES = ("claude", "codex")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
MODEL_PATTERN = re.compile(r"[a-z0-9][a-z0-9.-]*")


def check_services(path, where, table):
    if not isinstance(table, dict) or set(table) - set(SERVICES):
        raise ValueError(f"{path}: {where} に書けるのは {', '.join(SERVICES)} だけです")
    for service, spec in table.items():
        if not isinstance(spec, dict) or set(spec) - {"model", "effort"}:
            raise ValueError(f"{path}: {where}.{service} に書けるのは model と effort だけです")
        model = spec.get("model")
        if not isinstance(model, str) or not MODEL_PATTERN.fullmatch(model):
            raise ValueError(f"{path}: {where}.{service} の model が不正です: {model!r}")
        if "effort" in spec and spec["effort"] not in EFFORTS:
            raise ValueError(f"{path}: {where}.{service} の effort が不正です: {spec['effort']!r}")


def load_tiers():
    path = REPO_ROOT / ".agents" / "models.toml"
    if not path.is_file():
        raise ValueError(f"{path} がありません")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if set(data) - {"tiers", "escalation"}:
        raise ValueError(f"{path}: 書けるのは tiers と escalation だけです")
    tiers = data.get("tiers", {})
    for name, table in tiers.items():
        check_services(path, f"tiers.{name}", table)
    check_services(path, "escalation", data.get("escalation", {}))
    return tiers


def parse_role(path):
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    if lines[0] != "---":
        raise ValueError(f"{path}: frontmatter（先頭の ---）がありません")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise ValueError(f"{path}: frontmatter の終わり（---）がありません")
    meta = {}
    for line in lines[1:end]:
        key, sep, value = line.partition(": ")
        if not sep:
            raise ValueError(f"{path}: frontmatter の行を解釈できません: {line!r}")
        key = key.strip()
        if key not in ALLOWED_KEYS:
            raise ValueError(
                f"{path}: frontmatter に未知のキー {key!r} があります"
                f"（許可: {', '.join(ALLOWED_KEYS)}）")
        if key in meta:
            raise ValueError(f"{path}: frontmatter のキー {key!r} が重複しています")
        meta[key] = value.strip()
    missing = [k for k in ALLOWED_KEYS if not meta.get(k)]
    if missing:
        raise ValueError(f"{path}: frontmatter に {', '.join(missing)} がありません")
    body = "\n".join(lines[end + 1:]).strip("\n") + "\n"
    return meta, body


GENERATED_MARKER = "生成物。直接編集しない。"


def generated_notice(role_path):
    rel = role_path.relative_to(REPO_ROOT).as_posix()
    return [
        f"{GENERATED_MARKER}正本は {rel}。",
        "編集後に python3 scripts/sync-agent-defs.py で再生成する。",
    ]


def render_claude(role_path, meta, body, spec):
    notice = "\n".join(generated_notice(role_path))
    model = "".join(f"{k}: {spec[k]}\n" for k in ("model", "effort") if k in spec)
    return (
        "---\n"
        f"name: {meta['name']}\n"
        f"description: {meta['description']}\n"
        f"tools: {meta['claude-tools']}\n"
        + model
        + "---\n\n"
        f"<!--\n{notice}\n-->\n\n"
        + body
    )


def toml_string(value):
    # json.dumps の出力（二重引用符・エスケープ済み）は TOML の基本文字列として
    # そのまま有効。
    return json.dumps(value, ensure_ascii=False)


def toml_multiline(value):
    # 差分で読めるよう複数行リテラル文字列で書く。リテラル文字列は中に ''' を
    # 含められず、末尾の ' も閉じ引用符と紛れるため、その場合だけ基本文字列にする。
    if "'''" in value or value.endswith("'"):
        return toml_string(value)
    # 開き ''' の直後の改行は TOML の仕様で値に含まれない。
    return f"'''\n{value}'''"


def render_codex(role_path, meta, body, spec):
    model = "".join(
        f"{key} = {toml_string(spec[k])}\n"
        for k, key in (("model", "model"), ("effort", "model_reasoning_effort")) if k in spec
    )
    return (
        "".join(f"# {line}\n" for line in generated_notice(role_path))
        + f"name = {toml_string(meta['name'])}\n"
        + f"description = {toml_string(meta['description'])}\n"
        + model
        + f"developer_instructions = {toml_multiline(body)}\n"
    )


def expected_outputs():
    outputs = {}
    role_paths = sorted(ROLES_DIR.glob("*.md"))
    if not role_paths:
        raise ValueError(f"{ROLES_DIR} に役割定義がありません")
    tiers = load_tiers()
    for role_path in role_paths:
        meta, body = parse_role(role_path)
        tier = tiers.get(meta["model-tier"])
        if tier is None:
            raise ValueError(f"{role_path}: models.toml に無い model-tier です: {meta['model-tier']!r}")
        stem = role_path.stem
        outputs[CLAUDE_DIR / f"{stem}.md"] = render_claude(role_path, meta, body, tier.get("claude", {}))
        outputs[CODEX_DIR / f"{stem}.toml"] = render_codex(role_path, meta, body, tier.get("codex", {}))
    return outputs


def stale_files(outputs):
    """正本に対応しない生成物（正本を消した・改名した後の残骸）を返す。

    目印の無いファイルは人が直接置いたツール専用の定義とみなし、対象にしない。
    """
    stale = []
    for directory, pattern in ((CLAUDE_DIR, "*.md"), (CODEX_DIR, "*.toml")):
        if not directory.is_dir():
            continue
        for p in sorted(directory.glob(pattern)):
            if p not in outputs and GENERATED_MARKER in p.read_text(encoding="utf-8"):
                stale.append(p)
    return stale


def skill_links():
    """共有スキルごとに (リンクの場所, 張るべきリンク先, 問題) を返す。

    問題は None（正しく張られている）/ "missing"（無い・リンク先が違う）/
    "conflict"（同名の実ディレクトリがあり、上書きできない）。
    """
    links = []
    if not SKILLS_DIR.is_dir():
        return links
    for skill in sorted(p for p in SKILLS_DIR.iterdir() if (p / "SKILL.md").is_file()):
        link = CLAUDE_SKILLS_DIR / skill.name
        target = Path("..", "..", ".agents", "skills", skill.name)
        if link.is_symlink():
            problem = None if link.resolve() == skill.resolve() else "missing"
        elif link.exists():
            problem = "conflict"
        else:
            problem = "missing"
        links.append((link, target, problem))
    return links


def main(argv):
    check = "--check" in argv[1:]
    try:
        outputs = expected_outputs()
    except ValueError as e:
        print(f"エラー: {e}", file=sys.stderr)
        return 1

    diffs = [
        p for p, content in outputs.items()
        if not p.is_file() or p.read_text(encoding="utf-8") != content
    ]
    stale = stale_files(outputs)
    links = [(l, t, prob) for l, t, prob in skill_links() if prob]
    conflicts = [l for l, _, prob in links if prob == "conflict"]

    if check or conflicts:
        if not diffs and not stale and not links:
            return 0
        print("エラー: ツール別の定義が正本（.agents/）とズレています。", file=sys.stderr)
        for p in diffs:
            print(f"  未生成・内容が古い: {p.relative_to(REPO_ROOT)}", file=sys.stderr)
        for p in stale:
            print(f"  対応する正本が無い: {p.relative_to(REPO_ROOT)}", file=sys.stderr)
        for link, _, prob in links:
            reason = ("同名の実ディレクトリがありリンクを張れない（手で解消する）"
                      if prob == "conflict" else "スキルへのリンクが無い・リンク先が違う")
            print(f"  {reason}: {link.relative_to(REPO_ROOT)}", file=sys.stderr)
        if check:
            print("  python3 scripts/sync-agent-defs.py で再生成してください。", file=sys.stderr)
        return 1

    for p in diffs:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(outputs[p], encoding="utf-8")
        print(f"生成: {p.relative_to(REPO_ROOT)}")
    for p in stale:
        p.unlink()
        print(f"削除: {p.relative_to(REPO_ROOT)}")
    for link, target, _ in links:
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink():
            link.unlink()
        link.symlink_to(target, target_is_directory=True)
        print(f"リンク: {link.relative_to(REPO_ROOT)} -> {target.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
